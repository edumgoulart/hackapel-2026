"""Séries por hora, resumo do sensor e correlação chuva → nível."""
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

FMT = "%Y-%m-%dT%H:%M:%S"


def ts(d: datetime) -> str:
    return d.strftime(FMT)


def leituras(c, sensor_id: str, de: str | None = None, ate: str | None = None) -> pd.DataFrame:
    q, a = "SELECT ts, nivel_m, chuva_mm, fonte, confianca FROM leituras WHERE sensor_id=?", [sensor_id]
    if de:
        q, a = q + " AND ts>=?", a + [de]
    if ate:
        q, a = q + " AND ts<=?", a + [ate]
    d = pd.read_sql_query(q + " ORDER BY ts", c, params=a)
    d["ts"] = pd.to_datetime(d.ts)
    return d


def por_hora(d: pd.DataFrame) -> pd.DataFrame:
    """Nível médio, mínimo e máximo e chuva somada em cada hora."""
    if d.empty:
        return pd.DataFrame(columns=["ts", "nivel_medio", "nivel_min", "nivel_max", "chuva_mm", "n"])
    g = d.set_index("ts").resample("1h")
    h = pd.DataFrame({
        "nivel_medio": g.nivel_m.mean(), "nivel_min": g.nivel_m.min(), "nivel_max": g.nivel_m.max(),
        "chuva_mm": g.chuva_mm.sum(min_count=1), "n": g.nivel_m.count(),
    }).reset_index()
    return h


def nivel_em(d: pd.DataFrame, quando: pd.Timestamp):
    """Último nível medido até 'quando' (ou None)."""
    n = d[(d.ts <= quando) & d.nivel_m.notna()]
    return None if n.empty else (n.ts.iloc[-1], float(n.nivel_m.iloc[-1]))


def resumo(c, sensor_id: str, agora: datetime | None = None) -> dict:
    """Estado do sensor: último nível, médias e velocidade de subida."""
    if agora is None:
        r = c.execute("SELECT max(ts) FROM leituras WHERE sensor_id=?", (sensor_id,)).fetchone()[0]
        if r is None:
            return {"ultima_leitura": None}
        agora = datetime.fromisoformat(r)
    d = leituras(c, sensor_id, ts(agora - timedelta(days=30)), ts(agora))
    if d.empty:
        return {"ultima_leitura": None}
    t = pd.Timestamp(agora)
    out = {"ultima_leitura": ts(d.ts.iloc[-1]), "ultimo_nivel_m": None, "ultimo_nivel_em": None}
    ult = nivel_em(d, t)
    if ult:
        out["ultimo_nivel_em"], out["ultimo_nivel_m"] = ts(ult[0]), round(ult[1], 3)
        for h in (1, 3):
            antes = nivel_em(d, ult[0] - pd.Timedelta(hours=h))
            if antes and (ult[0] - antes[0]) >= pd.Timedelta(minutes=30 * h):
                horas = (ult[0] - antes[0]).total_seconds() / 3600
                out[f"subida_{h}h_m_h"] = round((ult[1] - antes[1]) / horas, 3)
    for nome, dias in (("24h", 1), ("7d", 7), ("30d", 30)):
        s = d[d.ts >= t - pd.Timedelta(days=dias)].nivel_m.dropna()
        out[f"media_{nome}_m"] = None if s.empty else round(float(s.mean()), 3)
    s30 = d.nivel_m.dropna()
    out["max_30d_m"] = None if s30.empty else round(float(s30.max()), 3)
    out["chuva_24h_mm"] = round(float(d[d.ts > t - pd.Timedelta(days=1)].chuva_mm.sum()), 1)
    base = normal(d, t)
    out["normal_m"] = None if base is None else round(base, 3)
    if base is not None and ult:
        out["acima_do_normal_m"] = round(ult[1] - base, 3)
    return out


def normal(d: pd.DataFrame, agora: pd.Timestamp):
    """Nível 'normal': mediana dos últimos 7 dias, sem as últimas 6 h. Precisa de 12 h de dado."""
    s = d[(d.ts >= agora - pd.Timedelta(days=7)) & (d.ts <= agora - pd.Timedelta(hours=6))].dropna(subset=["nivel_m"])
    if s.empty or (s.ts.iloc[-1] - s.ts.iloc[0]) < pd.Timedelta(hours=12):
        return None
    return float(s.nivel_m.median())


def correlacao(c, sensor_id: str, dias: int = 30, max_lag_h: int = 24) -> dict:
    """Correlação entre a chuva de cada hora e a variação do nível X horas depois.

    O atraso com a maior correlação é uma estimativa do tempo de resposta da bacia até o sensor.
    Usa a chuva medida no próprio sensor; se não houver, a chuva do modelo (Open-Meteo) no ponto.
    """
    fim = c.execute("SELECT max(ts) FROM leituras WHERE sensor_id=?", (sensor_id,)).fetchone()[0]
    if fim is None:
        return {"erro": "sensor sem leituras"}
    fim = datetime.fromisoformat(fim)
    h = por_hora(leituras(c, sensor_id, ts(fim - timedelta(days=dias)), ts(fim))).set_index("ts")
    fonte = "sensor"
    if h.chuva_mm.fillna(0).sum() == 0:
        m = pd.read_sql_query("SELECT ts, chuva_mm FROM chuva_modelo WHERE sensor_id=? AND ts>=? AND ts<=?", c,
                              params=[sensor_id, ts(fim - timedelta(days=dias)), ts(fim)])
        m["ts"] = pd.to_datetime(m.ts)
        h["chuva_mm"] = m.set_index("ts").chuva_mm.reindex(h.index)
        fonte = "open-meteo"
    chuva = h.chuva_mm.fillna(0)
    dnivel = h.nivel_medio.diff()
    if chuva.sum() == 0 or dnivel.notna().sum() < 12:
        return {"erro": "pouca chuva ou pouco nível no período", "fonte_chuva": fonte}
    lags = []
    for lag in range(0, max_lag_h + 1):
        x, y = chuva, dnivel.shift(-lag)
        ok = x.notna() & y.notna()
        r = float(np.corrcoef(x[ok], y[ok])[0, 1]) if ok.sum() > 3 and x[ok].std() > 0 and y[ok].std() > 0 else None
        lags.append({"atraso_h": lag, "r": None if r is None else round(r, 3)})
    validos = [l for l in lags if l["r"] is not None]
    melhor = max(validos, key=lambda l: l["r"]) if validos else None
    return {"fonte_chuva": fonte, "horas_usadas": int(len(h)), "melhor_atraso_h": melhor and melhor["atraso_h"],
            "melhor_r": melhor and melhor["r"], "atrasos": lags,
            "aviso": "Correlação simples, só para orientar. Com poucos eventos de chuva o número é instável."}
