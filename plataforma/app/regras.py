"""Regras de alerta. Cada regra devolve (nivel, mensagem, valor) ou None.

Regras:
- cota: nível passou da cota de atenção ou de alerta do sensor (só se o sensor estiver calibrado);
- subida: nível subindo rápido (m por hora), funciona sem calibrar;
- acima_normal: nível acima da mediana dos últimos 7 dias, funciona sem calibrar;
- sem_nivel: o sensor parou de mandar o nível. Se parou com outro alerta aberto, vira ALERTA
  (foi o que aconteceu no Arroio Pelotas em 16/08/2026, às 11h40);
- previsao: chuva prevista nas próximas 24 h no ponto (Open-Meteo).

O modelo de IA de correlação pode entrar aqui depois como mais uma regra.
"""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from . import analise, config
from .db import limiar

ORDEM = {"atencao": 1, "alerta": 2}


def agora_local() -> datetime:
    return datetime.now(ZoneInfo(config.FUSO)).replace(tzinfo=None, microsecond=0)


def _faixa(valor, atencao, alerta):
    if valor is None:
        return None
    if alerta is not None and valor >= alerta:
        return "alerta"
    if atencao is not None and valor >= atencao:
        return "atencao"
    return None


def condicoes(c, s, agora: datetime) -> dict:
    r = analise.resumo(c, s["id"], agora)
    out = {}
    niv = r.get("ultimo_nivel_m")
    f = _faixa(niv, s["nivel_atencao_m"], s["nivel_alerta_m"])
    out["cota"] = f and (f, f"Nível {niv:.2f} m passou da cota de {'alerta' if f == 'alerta' else 'atenção'}", niv)
    sub = r.get("subida_1h_m_h")
    f = _faixa(sub, limiar(s, "subida_atencao_m_h"), limiar(s, "subida_alerta_m_h"))
    out["subida"] = f and (f, f"Nível subindo {sub * 100:.0f} cm por hora", sub)
    acima = r.get("acima_do_normal_m")
    f = _faixa(acima, limiar(s, "acima_normal_atencao_m"), limiar(s, "acima_normal_alerta_m"))
    out["acima_normal"] = f and (f, f"Nível {acima:.2f} m acima do normal dos últimos 7 dias", acima)

    out["sem_nivel"] = None
    if r.get("ultimo_nivel_em"):
        parado = (agora - datetime.fromisoformat(r["ultimo_nivel_em"])).total_seconds() / 60
        if parado > limiar(s, "max_sem_nivel_min"):
            outros = c.execute("SELECT count(*) FROM alertas WHERE sensor_id=? AND fim IS NULL AND regra IN "
                               "('cota','subida','acima_normal')", (s["id"],)).fetchone()[0]
            nivel = "alerta" if outros else "atencao"
            msg = f"Sem leitura de nível há {parado / 60:.1f} h" + (" — parou no meio de uma subida" if outros else "")
            out["sem_nivel"] = (nivel, msg, round(parado, 0))
    elif r.get("ultima_leitura"):  # manda dado (ex.: só chuva), mas nenhum nível em 30 dias
        out["sem_nivel"] = ("atencao", "Estação manda dados, mas nenhum nível nos últimos 30 dias", None)

    fim = c.execute("SELECT max(ts) FROM chuva_modelo WHERE sensor_id=?", (s["id"],)).fetchone()[0]
    out["previsao"] = None
    if fim and fim > analise.ts(agora):
        mm = c.execute("SELECT coalesce(sum(chuva_mm),0) FROM chuva_modelo WHERE sensor_id=? AND ts>? AND ts<=?",
                       (s["id"], analise.ts(agora), analise.ts(agora + timedelta(hours=24)))).fetchone()[0]
        f = _faixa(mm, config.PADRAO["chuva_prev_atencao_mm"], config.PADRAO["chuva_prev_alerta_mm"])
        out["previsao"] = f and (f, f"Previsão de {mm:.0f} mm nas próximas 24 h no ponto", round(mm, 1))
    return out


def avaliar(c, s, agora: datetime | None = None) -> list[dict]:
    """Abre, escala ou encerra os alertas do sensor. Devolve o que mudou."""
    if agora is None:
        r = c.execute("SELECT max(ts) FROM leituras WHERE sensor_id=?", (s["id"],)).fetchone()[0]
        agora = datetime.fromisoformat(r) if r else agora_local()
    t = analise.ts(agora)
    mudou = []
    for regra, cond in condicoes(c, s, agora).items():
        aberto = c.execute("SELECT * FROM alertas WHERE sensor_id=? AND regra=? AND fim IS NULL",
                           (s["id"], regra)).fetchone()
        if cond and not aberto:
            nivel, msg, valor = cond
            cur = c.execute("INSERT INTO alertas (sensor_id, regra, nivel, mensagem, valor, inicio, atualizado_em) "
                            "VALUES (?,?,?,?,?,?,?)", (s["id"], regra, nivel, msg, valor, t, t))
            mudou.append({"id": cur.lastrowid, "sensor_id": s["id"], "regra": regra, "nivel": nivel, "evento": "aberto", "mensagem": msg, "em": t})
        elif cond and aberto:
            nivel, msg, valor = cond
            # mantém o pior nível do episódio; só escala, não rebaixa enquanto estiver aberto
            novo = nivel if ORDEM[nivel] > ORDEM[aberto["nivel"]] else aberto["nivel"]
            c.execute("UPDATE alertas SET nivel=?, mensagem=?, valor=?, atualizado_em=? WHERE id=?",
                      (novo, msg, valor, t, aberto["id"]))
            if novo != aberto["nivel"]:
                mudou.append({"id": aberto["id"], "sensor_id": s["id"], "regra": regra, "nivel": novo, "evento": "escalado", "mensagem": msg, "em": t})
        elif not cond and aberto:
            c.execute("UPDATE alertas SET fim=?, atualizado_em=? WHERE id=?", (t, t, aberto["id"]))
            mudou.append({"id": aberto["id"], "sensor_id": s["id"], "regra": regra, "nivel": aberto["nivel"], "evento": "encerrado", "em": t})
    return mudou


def avaliar_todos(c, so_ao_vivo: bool = True) -> list[dict]:
    """Roda as regras em todos os sensores com a hora real (pega sensor que ficou mudo).

    Com so_ao_vivo, ignora sensores sem leitura há mais de 3 dias (dados históricos ou de replay).
    """
    agora = agora_local()
    mudou = []
    for s in c.execute("SELECT * FROM sensores WHERE ativo=1").fetchall():
        ult = c.execute("SELECT max(ts) FROM leituras WHERE sensor_id=?", (s["id"],)).fetchone()[0]
        if ult is None or (so_ao_vivo and datetime.fromisoformat(ult) < agora - timedelta(days=3)):
            continue
        mudou += avaliar(c, s, agora)
    return mudou
