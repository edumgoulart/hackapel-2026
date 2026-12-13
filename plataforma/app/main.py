"""API da plataforma de monitoramento de nível d'água de Pelotas.

Rodar (da raiz do repo):  .venv/bin/uvicorn plataforma.app.main:app --reload
Documentação interativa:   http://localhost:8000/docs
"""
import asyncio
import json
import re
import secrets
import unicodedata
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal

from fastapi import Body, Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import analise, camadas, config, db, fontes, regras, risco, tempo, vento

ESTATICO = Path(__file__).parent / "static"
CAMPOS_EDITAVEIS = ["nome", "tipo", "curso_dagua", "lat", "lon", "referencia", "nivel_atencao_m", "nivel_alerta_m",
                    "subida_atencao_m_h", "subida_alerta_m_h", "acima_normal_atencao_m", "acima_normal_alerta_m",
                    "max_sem_nivel_min", "provisorio", "ativo"]


# ---------- modelos ----------

class SensorNovo(BaseModel):
    nome: str
    lat: float = Field(ge=-32.5, le=-31.0)
    lon: float = Field(ge=-53.0, le=-51.5)
    tipo: Literal["canal", "arroio", "lagoa", "casa_bombas"] = "canal"
    id: str | None = None
    curso_dagua: str | None = None
    referencia: str | None = "Altura da água acima do fundo"
    nivel_atencao_m: float | None = None
    nivel_alerta_m: float | None = None
    origem: Literal["proprio", "ana"] = "proprio"
    codigo_externo: str | None = None
    provisorio: int = 1


class SensorEdicao(BaseModel):
    nome: str | None = None
    tipo: Literal["canal", "arroio", "lagoa", "casa_bombas"] | None = None
    curso_dagua: str | None = None
    lat: float | None = None
    lon: float | None = None
    referencia: str | None = None
    nivel_atencao_m: float | None = None
    nivel_alerta_m: float | None = None
    subida_atencao_m_h: float | None = None
    subida_alerta_m_h: float | None = None
    acima_normal_atencao_m: float | None = None
    acima_normal_alerta_m: float | None = None
    max_sem_nivel_min: float | None = None
    provisorio: int | None = None
    ativo: int | None = None


class Leitura(BaseModel):
    ts: datetime = Field(description="Hora local de Pelotas. Ex.: 2026-08-16T07:20:00")
    nivel_m: float | None = Field(None, description="Nível em metros, na referência do sensor")
    chuva_mm: float | None = Field(None, description="Chuva desde a leitura anterior, se o sensor medir")
    confianca: float | None = Field(None, ge=0, le=1, description="Confiança do modelo de IA, de 0 a 1")
    sinal_dbm: float | None = Field(None, ge=-150, le=0, description="Sinal do rádio do aparelho (NB-IoT), em dBm")
    bateria_pct: float | None = Field(None, ge=0, le=100, description="Bateria do aparelho, em %")


class LoteLeituras(BaseModel):
    sensor_id: str
    fonte: Literal["sensor", "ia_camera", "ana", "simulado"] = "sensor"
    leituras: list[Leitura] = Field(min_length=1, max_length=10000)


# ---------- infraestrutura ----------

def exige_chave(x_chave: str | None = Header(None)):
    if config.CHAVE_INGESTAO and not secrets.compare_digest(x_chave or "", config.CHAVE_INGESTAO):
        raise HTTPException(401, "Cabeçalho X-Chave ausente ou errado")


def slug(txt: str) -> str:
    t = unicodedata.normalize("NFKD", txt).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:40] or "sensor"


def inserir_sensor(c, s: dict) -> dict:
    lugar = camadas.onde(s["lat"], s["lon"])
    s = {**s, "curso_dagua": s.get("curso_dagua") or lugar["curso_dagua"], "subbacia": lugar["subbacia"]}
    s["id"] = s.get("id") or f"{slug(s['nome'])}-{secrets.token_hex(2)}"
    cols = [k for k in ["id", "nome", "tipo", "curso_dagua", "subbacia", "lat", "lon", "origem", "codigo_externo",
                        "referencia", "nivel_atencao_m", "nivel_alerta_m", "subida_atencao_m_h", "subida_alerta_m_h",
                        "acima_normal_atencao_m", "acima_normal_alerta_m", "max_sem_nivel_min", "provisorio", "ativo"] if k in s]
    c.execute(f"INSERT INTO sensores ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})", [s[k] for k in cols])
    return {**s, "lugar": lugar}


def semear():
    with db.sessao() as c:
        if c.execute("SELECT count(*) FROM sensores").fetchone()[0]:
            return
        for s in json.loads(config.SENSORES_INICIAIS.read_text(encoding="utf-8")):
            inserir_sensor(c, s)


async def coleta_periodica():
    while True:
        await asyncio.sleep(config.COLETA_MIN * 60)
        try:
            with db.sessao() as c:
                await asyncio.to_thread(fontes.coletar_tudo, c)
        except Exception as e:  # noqa: BLE001
            print("coleta falhou:", e)


async def regras_periodicas():
    """A cada 5 min roda as regras com a hora real, para pegar sensor que ficou mudo."""
    while True:
        await asyncio.sleep(300)
        with db.sessao() as c:
            regras.avaliar_todos(c)


@asynccontextmanager
async def ciclo(app: FastAPI):
    db.criar()
    semear()
    tarefas = [asyncio.create_task(regras_periodicas())]
    if config.COLETA_MIN > 0:
        tarefas.append(asyncio.create_task(coleta_periodica()))
    yield
    for t in tarefas:
        t.cancel()


app = FastAPI(title="Pelotas Resiliente — nível d'água", version="0.1", lifespan=ciclo,
              description="Sensores de nível em canais, arroios e no São Gonçalo; regras de alerta; dados públicos.")
app.add_middleware(GZipMiddleware, minimum_size=2000)  # as camadas do mapa são GeoJSON grandes


def conexao():
    c = db.conectar()
    try:
        yield c
        c.commit()
    finally:
        c.close()


def sensor_ou_404(c, sensor_id: str):
    s = c.execute("SELECT * FROM sensores WHERE id=?", (sensor_id,)).fetchone()
    if not s:
        raise HTTPException(404, f"Sensor {sensor_id} não existe")
    return s


def estado(c, sensor_id: str) -> str:
    """normal | atencao | alerta | sem_dado"""
    r = c.execute("SELECT nivel FROM alertas WHERE sensor_id=? AND fim IS NULL", (sensor_id,)).fetchall()
    niveis = {x["nivel"] for x in r}
    if "alerta" in niveis:
        return "alerta"
    if "atencao" in niveis:
        return "atencao"
    tem = c.execute("SELECT 1 FROM leituras WHERE sensor_id=? LIMIT 1", (sensor_id,)).fetchone()
    return "normal" if tem else "sem_dado"


# ---------- rotas: sensores ----------

@app.get("/api/sensores", tags=["sensores"], summary="Sensores em GeoJSON, com estado e resumo")
def listar_sensores(c=Depends(conexao)):
    feats = []
    for s in c.execute("SELECT * FROM sensores WHERE ativo=1 ORDER BY nome").fetchall():
        p = dict(s)
        p.pop("lat"), p.pop("lon")
        p["estado"] = estado(c, s["id"])
        p["resumo"] = analise.resumo(c, s["id"])
        feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [s["lon"], s["lat"]]}, "properties": p})
    return {"type": "FeatureCollection", "features": feats}


@app.get("/api/sensores/{sensor_id}", tags=["sensores"])
def ver_sensor(sensor_id: str, c=Depends(conexao)):
    s = dict(sensor_ou_404(c, sensor_id))
    return {**s, "estado": estado(c, sensor_id), "resumo": analise.resumo(c, sensor_id),
            "limiares_efetivos": {k: db.limiar(s, k) for k in config.PADRAO if k in s}}


@app.post("/api/sensores", tags=["sensores"], status_code=201, dependencies=[Depends(exige_chave)],
          summary="Cria um sensor. Curso d'água e sub-bacia são achados pelo ponto")
def criar_sensor(novo: SensorNovo, c=Depends(conexao)):
    if novo.id and c.execute("SELECT 1 FROM sensores WHERE id=?", (novo.id,)).fetchone():
        raise HTTPException(409, "Já existe sensor com esse id")
    return inserir_sensor(c, novo.model_dump(exclude_none=True))


@app.patch("/api/sensores/{sensor_id}", tags=["sensores"], dependencies=[Depends(exige_chave)])
def editar_sensor(sensor_id: str, ed: SensorEdicao, c=Depends(conexao)):
    sensor_ou_404(c, sensor_id)
    mud = {k: v for k, v in ed.model_dump(exclude_unset=True).items() if k in CAMPOS_EDITAVEIS}
    if "lat" in mud or "lon" in mud:
        s = c.execute("SELECT lat, lon FROM sensores WHERE id=?", (sensor_id,)).fetchone()
        lugar = camadas.onde(mud.get("lat", s["lat"]), mud.get("lon", s["lon"]))
        mud.setdefault("curso_dagua", lugar["curso_dagua"])
        mud["subbacia"] = lugar["subbacia"]
    if mud:
        c.execute(f"UPDATE sensores SET {', '.join(f'{k}=?' for k in mud)} WHERE id=?", [*mud.values(), sensor_id])
    return ver_sensor(sensor_id, c)


@app.delete("/api/sensores/{sensor_id}", tags=["sensores"], status_code=204, dependencies=[Depends(exige_chave)])
def apagar_sensor(sensor_id: str, c=Depends(conexao)):
    sensor_ou_404(c, sensor_id)
    c.execute("DELETE FROM sensores WHERE id=?", (sensor_id,))


@app.get("/api/onde", tags=["sensores"], summary="Curso d'água e sub-bacia de um ponto do mapa")
def onde(lat: float, lon: float):
    return camadas.onde(lat, lon)


# ---------- rotas: leituras ----------

@app.post("/api/leituras", tags=["leituras"], dependencies=[Depends(exige_chave)],
          summary="Recebe leituras de um sensor ou do modelo de IA e roda as regras de alerta")
def receber_leituras(lote: LoteLeituras, c=Depends(conexao)):
    s = sensor_ou_404(c, lote.sensor_id)
    linhas = [(lote.sensor_id, analise.ts(l.ts.replace(tzinfo=None)), l.nivel_m, l.chuva_mm, lote.fonte, l.confianca,
               l.sinal_dbm, l.bateria_pct) for l in lote.leituras]
    c.executemany("INSERT OR REPLACE INTO leituras (sensor_id, ts, nivel_m, chuva_mm, fonte, confianca, sinal_dbm, bateria_pct) "
                  "VALUES (?,?,?,?,?,?,?,?)", linhas)
    agora = max(l.ts.replace(tzinfo=None) for l in lote.leituras)
    mudou = regras.avaliar(c, s, agora)
    return {"inseridas": len(linhas), "alertas": mudou, "estado": estado(c, lote.sensor_id)}


@app.get("/api/sensores/{sensor_id}/serie", tags=["leituras"], summary="Série do sensor, por hora ou bruta")
def serie(sensor_id: str, horas: int = Query(48, ge=1, le=24 * 90), agregacao: Literal["hora", "bruto"] = "hora",
          ate: datetime | None = None, c=Depends(conexao)):
    sensor_ou_404(c, sensor_id)
    if ate is None:
        r = c.execute("SELECT max(ts) FROM leituras WHERE sensor_id=?", (sensor_id,)).fetchone()[0]
        if r is None:
            return []
        ate = datetime.fromisoformat(r)
    d = analise.leituras(c, sensor_id, analise.ts(ate - timedelta(hours=horas)), analise.ts(ate))
    if agregacao == "hora":
        d = analise.por_hora(d)
    d["ts"] = d.ts.dt.strftime(analise.FMT)
    return json.loads(d.to_json(orient="records"))


@app.get("/api/sensores/{sensor_id}/tempo", tags=["dados públicos"],
         summary="Tempo no ponto do sensor (Open-Meteo): agora, o dia de hoje e as próximas 24 h")
def tempo_no_sensor(sensor_id: str, c=Depends(conexao)):
    s = sensor_ou_404(c, sensor_id)
    try:
        return tempo.no_ponto(s["lat"], s["lon"])
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"Open-Meteo fora do ar: {e}") from e


@app.get("/api/sensores/{sensor_id}/aparelho", tags=["sensores"],
         summary="Saúde do aparelho: online, sinal, bateria, leituras em 24 h")
def aparelho(sensor_id: str, c=Depends(conexao)):
    return tempo.aparelho(c, sensor_ou_404(c, sensor_id))


@app.get("/api/sensores/{sensor_id}/correlacao", tags=["análise"],
         summary="Correlação chuva → subida do nível, por atraso em horas")
def correlacao(sensor_id: str, dias: int = Query(30, ge=1, le=365), c=Depends(conexao)):
    sensor_ou_404(c, sensor_id)
    return analise.correlacao(c, sensor_id, dias)


# ---------- rotas: alertas ----------

@app.get("/api/alertas", tags=["alertas"], summary="Alertas, com o lugar de cada um")
def alertas(ativos: bool = True, sensor_id: str | None = None, limite: int = Query(200, le=2000), c=Depends(conexao)):
    q = ("SELECT a.*, s.nome AS sensor_nome, s.lat, s.lon, s.curso_dagua, s.subbacia, s.tipo "
         "FROM alertas a JOIN sensores s ON s.id=a.sensor_id WHERE 1=1")
    p = []
    if ativos:
        q += " AND a.fim IS NULL"
    if sensor_id:
        q, p = q + " AND a.sensor_id=?", p + [sensor_id]
    q += " ORDER BY CASE a.nivel WHEN 'alerta' THEN 0 ELSE 1 END, a.inicio DESC LIMIT ?"
    return [dict(r) for r in c.execute(q, p + [limite]).fetchall()]


@app.delete("/api/alertas", tags=["alertas"], dependencies=[Depends(exige_chave)],
            summary="Apaga o histórico de alertas de um sensor (para repetir uma simulação)")
def limpar_alertas(sensor_id: str, c=Depends(conexao)):
    n = c.execute("DELETE FROM alertas WHERE sensor_id=?", (sensor_id,)).rowcount
    return {"apagados": n}


@app.post("/api/alertas/avaliar", tags=["alertas"], dependencies=[Depends(exige_chave)],
          summary="Roda as regras agora em todos os sensores ao vivo")
def avaliar_agora(c=Depends(conexao)):
    return regras.avaliar_todos(c)


# ---------- rotas: dados públicos e camadas ----------

@app.post("/api/coletas/publicas", tags=["dados públicos"], dependencies=[Depends(exige_chave)],
          summary="Puxa ANA (sensores públicos) e chuva do Open-Meteo (todos os sensores)")
def coletar(dias: int = Query(2, ge=1, le=30), c=Depends(conexao)):
    return fontes.coletar_tudo(c, dias)


@app.get("/api/camadas/cursos_dagua", tags=["mapa"], summary="Canais de macrodrenagem (GeoPelotas) e arroios (OSM)")
def cursos():
    return camadas.cursos_geojson()


@app.get("/api/camadas/subbacias", tags=["mapa"], summary="Sub-bacias oficiais com domicílios até 2 m")
def subbacias():
    return camadas.subbacias_geojson()


@app.get("/api/camadas/bairros", tags=["mapa"], summary="Contorno dos bairros (microrregiões do kit)")
def bairros():
    return camadas.bairros_geojson()


@app.get("/api/camadas/agua", tags=["mapa"], summary="Lagoa dos Patos, São Gonçalo e lagoas (OpenStreetMap)")
def agua():
    return camadas.agua_geojson()


@app.get("/api/camadas/zonas_baixas", tags=["mapa"],
         summary="Quadrados de 250 m com domicílios até 1 m acima do curso d'água, por classe")
def zonas_baixas():
    return camadas.zonas_baixas_geojson()


@app.get("/api/camadas/casas_bombas", tags=["mapa"], summary="Casas de bombas conhecidas (só as que têm coordenada)")
def casas_bombas():
    return camadas.CASAS_BOMBAS


@app.get("/api/vento", tags=["dados públicos"], summary="Última medição de vento em cada estação (DC-RS e METAR)")
def vento_agora(c=Depends(conexao)):
    return vento.ultimo(c)


@app.get("/api/vento/sensores", tags=["dados públicos"],
         summary="Vento agora em cada sensor: medido na estação a até 3 km ou do modelo Open-Meteo")
def vento_sensores(c=Depends(conexao)):
    return vento.por_sensor(c)


@app.get("/api/camadas/rios_regiao", tags=["mapa"], summary="Rios e arroios da região toda (OSM), só contexto")
def rios_regiao():
    return camadas.rios_regiao_geojson()


@app.get("/api/camadas/manchas_baixas", tags=["mapa"],
         summary="Manchas contínuas de casas até 1 m acima do curso d'água (margem ribeirinha e escoamento urbano)")
def manchas_baixas():
    return camadas.manchas_baixas_geojson()


@app.get("/api/camadas/vias", tags=["mapa"], summary="BRs e avenidas principais (OSM)")
def vias():
    return camadas.vias_geojson()


@app.get("/api/camadas/regioes", tags=["mapa"], summary="Macrorregiões administrativas da cidade (juntando os bairros)")
def regioes():
    return camadas.regioes_geojson()


@app.get("/api/camadas/ruas", tags=["mapa"], summary="Ruas da zona urbana (OSM)")
def ruas():
    return camadas.ruas_geojson()


@app.get("/api/camadas/municipio", tags=["mapa"], summary="Contorno do município (IBGE)")
def municipio():
    return camadas.municipio_geojson()


@app.get("/api/camadas/lugares", tags=["mapa"], summary="Nomes de cidades, bairros e localidades (OSM)")
def lugares():
    return camadas.lugares_geojson()


# ---------- rotas: situação e manchas (o que o mapa desenha) ----------

@app.get("/api/situacao", tags=["mapa"],
         summary="Tudo que o mapa precisa: sensores com estado (perigo/atenção/normal), tendência, mancha e avisos")
def situacao(c=Depends(conexao)):
    return risco.situacao(c)


@app.post("/api/situacao/simulada", tags=["mapa"],
          summary="A mesma situação, com números trocados (painel dev). Nada é gravado")
def situacao_simulada(ajustes: dict = Body(default_factory=dict), c=Depends(conexao)):
    return risco.situacao(c, ajustes)


@app.get("/api/manchas/{sensor_id}", tags=["mapa"],
         summary="Quantas casas, escolas e unidades de saúde cada nível do sensor alaga (curva pré-calculada)")
def curva_mancha(sensor_id: str):
    m = risco.modelos().get(sensor_id)
    if not m:
        raise HTTPException(404, "Sem mancha calculada para este sensor (rode plataforma/scripts/gerar_manchas.py)")
    return {**{k: m[k] for k in ("modelo", "cota_perigo_m", "nivel_min_m", "nivel_max_m", "passo_m", "nivel_limite_m", "bacia")},
            "curva": [{"nivel_m": cm / 100, **v} for cm, v in sorted(m["curva"].items())]}


@app.get("/api/manchas/{sensor_id}/{nivel_cm}", tags=["mapa"],
         summary="Mancha (GeoJSON) que o sensor alaga nesse nível, em cm. Pode guardar em cache. "
                 "Com ?menos=N, tira a mancha do nível N (a zona de aviso sem o que já está alagado)")
def mancha(sensor_id: str, nivel_cm: int, menos: int | None = None):
    g = risco.mancha_geojson(sensor_id, nivel_cm) if menos is None else risco.mancha_sem(sensor_id, nivel_cm, menos)
    if g is None:
        raise HTTPException(404, "Nível fora da curva ou sem área alagada")
    m = risco.modelos()[sensor_id]["curva"][nivel_cm]
    corpo = '{"type":"Feature","properties":' + json.dumps({"sensor_id": sensor_id, "nivel_cm": nivel_cm, **m}) + ',"geometry":' + g + "}"
    return Response(corpo, media_type="application/geo+json", headers={"Cache-Control": "no-cache"})


@app.get("/api/cenarios", tags=["simulação"],
         summary="Cenários do painel Simular: bacia inteira, cidade toda, lagoa com e sem dique, com a curva de cada um")
def lista_cenarios(c=Depends(conexao)):
    mods = risco.modelos()
    ativos = c.execute("SELECT id, subbacia FROM sensores WHERE ativo=1").fetchall()

    def sensores(cid, nome):  # quem está nesse cenário: os sensores da bacia, todos (cidade) ou os de lagoa
        if cid.startswith("bacia/"):
            return [s["id"] for s in ativos if s["subbacia"] == nome]
        if cid == "cidade/canais":
            return [s["id"] for s in ativos]
        return [s["id"] for s in ativos if (mods.get(s["id"]) or {}).get("modelo") == "lagoa"]
    return [{**{k: v for k, v in x.items() if k != "curva"}, "sensores": sensores(cid, x["nome"]),
             "curva": [{"nivel_m": cm / 100, **v} for cm, v in sorted(x["curva"].items())]} for cid, x in risco.cenarios().items()]


@app.get("/api/cenarios/mancha", tags=["simulação"],
         summary="Mancha (GeoJSON) de um cenário num nível, em cm. Ex.: ?id=lagoa/sem_dique&cm=310",
         description="Com ?menos=N, tira a mancha do nível N (na chuva: a margem baixa que já fica molhada no normal)")
def mancha_cenario(id: str, cm: int, menos: int | None = None):
    x = risco.cenarios().get(id)
    if not x or cm not in x["curva"]:
        raise HTTPException(404, "Cenário ou nível desconhecido")
    g = risco.cenario_geojson(id, cm) if menos is None else risco.mancha_sem(id, cm, menos)
    props = json.dumps({"id": id, "nivel_cm": cm, **x["curva"][cm]})
    corpo = '{"type":"Feature","properties":' + props + ',"geometry":' + (g or "null") + "}"
    return Response(corpo, media_type="application/geo+json", headers={"Cache-Control": "no-cache"})


@app.get("/api/camadas/alagadas_2024", tags=["mapa"], summary="Áreas que alagaram em 2024 (só a causa)")
def alagadas_2024():
    return camadas.alagadas_2024_geojson()


@app.get("/api/camadas/cotas", tags=["mapa"], summary="Áreas abaixo de 2 m ou 4 m (Decreto 7.072/2025)")
def cotas(ate_m: int = Query(2, description="2 ou 4")):
    if ate_m not in (2, 4):
        raise HTTPException(422, "ate_m deve ser 2 ou 4")
    return camadas.cotas_geojson(ate_m)


@app.get("/api/camadas/risco_2024", tags=["mapa"], summary="Mapa de risco da Defesa Civil de 07/05/2024")
def risco_2024():
    return camadas.risco_2024_geojson()


@app.get("/api/camadas/escolas", tags=["mapa"], summary="Escolas (kit) e faculdades/ensino técnico (OpenStreetMap)")
def escolas_camada():
    return camadas.escolas_geojson()


@app.get("/api/camadas/saude", tags=["mapa"], summary="UBS e hospitais")
def saude_camada():
    return camadas.saude_geojson()


@app.get("/api/sugestoes", tags=["mapa"], summary="Pontos onde ainda faltam sensores de nível, com o motivo")
def sugestoes():
    return camadas.sugestoes_sensores()


@app.get("/api/saude", tags=["mapa"])
def saude(c=Depends(conexao)):
    return {"ok": True, "sensores": c.execute("SELECT count(*) FROM sensores").fetchone()[0],
            "leituras": c.execute("SELECT count(*) FROM leituras").fetchone()[0],
            "alertas_ativos": c.execute("SELECT count(*) FROM alertas WHERE fim IS NULL").fetchone()[0]}


@app.get("/", include_in_schema=False)
def inicio():
    return FileResponse(ESTATICO / "index.html")


app.mount("/static", StaticFiles(directory=ESTATICO), name="static")
