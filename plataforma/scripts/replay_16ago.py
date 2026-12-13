"""Reproduz o evento real de 16/08/2026 no Arroio Pelotas, hora a hora, pela API.

Usa as leituras da estação ANA 88851000 (a cada 5 min) guardadas em
dados_processados/eventos/ana_88851000_2026-08-15a17.csv. Manda tudo para um sensor
separado ("replay-16ago"), para não misturar com a coleta ao vivo da mesma estação.

Uso (com a API rodando):
    .venv/bin/python plataforma/scripts/replay_16ago.py --intervalo 1
"""
import argparse
import json
import time
import urllib.request
from pathlib import Path

import pandas as pd

CSV = Path(__file__).resolve().parents[2] / "dados_processados/eventos/ana_88851000_2026-08-15a17.csv"
SENSOR = {"id": "replay-16ago", "nome": "REPLAY 16/08/2026 — Arroio Pelotas (dados reais da ANA 88851000)",
          "tipo": "arroio", "lat": -31.5985, "lon": -52.4040, "provisorio": 0,
          "referencia": "Cota da estação DC-RS (m). Evento real reproduzido hora a hora"}


def chamar(base, metodo, rota, corpo=None, chave=None):
    req = urllib.request.Request(base + rota, method=metodo, data=None if corpo is None else json.dumps(corpo).encode(),
                                 headers={"Content-Type": "application/json", **({"X-Chave": chave} if chave else {})})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            t = r.read()
            return json.loads(t) if t else None
    except urllib.error.HTTPError as e:
        if e.code == 409:
            return None
        raise


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:8000")
    ap.add_argument("--intervalo", type=float, default=1.0, help="segundos entre uma hora e outra do evento")
    ap.add_argument("--chave", default=None)
    a = ap.parse_args()

    chamar(a.base, "POST", "/api/sensores", SENSOR, a.chave)
    chamar(a.base, "DELETE", f"/api/alertas?sensor_id={SENSOR['id']}", None, a.chave)
    d = pd.read_csv(CSV, parse_dates=["hora"])
    for hora, g in d.groupby(d.hora.dt.floor("1h")):
        leit = [{"ts": r.hora.isoformat(), "nivel_m": None if pd.isna(r.nivel_m) else r.nivel_m,
                 "chuva_mm": None if pd.isna(r.chuva_mm) else r.chuva_mm} for r in g.itertuples()]
        res = chamar(a.base, "POST", "/api/leituras", {"sensor_id": SENSOR["id"], "fonte": "ana", "leituras": leit}, a.chave)
        niv = g.nivel_m.dropna()
        linha = f"{hora:%d/%m %Hh}  chuva {g.chuva_mm.sum():5.1f} mm  nível {niv.iloc[-1] if len(niv) else float('nan'):6.2f} m  [{res['estado']}]"
        for ev in res["alertas"]:
            linha += f"\n      → {ev['evento'].upper()} {ev['nivel']}: {ev.get('mensagem', ev['regra'])}"
        print(linha, flush=True)
        time.sleep(a.intervalo)


if __name__ == "__main__":
    main()
