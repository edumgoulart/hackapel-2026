"""Caso 16/08/2026: chuva forte no alto Arroio Pelotas. Quanto antes dava para avisar?

Junta:
- o que a previsão do ECMWF dizia para o dia 16/08, de 5 dias a 1 dia antes (Open-Meteo Previous Runs);
- chuva e nível observados a cada 5 min na estação da Defesa Civil RS / ANA 88851000 (Arroio Pelotas, zona rural).

Saídas: dados_processados/eventos/ (cache) e analise/caso_16ago2026.png.
Uso: .venv/bin/python analise/caso_16ago2026.py
"""
import json
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
EV = RAIZ / "dados_processados/eventos"
ANA = EV / "ana_88851000_2026-08-15a17.csv"
PREV = EV / "previsao_ecmwf_2026-08-16.json"
LAT, LON = -31.5928, -52.4115  # estação DCRS-00062 / ANA 88851000
AZUL, TINTA, CINZA = "#257de0", "#191919", "#666666"


def baixa_ana():
    if not ANA.exists():
        url = ("https://telemetriaws1.ana.gov.br/ServiceANA.asmx/DadosHidrometeorologicos"
               "?codEstacao=88851000&dataInicio=15/08/2026&dataFim=17/08/2026")
        with urllib.request.urlopen(url, timeout=120) as r:
            raiz = ET.fromstring(r.read())
        linhas = [{c.tag: (c.text or "").strip() for c in el} for el in raiz.iter("DadosHidrometereologicos")]
        d = pd.DataFrame(linhas)
        d["hora"] = pd.to_datetime(d.DataHora)  # hora local
        d["chuva_mm"] = pd.to_numeric(d.Chuva, errors="coerce")
        d["nivel_m"] = pd.to_numeric(d.Nivel, errors="coerce") / 100
        d.sort_values("hora")[["hora", "chuva_mm", "nivel_m"]].to_csv(ANA, index=False)
    return pd.read_csv(ANA, parse_dates=["hora"])


def baixa_previsao():
    if not PREV.exists():
        v = ",".join(["precipitation"] + [f"precipitation_previous_day{i}" for i in range(1, 6)])
        url = (f"https://previous-runs-api.open-meteo.com/v1/forecast?latitude={LAT}&longitude={LON}"
               f"&start_date=2026-08-16&end_date=2026-08-16&hourly={v}&timezone=America/Sao_Paulo&models=ecmwf_ifs025")
        with urllib.request.urlopen(url, timeout=60) as r:
            PREV.write_bytes(r.read())
    h = json.loads(PREV.read_text())["hourly"]
    return {n: sum(x for x in h[f"precipitation_previous_day{n}"] if x is not None) for n in range(5, 0, -1)}


def main():
    EV.mkdir(exist_ok=True)
    d = baixa_ana()
    prev = baixa_previsao()
    obs = d[d.hora.dt.date == pd.Timestamp("2026-08-16").date()].chuva_mm.sum()
    janela = d[(d.hora >= "2026-08-16 00:00") & (d.hora < "2026-08-16 18:00")]
    chuva_h = janela.set_index("hora").chuva_mm.resample("1h").sum()
    nivel = janela.dropna(subset=["nivel_m"])
    ult = nivel.iloc[-1]
    base = nivel[nivel.hora <= "2026-08-16 07:00"].nivel_m.iloc[-1]

    fig = plt.figure(figsize=(12, 6.4), dpi=150)
    gs = fig.add_gridspec(2, 2, width_ratios=[1, 2.3], height_ratios=[1, 1.4], wspace=0.28, hspace=0.35)
    ax0, ax1, ax2 = fig.add_subplot(gs[:, 0]), fig.add_subplot(gs[0, 1]), fig.add_subplot(gs[1, 1], sharex=None)

    # 1. o que a previsão dizia
    rot = [f"{n} dia{'s' if n > 1 else ''}\nantes" for n in prev]
    ax0.bar(rot, list(prev.values()), color=AZUL, width=0.62)
    for i, v in enumerate(prev.values()):
        ax0.text(i, v + 1.5, f"{v:.0f}", ha="center", fontsize=9, color=TINTA)
    ax0.axhline(obs, color=TINTA, lw=1, ls="--")
    ax0.text(4.4, obs + 1.5, f"choveu {obs:.0f} mm", ha="right", fontsize=9, color=TINTA)
    ax0.set_ylim(0, max(obs, max(prev.values())) * 1.18)
    ax0.set_title("O que a previsão (ECMWF) dizia\npara o dia 16/08, em mm", loc="left", fontsize=10.5, color=TINTA)

    # 2. chuva hora a hora
    ax1.bar(chuva_h.index + pd.Timedelta(minutes=30), chuva_h.values, width=0.035, color=AZUL)
    ax1.set_title("Chuva na estação, mm por hora", loc="left", fontsize=10.5, color=TINTA)

    # 3. nível
    ax2.plot(nivel.hora, nivel.nivel_m, color=AZUL, lw=2)
    ax2.annotate(f"+{ult.nivel_m - base:.1f}".replace(".", ",") + f" m em {(ult.hora - pd.Timestamp('2026-08-16 07:20')).seconds / 3600:.0f} h\n"
                 f"às {ult.hora:%Hh%M} a estação parou\nde mandar o nível", (ult.hora, ult.nivel_m),
                 xytext=(14, -40), textcoords="offset points", fontsize=9, color=TINTA,
                 arrowprops=dict(arrowstyle="-", color=CINZA, lw=0.8))
    ax2.set_title("Nível do Arroio Pelotas na estação, m", loc="left", fontsize=10.5, color=TINTA)
    ax2.set_ylim(base - 0.5, ult.nivel_m + 0.6)

    for ax in (ax1, ax2):
        ax.set_xlim(pd.Timestamp("2026-08-16 00:00"), pd.Timestamp("2026-08-16 18:00"))
        ax.xaxis.set_major_locator(mdates.HourLocator(byhour=range(0, 19, 3)))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Hh"))
    for ax in (ax0, ax1, ax2):
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.spines["left"].set_color("#d9d9d9")
        ax.spines["bottom"].set_color("#d9d9d9")
        ax.tick_params(colors=CINZA, labelsize=8.5)
        ax.grid(axis="y", color="#eeeeee", lw=0.8)
        ax.set_axisbelow(True)

    fig.suptitle("16/08/2026: a previsão viu a chuva 5 dias antes; o arroio subiu 3 m em 4 horas",
                 x=0.125, ha="left", fontsize=13.5, color=TINTA, y=1.0)
    fig.text(0.125, -0.03, "Fontes: Open-Meteo Previous Runs (ECMWF IFS 0,25°, ponto da estação); "
             "ANA / Defesa Civil RS, estação 88851000 (DCRS-00062), Arroio Pelotas, zona rural de Pelotas, ~20 km ao norte do centro. "
             "Hora local.", fontsize=7, color=CINZA)
    fig.savefig(RAIZ / "analise/caso_16ago2026.png", bbox_inches="tight", facecolor="white")
    print("previsão por antecedência:", {k: round(v, 1) for k, v in prev.items()}, "| observado", round(obs, 1),
          "| nível", base, "->", ult.nivel_m, "às", ult.hora)


if __name__ == "__main__":
    main()
