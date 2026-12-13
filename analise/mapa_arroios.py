"""Mapa: domicílios até 1 m acima do canal ou arroio mais próximo, e os sensores que já existem.

Lê as saídas de exposicao_arroios.py. Uso: .venv/bin/python analise/mapa_arroios.py
"""
from pathlib import Path

import geopandas as gpd
import matplotlib
import pandas as pd
from shapely.geometry import box

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
D = RAIZ / "dados_processados"
LIMITE_M = 1
LAGOA_CANAL = {"São Gonçalo", "Canal São Gonçalo"}

# Sensores conferidos em 12/12/2026 (ver PESQUISA_RIOS_SENSORES.md, seção 2)
NIVEL = [  # nome, lat, lon, transmite hoje
    ("Eclusa (Defesa Civil RS e SEMA)", -31.8109, -52.3890, True),
    ("Laranjal (FURG)", -31.7719, -52.2232, True),
    ("Colônia Z3 (Defesa Civil RS)", -31.7023, -52.1566, True),
    ("Porto (Prefeitura): parado desde out/2024", -31.7822, -52.3333, False),
    ("Arroio Pelotas (CEMADEN e UFPel): sem dado público", -31.7534, -52.2869, False),
]
CHUVA = [  # pluviômetros do CEMADEN
    (-31.7522, -52.3779), (-31.7700, -52.3425), (-31.7468, -52.3175), (-31.6513, -52.3598), (-31.6932, -52.1605),
]
ROTULOS = {  # nome na camada -> rótulo, microrregião usada como âncora (ou None), deslocamento do texto
    "Santa Bárbara": ("Canal Santa Bárbara", None, (8, 0)),
    "Pepino": ("Canal do Pepino", None, (6, -12)),
    "Dunas - Arroio Pelotas": ("Canal Dunas", None, (6, 4)),
    "Arroio Pelotas": ("Arroio Pelotas", None, (8, 0)),
    "Arroio Fragata": ("Arroio Fragata", "FRAGATA SUL", (-20, 10)),
    "Canal São Gonçalo": ("Canal São Gonçalo", None, (0, -14)),
}


def main():
    e = pd.read_parquet(D / "enderecos.parquet")
    x = pd.read_parquet(D / "exposicao_arroios.parquet")
    d = e[e.COD_ESPECI == "Domicílio particular"].drop_duplicates("COD_UNICO_").merge(x, on="COD_UNICO_")
    d = d[(d.altura_sobre_leito_m <= LIMITE_M) & d.curso_dagua_proximo.notna() & ~d.curso_dagua_proximo.isin(LAGOA_CANAL)]
    pts = gpd.GeoDataFrame(d, geometry=gpd.points_from_xy(d.LONGITUDE, d.LATITUDE), crs=4326).to_crs(31982)
    micro = gpd.read_file(D / "pelotas.gpkg", layer="microrregioes").to_crs(31982)
    ww = gpd.read_file(D / "arroios.gpkg", layer="cursos_dagua").to_crs(31982)
    niv = gpd.GeoDataFrame(pd.DataFrame(NIVEL, columns=["nome", "lat", "lon", "ativo"]),
                           geometry=gpd.points_from_xy([s[2] for s in NIVEL], [s[1] for s in NIVEL]), crs=4326).to_crs(31982)
    chu = gpd.GeoSeries(gpd.points_from_xy([c[1] for c in CHUVA], [c[0] for c in CHUVA]), crs=4326).to_crs(31982)

    fig, ax = plt.subplots(figsize=(12, 8.2), dpi=150)
    micro.boundary.plot(ax=ax, color="#d9d9d9", lw=0.5)
    ww.plot(ax=ax, color="#257de0", lw=0.8)
    ww[ww.nome.isin(["Canal São Gonçalo", "Arroio Pelotas", "Santa Bárbara"])].plot(ax=ax, color="#257de0", lw=2.2)
    dentro, fora = pts[pts.risco_2024 | pts.alagado_2024], pts[~pts.risco_2024 & ~pts.alagado_2024]
    dentro.plot(ax=ax, color="#9c9c9c", markersize=0.7, alpha=0.6)
    fora.plot(ax=ax, color="#f47230", markersize=1.0, alpha=0.85)
    chu.plot(ax=ax, marker="D", color="#191919", markersize=22, edgecolor="white", linewidth=0.8, zorder=5)
    niv[niv.ativo].plot(ax=ax, marker="^", color="#191919", markersize=80, edgecolor="white", linewidth=1.2, zorder=6)
    niv[~niv.ativo].plot(ax=ax, marker="^", color="white", markersize=80, edgecolor="#191919", linewidth=1.4, zorder=6)
    for _, r in niv.iterrows():
        ax.annotate(r.nome, (r.geometry.x, r.geometry.y), xytext=(7, -10 if "Porto" in r.nome else 5), textcoords="offset points",
                    fontsize=7.5, color="#191919", bbox=dict(boxstyle="round,pad=0.1", fc="white", ec="none", alpha=0.75), zorder=7)

    xmin, ymin, xmax, ymax = pts.total_bounds
    xmin, ymin = min(xmin, niv.total_bounds[0]) - 1500, min(ymin, niv.total_bounds[1]) - 1200
    xmax, ymax = max(xmax, niv.total_bounds[2]) + 2500, ymax + 1200
    ax.set_xlim(xmin, xmax)
    ax.set_ylim(ymin, ymax)
    vista = box(xmin, ymin, xmax, ymax)
    for nome, (rot, ancora, (dx, dy)) in ROTULOS.items():
        g = ww[ww.nome == nome]
        if not len(g):
            continue
        geom = g.union_all().intersection(vista)
        if geom.is_empty:
            continue
        if ancora:
            c = geom.interpolate(geom.project(micro[micro.nomemicro == ancora].union_all().centroid))
        else:
            c = max(getattr(geom, "geoms", [geom]), key=lambda q: q.length).interpolate(0.5, normalized=True)
        ax.annotate(rot, (c.x, c.y), fontsize=9, color="#0e3d7e", fontstyle="italic", xytext=(dx, dy), textcoords="offset points",
                    bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.8))
    ax.set_axis_off()

    br = lambda n: f"{n:,}".replace(",", ".")  # noqa: E731
    h = [Line2D([], [], color="#257de0", lw=2, label="Canais de macrodrenagem (Prefeitura) e arroios (OpenStreetMap)"),
         Line2D([], [], marker="o", ls="", color="#f47230", markersize=6, label=f"Fora do mapa de risco de 2024 e não alagados ({br(len(fora))})"),
         Line2D([], [], marker="o", ls="", color="#9c9c9c", markersize=6, label=f"No mapa de risco ou alagados em 2024 ({br(len(dentro))})"),
         Line2D([], [], marker="^", ls="", color="#191919", markersize=8, label="Sensor de nível transmitindo"),
         Line2D([], [], marker="^", ls="", markerfacecolor="white", markeredgecolor="#191919", markersize=8, label="Sensor de nível parado ou sem dado público"),
         Line2D([], [], marker="D", ls="", color="#191919", markersize=5, label="Pluviômetro (CEMADEN)")]
    ax.legend(handles=h, loc="upper left", bbox_to_anchor=(0, -0.01), frameon=False, fontsize=9, ncols=2,
              title=f"Domicílios até {LIMITE_M} m acima do canal ou arroio mais próximo (≤ 500 m)", title_fontsize=9.5, alignment="left")
    ax.set_title("Nenhum sensor nos canais onde moram as casas mais baixas", loc="left", fontsize=14, color="#191919", pad=12)
    fig.text(0.125, -0.06, "Fonte: MDT LIDAR 50 cm (2015) e CNEFE 2022 do kit HackaPel; canais e sub-bacias: GeoPelotas; arroios © colaboradores do "
             "OpenStreetMap; sensores conferidos em 12/12/2026.\nAltura = terreno da casa − fundo do curso d'água mais próximo (aproximação do HAND). "
             "A estação da Defesa Civil no Arroio Pelotas fica 20 km ao norte, fora do mapa.", fontsize=7, color="#666666")
    fig.savefig(RAIZ / "analise/mapa_arroios.png", bbox_inches="tight", facecolor="white")
    print("ok", len(fora), len(dentro))


if __name__ == "__main__":
    main()
