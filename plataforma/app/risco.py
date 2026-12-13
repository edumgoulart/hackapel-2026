"""Situação de cada sensor para o mapa: perigo, atenção ou normal, a tendência, a previsão e a mancha.

O alerta é pela PREVISÃO, não pelo nível de agora (app/previsao.py projeta as próximas 12 h):
- Entrada: nos canais e arroios, quanto o nível subiu acima do normal do sensor (mediana de 7 dias);
  no São Gonçalo e na lagoa, a própria régua (mesmo zero do LIDAR, conferido com a cheia de 2024).
- Cota de perigo: o nível em que a mancha pré-calculada com o LIDAR pega MIN_CASAS casas.
- PERIGO (vermelho): a previsão passa da cota em até horizonte_perigo_h (3 h), ou já passou.
- ATENÇÃO (amarelo): passa da cota em até horizonte_atencao_h (12 h).
  Nos dois, a mancha desenhada é a do pico previsto no horizonte: a área que a água vai pegar (zona de aviso).
- ALAGADO AGORA (azul, `alagado`): o nível de agora já passou da cota; a mancha desse nível é a área que já está
  embaixo d'água. O mapa pinta essa parte de azul e a zona de aviso só no que ainda falta a água pegar.
- NORMAL (verde): nenhuma mancha, nenhum aviso.
- SEM DADO (cinza): sem leitura de nível recente.
Seta: sobe / desce quando o nível varia pelo menos LIMIAR_TENDENCIA_M_H; abaixo disso é um traço.

Sensor sem mancha calculada (fora do LIDAR, ex.: zona rural) usa a mesma previsão contra um limite fixo:
1 m acima do normal (o limite de alerta das regras). As manchas vêm de plataforma/scripts/gerar_manchas.py.
`situacao(c, ajustes)` aceita números trocados (painel dev): nada é gravado no banco.
"""
import math
import sqlite3
from datetime import datetime, timedelta
from functools import lru_cache

from . import analise, config, db, previsao, regras, vento

MANCHAS = config.PASTA / "dados" / "manchas.sqlite"
MIN_CASAS = 10
LIMIAR_TENDENCIA_M_H = 0.02
RAJADA_ATENCAO_KMH = 50
CHUVA_ATENCAO_MM = 50
VENTO_REPRESA = {"L", "SE", "S"}  # vento de leste a sul empilha água na margem de Pelotas
ORDEM = {"perigo": 3, "atencao": 2, "normal": 1, "sem_dado": 0}


# ---------- manchas pré-calculadas ----------

def _versao() -> float:
    return MANCHAS.stat().st_mtime if MANCHAS.exists() else 0.0


@lru_cache(maxsize=4)
def _dados(versao: float) -> tuple[dict, dict]:
    """(sensores, cenários). Cenário = mancha sem divisão entre sensores: bacia inteira, cidade, lagoa com/sem dique.

    Acima do limite do sensor (a mancha dele começaria a bater na borda do trecho, como uma parede reta), a curva e a
    mancha do sensor passam a ser as da bacia dele no mesmo nível: a água já não cabe no trecho que ele representa."""
    if not versao:
        return {}, {}
    c = sqlite3.connect(f"file:{MANCHAS}?mode=ro", uri=True)
    curva = lambda sid: {r[0]: {"casas": r[1], "escolas": r[2], "saude": r[3], "area_km2": r[4]} for r in c.execute(
        "SELECT nivel_cm, casas, escolas, saude, area_km2 FROM manchas WHERE sensor_id=? ORDER BY nivel_cm", (sid,))}
    tabelas = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    cen = {}
    if "cenarios" in tabelas:
        for cid, tipo, nome, nmin, nmax, passo in c.execute("SELECT id, tipo, nome, nivel_min_m, nivel_max_m, passo_m FROM cenarios"):
            cen[cid] = {"id": cid, "tipo": tipo, "nome": nome, "nivel_min_m": nmin, "nivel_max_m": nmax, "passo_m": passo,
                        "curva": curva(cid)}
    colunas = {r[1] for r in c.execute("PRAGMA table_info(modelos)")}
    extra = "nivel_limite_m, bacia" if "bacia" in colunas else "NULL, NULL"
    out = {}
    for sid, modelo, cota, nmin, nmax, passo, lim, bacia in c.execute(
            f"SELECT sensor_id, modelo, cota_perigo_m, nivel_min_m, nivel_max_m, passo_m, {extra} FROM modelos"):
        cv = curva(sid)
        lim_cm = None
        if modelo == "canal" and bacia in cen:
            lim_cm = 0 if lim is None else round(lim * 100)
            for cm, v in cen[bacia]["curva"].items():
                if cm > lim_cm and cm in cv:
                    cv[cm] = {**v, "da_bacia": True}
        out[sid] = {"modelo": modelo, "cota_perigo_m": cota, "nivel_min_m": nmin, "nivel_max_m": nmax, "passo_m": passo,
                    "nivel_limite_m": None if lim_cm is None else lim_cm / 100, "bacia": bacia if lim_cm is not None else None,
                    "curva": cv}
    c.close()
    return out, cen


def modelos() -> dict:
    return _dados(_versao())[0]


def cenarios() -> dict:
    return _dados(_versao())[1]


def _chave(versao: float, sensor_id: str, nivel_cm: int) -> str:
    """Onde está a mancha: a do sensor, ou a da bacia dele se o nível passou do limite do trecho."""
    m = _dados(versao)[0].get(sensor_id)
    if m and m["bacia"] and m["nivel_limite_m"] is not None and nivel_cm > round(m["nivel_limite_m"] * 100):
        return m["bacia"]
    return sensor_id


@lru_cache(maxsize=1024)
def _bruto(versao: float, chave: str, nivel_cm: int) -> str | None:
    c = sqlite3.connect(f"file:{MANCHAS}?mode=ro", uri=True)
    r = c.execute("SELECT geojson FROM manchas WHERE sensor_id=? AND nivel_cm=?", (chave, nivel_cm)).fetchone()
    c.close()
    return r and r[0]


def _geojson(versao: float, sensor_id: str, nivel_cm: int) -> str | None:
    return _bruto(versao, _chave(versao, sensor_id, nivel_cm), nivel_cm)


def mancha_geojson(sensor_id: str, nivel_cm: int) -> str | None:
    return _geojson(_versao(), sensor_id, nivel_cm) if _versao() else None


def cenario_geojson(cenario_id: str, nivel_cm: int) -> str | None:
    return _bruto(_versao(), cenario_id, nivel_cm) if _versao() else None


@lru_cache(maxsize=256)
def _anel(versao: float, sensor_id: str, nivel_cm: int, menos_cm: int) -> str | None:
    """Zona de aviso sem a parte já alagada: mancha do nível previsto menos a do nível de agora."""
    import json
    import shapely
    maior, menor = _geojson(versao, sensor_id, nivel_cm), _geojson(versao, sensor_id, menos_cm)
    if maior is None:
        return None
    if menor is None:
        return maior
    g = shapely.from_geojson(maior).buffer(0).difference(shapely.from_geojson(menor).buffer(0))
    g = shapely.set_precision(g, 1e-6)
    return None if g.is_empty else json.dumps(shapely.geometry.mapping(g), separators=(",", ":"))


def mancha_sem(sensor_id: str, nivel_cm: int, menos_cm: int) -> str | None:
    return _anel(_versao(), sensor_id, nivel_cm, menos_cm) if _versao() else None


def _degrau(m: dict, nivel: float) -> int | None:
    """Nível (m) -> degrau pré-calculado (cm), arredondando para cima; None abaixo do primeiro."""
    if nivel < m["nivel_min_m"] - 1e-9:
        return None
    cm = math.ceil(round(nivel * 100, 3) / (m["passo_m"] * 100)) * int(m["passo_m"] * 100)
    return int(min(cm, round(m["nivel_max_m"] * 100)))


def _impacto(m: dict, nivel: float) -> dict | None:
    d = _degrau(m, nivel)
    if d is None or d not in m["curva"]:
        return None
    return {"nivel_cm": d, **m["curva"][d]}


# ---------- classificação ----------

def tendencia(v: float | None) -> str | None:
    if v is None:
        return None
    if v >= LIMIAR_TENDENCIA_M_H:
        return "sobe"
    if v <= -LIMIAR_TENDENCIA_M_H:
        return "desce"
    return "estavel"


def _hora(agora: datetime, horas: float) -> str:
    return (agora + timedelta(hours=horas)).strftime("%H:%M")


def classificar(s, r: dict, modelo: dict | None, chuva_prev_mm: float, p: dict, agora: datetime) -> dict:
    """Estado, tendência, previsão e mancha de um sensor. r é o analise.resumo do sensor."""
    h = r.get("ultimo_nivel_m")
    v = previsao.ritmo(r)
    out = {"estado": "normal", "tendencia": tendencia(v), "variacao_cm_h": None if v is None else round(v * 100, 1),
           "mancha": None, "alagado": None, "motivo": None, "previsao": None}
    parado = None
    if r.get("ultimo_nivel_em"):
        parado = (agora - datetime.fromisoformat(r["ultimo_nivel_em"])).total_seconds() / 60
    if h is None or (parado is not None and parado > db.limiar(s, "max_sem_nivel_min")):
        out.update(estado="sem_dado", tendencia=None)  # sensor mudo: cinza; o aviso "sem leitura" vem das regras
        return out

    com_mancha = bool(modelo and modelo.get("cota_perigo_m") is not None)
    lagoa = com_mancha and modelo["modelo"] == "lagoa"
    entrada = h if lagoa else r.get("acima_do_normal_m")  # canal: subida acima do normal (dispensa o zero do sensor)
    cota = modelo["cota_perigo_m"] if com_mancha else config.PADRAO["acima_normal_alerta_m"]
    out["entrada_modelo_m"] = entrada
    out["cota_ref_m"] = cota
    if entrada is None:  # ainda sem 12 h de histórico para saber o normal
        return out

    pv = previsao.prever(entrada, v, chuva_prev_mm, lagoa, cota, p)
    eta = pv["eta_h"]
    out["previsao"] = {
        "eta_h": eta, "eta_hora": None if eta is None else _hora(agora, eta), "chuva_prev_6h_mm": round(chuva_prev_mm or 0, 1),
        "horizonte_h": p["horizonte_atencao_h"],
        # na unidade da régua, para o gráfico do sensor
        "curva": [{"h": x["h"], "nivel_m": round(h + x["m"] - entrada, 3)} for x in pv["curva"]],
        "cota_regua_m": round(h + cota - entrada, 3),
    }
    if eta is None:
        return out
    perigo = eta <= p["horizonte_perigo_h"]
    pico = max(pv["pico_perigo_m"] if perigo else pv["pico_atencao_m"], cota)
    out["estado"] = "perigo" if perigo else "atencao"
    out["mancha"] = _impacto(modelo, pico) if com_mancha else None
    if eta == 0 and com_mancha:  # a água já passou da cota: a mancha de agora é o que já está alagado
        out["alagado"] = _impacto(modelo, entrada)
    out["nivel_previsto_m"] = round(h + pico - entrada, 3)
    lugar = "nas casas" if com_mancha else "a 1 m acima do normal"
    out["motivo"] = (f"a água já está {lugar}" if eta == 0 else
                     f"previsão: água {lugar} em {previsao.texto_eta(eta)} (às {_hora(agora, eta)})")
    return out


def _ajustar(r: dict, aj: dict, agora: datetime) -> dict:
    """Troca os números de um sensor pelos do painel dev, mantendo o resto coerente."""
    r = dict(r)
    if aj.get("nivel_m") is not None:
        novo = float(aj["nivel_m"])
        if r.get("normal_m") is not None:
            r["acima_do_normal_m"] = round(novo - r["normal_m"], 3)
        elif r.get("acima_do_normal_m") is not None and r.get("ultimo_nivel_m") is not None:
            r["acima_do_normal_m"] = round(r["acima_do_normal_m"] + novo - r["ultimo_nivel_m"], 3)
        r["ultimo_nivel_m"] = novo
    if aj.get("variacao_cm_h") is not None:
        r["subida_1h_m_h"] = r["subida_3h_m_h"] = float(aj["variacao_cm_h"]) / 100
    if aj.get("chuva_24h_mm") is not None:
        r["chuva_24h_mm"] = float(aj["chuva_24h_mm"])
    r["ultimo_nivel_em"] = r["ultima_leitura"] = analise.ts(agora)  # dado "de agora"
    return r


def nome_curto(nome: str) -> str:
    return nome.split(" — ")[0].split(" (")[0].strip()


def _chuva_prevista(c, sensor_id: str, agora: datetime, horas: int = 6) -> float:
    r = c.execute("SELECT coalesce(sum(chuva_mm), 0) FROM chuva_modelo WHERE sensor_id=? AND ts>? AND ts<=?",
                  (sensor_id, analise.ts(agora), analise.ts(agora + timedelta(hours=horas)))).fetchone()
    return float(r[0] or 0)


def situacao(c, ajustes: dict | None = None) -> dict:
    """Tudo que o mapa precisa numa chamada: sensores classificados e a lista de avisos.
    ajustes = {"parametros": {...previsao.PADRAO}, "sensores": {id: {nivel_m, variacao_cm_h, chuva_prev_mm,
    chuva_24h_mm, rajada_kmh}}}: números do painel dev, só nesta resposta."""
    ajustes = ajustes or {}
    p = {**previsao.PADRAO, **{k: float(v) for k, v in (ajustes.get("parametros") or {}).items() if k in previsao.PADRAO}}
    trocas = ajustes.get("sensores") or {}
    agora = regras.agora_local()
    mods = modelos()
    try:
        ventos = {v["sensor_id"]: v for v in vento.por_sensor(c)}
    except Exception:  # noqa: BLE001 - sem vento o resto continua
        ventos = {}
    linhas = c.execute("SELECT * FROM sensores WHERE ativo=1 ORDER BY nome").fetchall()
    curtos = [nome_curto(s["nome"]) for s in linhas]
    sensores, avisos = [], []
    for s, curto in zip(linhas, curtos):
        if curtos.count(curto) > 1:
            curto = s["nome"].split(" (")[0]
        r = analise.resumo(c, s["id"])
        abertos = [dict(a) for a in c.execute(
            "SELECT regra, nivel, mensagem, inicio FROM alertas WHERE sensor_id=? AND fim IS NULL", (s["id"],))]
        aj = trocas.get(s["id"])
        chuva_prev = _chuva_prevista(c, s["id"], agora)
        if aj:
            r = _ajustar(r, aj, agora)
            abertos = [a for a in abertos if a["regra"] != "sem_nivel"]
            if aj.get("chuva_prev_mm") is not None:
                chuva_prev = float(aj["chuva_prev_mm"])
        m = mods.get(s["id"])
        k = classificar(s, r, m, chuva_prev, p, agora)
        v = dict(ventos.get(s["id"], {}))
        if aj and aj.get("rajada_kmh") is not None:
            v["rajada_kmh"] = float(aj["rajada_kmh"])
            v.setdefault("de_onde", "SE")
        if aj and aj.get("vento_kmh") is not None:  # simulação: vento médio e direção
            v.update(vel_kmh=float(aj["vento_kmh"]), fonte="simulado", origem="simulação", ts=analise.ts(agora))
        if aj and aj.get("dir_graus") is not None:
            d = float(aj["dir_graus"]) % 360
            v.update(dir_graus=d, de_onde=["N", "NE", "L", "SE", "S", "SO", "O", "NO"][round(d / 45) % 8])
        item = {
            "id": s["id"], "nome": s["nome"], "curto": curto, "tipo": s["tipo"], "lat": s["lat"], "lon": s["lon"],
            "curso_dagua": s["curso_dagua"], "subbacia": s["subbacia"], "provisorio": bool(s["provisorio"]),
            "origem": s["origem"], "mede_nivel": s["tipo"] != "estacao",  # estação só de chuva/vento: bola sem onda
            "nivel_m": r.get("ultimo_nivel_m"), "nivel_em": r.get("ultimo_nivel_em"),
            "chuva_24h_mm": r.get("chuva_24h_mm"), "acima_do_normal_m": r.get("acima_do_normal_m"),
            "vento": {x: v.get(x) for x in ("vel_kmh", "rajada_kmh", "dir_graus", "de_onde", "fonte", "origem", "ts")} if v else None,
            "modelo": m and m["modelo"], "cota_perigo_m": m and m["cota_perigo_m"], "normal_m": r.get("normal_m"),
            "ajustado": bool(aj), **k,
        }
        sensores.append(item)
        arquivado = not r.get("ultima_leitura") or \
            datetime.fromisoformat(r["ultima_leitura"]) < agora - timedelta(days=3)
        if not arquivado:  # sensor só com dado histórico (ex.: replay de 16/08) não gera aviso
            avisos += _avisos_do_sensor(item, abertos)
    avisos = _juntar(avisos)
    # mais grave primeiro; no mesmo nível, o que chega antes
    avisos.sort(key=lambda a: (-ORDEM[a["nivel"]], a.get("eta_h") if a.get("eta_h") is not None else 99, -(a.get("casas") or 0)))
    casas = sum((x["mancha"] or {}).get("casas", 0) for x in sensores if x["estado"] == "perigo")
    return {"atualizado_em": analise.ts(agora), "parametros": p, "ajustado": bool(trocas or ajustes.get("parametros")),
            "sensores": sensores, "avisos": avisos,
            "resumo": {"perigo": sum(x["estado"] == "perigo" for x in sensores),
                       "atencao": sum(x["estado"] == "atencao" for x in sensores),
                       "casas_em_perigo": casas, "pontos": len(sensores)}}


def _fmt(v, casas=2):
    return f"{v:.{casas}f}".replace(".", ",")


def _avisos_do_sensor(x: dict, abertos) -> list[dict]:
    base = {"sensor_id": x["id"], "lat": x["lat"], "lon": x["lon"]}
    out = []
    var = x["variacao_cm_h"]
    t = x["tendencia"]
    ritmo = (f"Subindo: {_fmt(var, 1)} cm/h" if t == "sobe" else f"Descendo: {_fmt(abs(var), 1)} cm/h" if t == "desce"
             else "Estável" if t == "estavel" else "Sem leitura recente")
    nivel = f"Nível: {_fmt(x['nivel_m'])} m" if x["nivel_m"] is not None else "Sem nível"
    mancha = x["mancha"] or {}
    if x["estado"] in ("perigo", "atencao"):
        pv = x["previsao"] or {}
        eta = pv.get("eta_h")
        if eta == 0:
            titulo = f"{x['curto']}: água nas casas" if x["mancha"] is not None or x["modelo"] else f"{x['curto']} muito acima do normal"
        else:
            quando = f"em {previsao.texto_eta(eta)}"
            titulo = (f"{x['curto']}: água nas casas {quando}" if x["estado"] == "perigo" else
                      f"{x['curto']} pode chegar nas casas {quando}")
        detalhe = [nivel, ritmo]
        if eta:
            detalhe.append(f"Previsão: {_fmt(x['nivel_previsto_m'])} m · cota de inundação às {pv['eta_hora']}")
        if (pv.get("chuva_prev_6h_mm") or 0) >= 5:
            detalhe.append(f"{pv['chuva_prev_6h_mm']:.0f} mm previstos em 6 h")
        alagado = x.get("alagado") or {}
        if alagado.get("casas"):
            detalhe.append(f"~{alagado['casas']} casas já alagadas")
        if mancha.get("casas") and mancha.get("casas") != alagado.get("casas"):
            detalhe.append(f"~{mancha['casas']} casas na área prevista")
        out.append({**base, "nivel": x["estado"], "tipo": "nivel", "titulo": titulo, "detalhe": detalhe,
                    "motivo": x["motivo"], "casas": mancha.get("casas"), "eta_h": eta})
    for a in abertos:  # o que a mancha não cobre: sensor mudo e previsão de chuva
        if a["regra"] in ("sem_nivel", "previsao"):
            titulo = f"{x['curto']} sem leitura" if a["regra"] == "sem_nivel" else f"Chuva prevista em {x['curto']}"
            out.append({**base, "nivel": "perigo" if a["nivel"] == "alerta" else "atencao", "tipo": a["regra"],
                        "titulo": titulo, "detalhe": [a["mensagem"].replace(".", ",", 1) if a["regra"] == "sem_nivel" else a["mensagem"]],
                        "motivo": None, "casas": None})
    chuva = x["chuva_24h_mm"] or 0
    if chuva >= CHUVA_ATENCAO_MM:
        out.append({**base, "nivel": "atencao", "tipo": "chuva", "titulo": f"Chuva forte em {x['curto']}",
                    "detalhe": [f"{chuva:.0f} mm em 24 h", "Solo saturado"], "motivo": None, "casas": None,
                    "valor": chuva})
    v = x["vento"] or {}
    if (v.get("rajada_kmh") or 0) >= RAJADA_ATENCAO_KMH:
        det = ["Vento represando a Lagoa — acompanhar"] if v.get("de_onde") in VENTO_REPRESA else [f"Vento de {v.get('de_onde')}"]
        out.append({**base, "nivel": "atencao", "tipo": "vento",
                    "titulo": f"Rajadas de {v['rajada_kmh']:.0f} km/h em {x['curto']}", "detalhe": det,
                    "motivo": None, "casas": None, "valor": v["rajada_kmh"]})
    return out


def _juntar(avisos: list[dict]) -> list[dict]:
    """Chuva e vento costumam bater em vários sensores vizinhos: vira um aviso só, com o pior valor."""
    fica = [a for a in avisos if a["tipo"] not in ("chuva", "vento")
            and not (a["tipo"] == "sem_nivel" and a["nivel"] == "atencao")]
    mudos = [a for a in avisos if a["tipo"] == "sem_nivel" and a["nivel"] == "atencao"]
    if len(mudos) > 2:
        nomes = [a["titulo"].removesuffix(" sem leitura") for a in mudos]
        fica.append({**mudos[0], "sensor_id": None, "titulo": f"{len(mudos)} sensores sem leitura",
                     "detalhe": [", ".join(nomes[:4]) + (f" e mais {len(nomes) - 4}" if len(nomes) > 4 else "")]})
    else:
        fica += mudos
    for tipo in ("chuva", "vento"):
        grupo = [a for a in avisos if a["tipo"] == tipo]
        if not grupo:
            continue
        pior = max(grupo, key=lambda a: a["valor"])
        if len(grupo) > 1:
            pior = {**pior, "detalhe": pior["detalhe"] + [f"{len(grupo)} pontos"]}
        fica.append(pior)
    return fica
