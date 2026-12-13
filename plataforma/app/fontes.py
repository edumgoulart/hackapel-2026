"""Coletores de dados públicos: estações da ANA e chuva do Open-Meteo no ponto de cada sensor."""
import json
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta

import pandas as pd

from . import analise, config, regras

UA = {"User-Agent": "plataforma-hackapel/0.1"}


def _get(url: str, timeout: int = 90) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def ana(codigo: str, inicio: datetime, fim: datetime) -> pd.DataFrame:
    """Telemetria da ANA (nível em cm, chuva em mm, hora local)."""
    url = ("https://telemetriaws1.ana.gov.br/ServiceANA.asmx/DadosHidrometeorologicos"
           f"?codEstacao={codigo}&dataInicio={inicio:%d/%m/%Y}&dataFim={fim:%d/%m/%Y}")
    raiz = ET.fromstring(_get(url))
    linhas = [{e.tag: (e.text or "").strip() for e in el} for el in raiz.iter("DadosHidrometereologicos")]
    d = pd.DataFrame(linhas)
    if d.empty:
        return pd.DataFrame(columns=["ts", "nivel_m", "chuva_mm"])
    return pd.DataFrame({
        "ts": pd.to_datetime(d.DataHora),
        "nivel_m": pd.to_numeric(d.get("Nivel"), errors="coerce") / 100,
        "chuva_mm": pd.to_numeric(d.get("Chuva"), errors="coerce"),
    }).sort_values("ts")


def gravar_leituras(c, sensor_id: str, d: pd.DataFrame, fonte: str) -> int:
    linhas = [(sensor_id, analise.ts(r.ts), None if pd.isna(r.nivel_m) else float(r.nivel_m),
               None if pd.isna(r.chuva_mm) else float(r.chuva_mm), fonte) for r in d.itertuples()
              if not (pd.isna(r.nivel_m) and pd.isna(r.chuva_mm))]
    c.executemany("INSERT OR REPLACE INTO leituras (sensor_id, ts, nivel_m, chuva_mm, fonte) VALUES (?,?,?,?,?)", linhas)
    return len(linhas)


def chuva_open_meteo(c, s, dias_passados: int = 7, dias_futuros: int = 3) -> int:
    """Chuva por hora do modelo no ponto do sensor: passado recente e previsão."""
    url = (f"https://api.open-meteo.com/v1/forecast?latitude={s['lat']}&longitude={s['lon']}"
           f"&hourly=precipitation&past_days={dias_passados}&forecast_days={dias_futuros}&timezone={config.FUSO}")
    h = json.loads(_get(url, 60))["hourly"]
    agora = analise.ts(regras.agora_local())
    linhas = [(s["id"], t + ":00", v, agora) for t, v in zip(h["time"], h["precipitation"]) if v is not None]
    c.executemany("INSERT OR REPLACE INTO chuva_modelo (sensor_id, ts, chuva_mm, coletado_em) VALUES (?,?,?,?)", linhas)
    return len(linhas)


def coletar_tudo(c, dias: int = 2) -> dict:
    """Puxa ANA para os sensores públicos e Open-Meteo para todos. Depois roda as regras."""
    rel = {"ana": {}, "open_meteo": {}, "erros": []}
    fim = regras.agora_local()
    for s in c.execute("SELECT * FROM sensores WHERE ativo=1").fetchall():
        if s["origem"] == "ana" and s["codigo_externo"]:
            try:
                rel["ana"][s["id"]] = gravar_leituras(c, s["id"], ana(s["codigo_externo"], fim - timedelta(days=dias), fim), "ana")
            except Exception as e:  # noqa: BLE001 - coletor não pode derrubar os outros
                rel["erros"].append(f"ANA {s['codigo_externo']}: {e}")
        try:
            rel["open_meteo"][s["id"]] = chuva_open_meteo(c, s)
        except Exception as e:  # noqa: BLE001
            rel["erros"].append(f"Open-Meteo {s['id']}: {e}")
    c.commit()
    rel["alertas"] = regras.avaliar_todos(c)
    return rel
