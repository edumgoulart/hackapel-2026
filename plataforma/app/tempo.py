"""Tempo no ponto do sensor (Open-Meteo): umidade, temperatura, pressão, chance de chuva e vento previstos.

É modelo, não medição: serve para o painel da estação mostrar o contexto e avisar rajada forte chegando.
Os sensores ficam todos perto uns dos outros, então a resposta é guardada por ponto arredondado (~1 km)
durante GUARDA_MIN minutos: abrir vários sensores não vira várias chamadas.
"""
import json
import threading
import urllib.request
from datetime import datetime, timedelta

from . import config, regras

GUARDA_MIN = 20
RAJADA_FORTE_KMH = 50  # o mesmo limiar do aviso de vento (risco.RAJADA_ATENCAO_KMH)
HORARIAS = ("temperature_2m", "relative_humidity_2m", "dew_point_2m", "pressure_msl", "precipitation_probability",
            "precipitation", "wind_speed_10m", "wind_direction_10m", "wind_gusts_10m")
NOMES = {"temperature_2m": "temp", "relative_humidity_2m": "umid", "dew_point_2m": "orvalho", "pressure_msl": "pressao",
         "precipitation_probability": "prob", "precipitation": "chuva", "wind_speed_10m": "vel",
         "wind_direction_10m": "dir", "wind_gusts_10m": "rajada"}
UA = {"User-Agent": "plataforma-hackapel/0.1"}
_guardado: dict[tuple, tuple[datetime, dict]] = {}
_trava = threading.Lock()


def _buscar(lat: float, lon: float) -> dict:
    url = (f"https://api.open-meteo.com/v1/forecast?latitude={lat:.2f}&longitude={lon:.2f}"
           f"&hourly={','.join(HORARIAS)}&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max,"
           f"precipitation_sum&past_days=1&forecast_days=2&timezone={config.FUSO.replace('/', '%2F')}")
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return json.loads(r.read())


def _bruto(lat: float, lon: float) -> tuple[datetime, dict]:
    chave = (round(lat, 2), round(lon, 2))
    agora = regras.agora_local()
    with _trava:
        g = _guardado.get(chave)
        if g and agora - g[0] < timedelta(minutes=GUARDA_MIN):
            return g
        g = (agora, _buscar(*chave))
        _guardado[chave] = g
        return g


def no_ponto(lat: float, lon: float) -> dict:
    coletado, d = _bruto(lat, lon)
    agora = regras.agora_local()
    h = d["hourly"]
    horas = [{"ts": t + ":00", **{NOMES[k]: h[k][i] for k in HORARIAS}} for i, t in enumerate(h["time"])]
    hora_atual = agora.replace(minute=0, second=0, microsecond=0)
    i0 = next((i for i, x in enumerate(horas) if datetime.fromisoformat(x["ts"]) >= hora_atual), len(horas) - 1)
    atual = horas[i0]
    hoje = agora.date().isoformat()
    dia = d["daily"]
    j = dia["time"].index(hoje) if hoje in dia["time"] else 0
    # pressão de 3 h atrás: queda rápida costuma vir antes de temporal
    antes = horas[i0 - 3]["pressao"] if i0 >= 3 and horas[i0 - 3]["pressao"] is not None else None
    futuro = horas[i0:i0 + 25]
    forte = next((x for x in futuro if (x["rajada"] or 0) >= RAJADA_FORTE_KMH), None)
    pico = max(futuro, key=lambda x: x["rajada"] or 0) if futuro else None
    em_h = lambda x: round((datetime.fromisoformat(x["ts"]) - agora).total_seconds() / 3600, 1)
    return {
        "coletado_em": coletado.strftime("%Y-%m-%dT%H:%M:%S"), "fonte": "Open-Meteo (modelo) no ponto do sensor",
        "agora": atual,
        "pressao_3h_antes": antes,
        "hoje": {"max": dia["temperature_2m_max"][j], "min": dia["temperature_2m_min"][j],
                 "prob_max": dia["precipitation_probability_max"][j], "chuva_mm": dia["precipitation_sum"][j]},
        # o dia de hoje inteiro (para as curvinhas) e as próximas 24 h (para o vento)
        "dia": [x for x in horas if x["ts"].startswith(hoje)],
        "proximas": futuro,
        "rajada_forte": forte and {"em_h": max(em_h(forte), 0), "kmh": forte["rajada"], "hora": forte["ts"][11:16]},
        "rajada_max_24h": pico and {"kmh": pico["rajada"], "hora": pico["ts"][11:16], "em_h": max(em_h(pico), 0)},
    }


def aparelho(c, s) -> dict:
    """Saúde do aparelho: se está mandando dado, sinal, bateria e quantas leituras chegaram em 24 h."""
    agora = regras.agora_local()
    ult = c.execute("SELECT ts, fonte FROM leituras WHERE sensor_id=? ORDER BY ts DESC LIMIT 1", (s["id"],)).fetchone()
    radio = c.execute("SELECT ts, sinal_dbm, bateria_pct FROM leituras WHERE sensor_id=? AND "
                      "(sinal_dbm IS NOT NULL OR bateria_pct IS NOT NULL) ORDER BY ts DESC LIMIT 1", (s["id"],)).fetchone()
    n24 = c.execute("SELECT count(DISTINCT ts) FROM leituras WHERE sensor_id=? AND ts>?",
                    (s["id"], (agora - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%S"))).fetchone()[0]
    limite = s["max_sem_nivel_min"] if s["max_sem_nivel_min"] is not None else config.PADRAO["max_sem_nivel_min"]
    minutos = None if not ult else round((agora - datetime.fromisoformat(ult["ts"])).total_seconds() / 60)
    return {
        "online": minutos is not None and minutos <= limite, "ultima_leitura": ult and ult["ts"],
        "minutos_sem_dado": minutos, "limite_min": limite, "fonte": ult and ult["fonte"], "leituras_24h": n24,
        "sinal_dbm": radio and radio["sinal_dbm"], "bateria_pct": radio and radio["bateria_pct"],
        "rede": "Telemetria da ANA" if s["origem"] == "ana" else "NB-IoT",
        "codigo_externo": s["codigo_externo"], "origem": s["origem"],
    }
