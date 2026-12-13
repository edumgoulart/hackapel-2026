"""Vento medido nas estações: Defesa Civil RS (rede hidrometeorológica) e METAR do aeroporto.

GET /api/vento devolve a última medição de cada estação. Se a última coleta tiver mais de
20 min, busca de novo nas fontes (a API da DC-RS aceita 15 consultas por minuto).
"""
import json
import threading
import urllib.request
from datetime import datetime, timedelta, timezone

from . import regras

ESTACOES = [  # id, nome, lat, lon, fonte, código
    ("dcrs-z3", "Colônia Z3 (DC-RS)", -31.7023, -52.1566, "dcrs", "DCRS-00039"),
    ("dcrs-eclusa", "Eclusa do São Gonçalo (DC-RS)", -31.8109, -52.3890, "dcrs", "DCRS-00063"),
    ("dcrs-arroio-pelotas", "Arroio Pelotas, zona rural (DC-RS)", -31.5928, -52.4115, "dcrs", "DCRS-00062"),
    ("metar-sbpk", "Aeroporto de Pelotas (METAR)", -31.717, -52.328, "metar", "SBPK"),
]

ESQUEMA = """
CREATE TABLE IF NOT EXISTS vento (
    estacao_id TEXT NOT NULL,
    ts TEXT NOT NULL,                -- hora local
    dir_graus REAL,                  -- de onde o vento vem (0 = norte, 90 = leste)
    vel_kmh REAL,                    -- velocidade média
    rajada_kmh REAL,
    PRIMARY KEY (estacao_id, ts)
);
"""

DCRS_URL = "https://redehidrometeorologica.defesacivil.rs.gov.br/graphql"
# A API só aceita o texto exato da consulta que o site oficial usa.
DCRS_QUERY = """
    query Historic($stationCode: String!, $startDate: String!, $endDate: String!, $interval: QueryInterval) {
  historic(
    system: Qualle_Hidrometeorologia
    client: "casa-militar-defesa-civil-rs"
    stationCode: $stationCode
    startDate: $startDate
    endDate: $endDate
    interval: $interval
    opts: { ordenacao: ASC }
  )
}"""
UA = {"User-Agent": "plataforma-hackapel/0.1", "Content-Type": "application/json"}
_trava = threading.Lock()
_ultima_coleta: datetime | None = None


def _dcrs(codigo: str, inicio: datetime, fim: datetime) -> list[tuple]:
    corpo = {"query": DCRS_QUERY, "operationName": "Historic", "variables": {
        "stationCode": codigo, "startDate": f"{inicio:%Y-%m-%d %H:%M:%S}", "endDate": f"{fim:%Y-%m-%d %H:%M:%S}",
        "interval": "HOUR_1"}}
    req = urllib.request.Request(DCRS_URL, data=json.dumps(corpo).encode(), headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        resp = json.loads(r.read())
    if resp.get("errors"):
        raise RuntimeError(resp["errors"][0].get("message"))
    itens = resp["data"]["historic"]["items"]
    return [(i["ts"][:19], i.get("vento_dir"), i.get("vento_vel_med"), i.get("vento_vel_max")) for i in itens]


def _metar(icao: str) -> list[tuple]:
    url = f"https://aviationweather.gov/api/data/metar?ids={icao}&format=json&hours=6"
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        obs = json.loads(r.read())
    out = []
    for o in obs:
        t = datetime.fromtimestamp(o["obsTime"], timezone.utc).replace(tzinfo=None) - timedelta(hours=3)  # UTC -> hora local
        kt = 1.852
        d = o.get("wdir")
        out.append((t.strftime("%Y-%m-%dT%H:%M:%S"), d if isinstance(d, (int, float)) else None,
                    o.get("wspd") and o["wspd"] * kt, o.get("wgst") and o["wgst"] * kt))
    return out


def coletar(c) -> dict:
    c.executescript(ESQUEMA)
    fim = regras.agora_local()
    rel = {}
    for eid, _, _, _, fonte, cod in ESTACOES:
        try:
            linhas = _dcrs(cod, fim - timedelta(hours=6), fim) if fonte == "dcrs" else _metar(cod)
            c.executemany("INSERT OR REPLACE INTO vento VALUES (?,?,?,?,?)", [(eid, *l) for l in linhas])
            rel[eid] = len(linhas)
        except Exception as e:  # noqa: BLE001 - uma fonte fora do ar não derruba as outras
            rel[eid] = f"erro: {e}"
    c.commit()
    return rel


def ultimo(c, atualizar: bool = True) -> list[dict]:
    """Última medição de cada estação (busca nas fontes se a coleta estiver velha)."""
    global _ultima_coleta
    c.executescript(ESQUEMA)
    if atualizar and (_ultima_coleta is None or regras.agora_local() - _ultima_coleta > timedelta(minutes=20)):
        with _trava:
            if _ultima_coleta is None or regras.agora_local() - _ultima_coleta > timedelta(minutes=20):
                coletar(c)
                _ultima_coleta = regras.agora_local()
    out = []
    for eid, nome, lat, lon, fonte, cod in ESTACOES:
        r = c.execute("SELECT * FROM vento WHERE estacao_id=? AND dir_graus IS NOT NULL ORDER BY ts DESC LIMIT 1",
                      (eid,)).fetchone()
        out.append({"id": eid, "nome": nome, "lat": lat, "lon": lon, "fonte": fonte, "codigo": cod,
                    "ts": r and r["ts"], "dir_graus": r and r["dir_graus"],
                    "vel_kmh": r and r["vel_kmh"] and round(r["vel_kmh"], 1),
                    "rajada_kmh": r and r["rajada_kmh"] and round(r["rajada_kmh"], 1),
                    "de_onde": r and r["dir_graus"] is not None and rumo(r["dir_graus"])})
    return out


def rumo(graus: float) -> str:
    return ["N", "NE", "L", "SE", "S", "SO", "O", "NO"][int((graus % 360 + 22.5) // 45) % 8]


# ---------- vento em cada sensor ----------
# Estação com medição a até RAIO_MEDIDO_KM do sensor e com menos de 3 h: usa a medição.
# Senão, usa o vento atual do modelo do Open-Meteo no ponto do sensor (uma chamada para todos).
RAIO_MEDIDO_KM = 3
_modelo = {"quando": None, "chave": None, "dados": {}}


def _km(a_lat, a_lon, b_lat, b_lon) -> float:
    from math import cos, radians, hypot
    return hypot((a_lat - b_lat) * 111.2, (a_lon - b_lon) * 111.2 * cos(radians(a_lat)))


def _open_meteo(pontos: list[tuple[str, float, float]]) -> dict:
    chave = tuple(pontos)
    agora = regras.agora_local()
    if _modelo["chave"] == chave and _modelo["quando"] and agora - _modelo["quando"] < timedelta(minutes=20):
        return _modelo["dados"]
    url = ("https://api.open-meteo.com/v1/forecast?latitude=" + ",".join(f"{p[1]:.4f}" for p in pontos)
           + "&longitude=" + ",".join(f"{p[2]:.4f}" for p in pontos)
           + "&current=wind_speed_10m,wind_direction_10m,wind_gusts_10m&timezone=America%2FSao_Paulo")
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        resp = json.loads(r.read())
    resp = resp if isinstance(resp, list) else [resp]
    dados = {p[0]: r["current"] for p, r in zip(pontos, resp)}
    _modelo.update(quando=agora, chave=chave, dados=dados)
    return dados


def por_sensor(c) -> list[dict]:
    """Vento agora no ponto de cada sensor ativo (medido na estação próxima ou do modelo)."""
    estacoes = [e for e in ultimo(c) if e["dir_graus"] is not None and e["ts"]
                and regras.agora_local() - datetime.fromisoformat(e["ts"]) < timedelta(hours=3)]
    sensores = c.execute("SELECT id, lat, lon FROM sensores WHERE ativo=1 ORDER BY id").fetchall()
    try:
        modelo = _open_meteo([(s["id"], s["lat"], s["lon"]) for s in sensores]) if sensores else {}
    except Exception:  # noqa: BLE001 - sem internet, fica só o medido
        modelo = {}
    out = []
    for s in sensores:
        perto = min(estacoes, key=lambda e: _km(s["lat"], s["lon"], e["lat"], e["lon"]), default=None)
        if perto and _km(s["lat"], s["lon"], perto["lat"], perto["lon"]) <= RAIO_MEDIDO_KM:
            v = {"dir_graus": perto["dir_graus"], "vel_kmh": perto["vel_kmh"], "rajada_kmh": perto["rajada_kmh"],
                 "ts": perto["ts"], "fonte": "medido", "origem": perto["nome"]}
        elif s["id"] in modelo:
            m = modelo[s["id"]]
            v = {"dir_graus": m["wind_direction_10m"], "vel_kmh": m["wind_speed_10m"], "rajada_kmh": m["wind_gusts_10m"],
                 "ts": m["time"] + ":00", "fonte": "modelo", "origem": "Open-Meteo"}
        else:
            v = {"dir_graus": None, "vel_kmh": None, "rajada_kmh": None, "ts": None, "fonte": None, "origem": None}
        v["de_onde"] = v["dir_graus"] is not None and rumo(v["dir_graus"])
        out.append({"sensor_id": s["id"], "lat": s["lat"], "lon": s["lon"], **v})
    return out
