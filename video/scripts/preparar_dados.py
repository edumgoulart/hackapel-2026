"""Prepara os dados do mapa do vídeo (Arroio Pelotas: chuva no alto, alerta antes da água chegar na cidade).

Tudo vira caminho SVG em metros (UTM 22S), com origem no canto de cima à esquerda do "mundo" do vídeo.
O vídeo só desenha; nada é calculado na hora do render além da animação.

- base: água, cidade (bairros), contorno do município, BRs, ruas, rios da região, nomes de lugares (mesmas
  camadas da plataforma).
- arroio: o Arroio Pelotas inteiro, da nascente à foz no São Gonçalo, reamostrado a cada 50 m, com a altitude
  do leito (Open-Meteo / Copernicus DEM 90 m, só as coordenadas do rio vão para a API) para o perfil.
- sensores: estação da DC-RS na zona rural (ANA 88851000) e a ponte da Av. Adolfo Fetter (CEMADEN 431440709H).
- mancha: o mesmo modelo de canal da plataforma (scripts/gerar_manchas.py: altura acima do fundo do canal mais
  próximo, LIDAR 2015 a 5 m, ligada ao canal), mas no curso baixo inteiro do arroio (da Adolfo Fetter para cima
  alguns km e até a foz), em vários níveis de subida.

Uso: .venv/bin/python video/scripts/preparar_dados.py
"""
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
import shapely
from rasterio import features
from rasterio.enums import Resampling
from rasterio.windows import from_bounds
from scipy import ndimage
from shapely.geometry import LineString, Point, box, shape
from shapely.ops import linemerge, unary_union

RAIZ = Path(__file__).resolve().parents[2]
DADOS = RAIZ / "dados_processados"
MDT = RAIZ / "HackaPel 2026 - Material de Apoio" / "MDT - Modelo Digital de Terreno" / "mdt_50cm_2015_mosaico32bts.tif"
SAIDA = RAIZ / "video" / "src" / "dados" / "mapa.json"
UTM = 32722

# "mundo" do vídeo: da nascente do arroio até a Lagoa dos Patos
MUNDO_LONLAT = (-53.00, -31.90, -51.80, -31.26)
PASSO_RIO = 50  # m
SENSORES = {
    "montante": {"lon": -52.4115, "lat": -31.5928, "nome": "Arroio Pelotas · zona rural", "fonte": "estação DC-RS / ANA 88851000"},
    "jusante": {"lon": -52.287, "lat": -31.753, "nome": "Ponte da Av. Adolfo Fetter", "fonte": "na cidade"},
}
NIVEIS_MANCHA = [0.5, 1.0, 1.5, 2.0, 2.5, 3.0]
RES = 5.0
MAX_DIST = 600  # m do canal


def log(*a):
    print(*a, file=sys.stderr, flush=True)


g_mundo = gpd.GeoSeries([box(*MUNDO_LONLAT)], crs=4326).to_crs(UTM)
X0, Y0, X1, Y1 = g_mundo.total_bounds
MUNDO = box(X0, Y0, X1, Y1)


def xy(x, y):
    return round(x - X0), round(Y1 - y)


def d_linha(coords, fechar=False):
    pts = [xy(x, y) for x, y, *_ in coords]
    out, ultimo = [], None
    for p in pts:
        if p != ultimo:
            out.append(p)
            ultimo = p
    if len(out) < 2:
        return ""
    s = "M" + " L".join(f"{a} {b}" for a, b in out)
    return s + ("Z" if fechar else "")


def d_geom(g):
    if g is None or g.is_empty:
        return ""
    t = g.geom_type
    if t == "Polygon":
        return "".join(d_linha(r.coords, True) for r in [g.exterior, *g.interiors])
    if t == "LineString":
        return d_linha(g.coords)
    if t in ("MultiPolygon", "MultiLineString", "GeometryCollection"):
        return "".join(d_geom(p) for p in g.geoms)
    return ""


def ler(nome, **kw):
    return gpd.read_file(DADOS / nome, **kw).to_crs(UTM)


def recortar(gdf, tol):
    gdf = gdf[gdf.intersects(MUNDO)].copy()
    gdf["geometry"] = gdf.geometry.intersection(MUNDO).simplify(tol)
    return gdf[~gdf.is_empty]


saida = {"mundo": {"w": round(X1 - X0), "h": round(Y1 - Y0)}, "unidade": "m"}

# ---------- base ----------
agua = recortar(ler("osm_agua.geojson"), 6)
agua = agua[agua.area > 2000]
saida["agua"] = d_geom(unary_union(agua.geometry.values))

cidade = ler("pelotas.gpkg", layer="microrregioes")
cidade_u = unary_union(cidade.geometry.buffer(1).values).buffer(-1).simplify(4)
saida["cidade"] = d_geom(cidade_u)
saida["bairros"] = d_geom(unary_union([g.boundary for g in cidade.geometry.simplify(4)]))

mun = ler("ibge_pelotas.geojson")
saida["municipio"] = d_geom(unary_union(mun.geometry.values).boundary.simplify(20))

vias = recortar(ler("osm_vias.geojson"), 8)
saida["brs"] = [d_geom(g) for g in vias[vias.classe == "br"].geometry]
saida["avenidas"] = [d_geom(g) for g in vias[vias.classe != "br"].geometry]

ruas = ler("osm_ruas_cidade.geojson")
ruas["geometry"] = ruas.geometry.simplify(2.5)
saida["ruas"] = d_geom(unary_union(ruas.geometry.values))

rios = recortar(ler("osm_rios_regiao.geojson"), 10)
rios = rios[rios.nome.fillna("") != "Arroio Pelotas"]
saida["rios"] = [{"d": d_geom(g), "grosso": t == "river"} for g, t in zip(rios.geometry, rios.tipo)]
cursos = ler("arroios.gpkg", layer="cursos_dagua")
cursos = cursos[~cursos.nome.fillna("").str.contains("Arroio Pelotas$")]
cursos["geometry"] = cursos.geometry.simplify(4)
saida["canais"] = d_geom(unary_union(cursos.geometry.values))

# ---------- Arroio Pelotas: uma linha só, da nascente à foz ----------
r = ler("osm_rios_regiao.geojson")
linha = linemerge(unary_union(r[r.nome == "Arroio Pelotas"].geometry.values))
assert linha.geom_type == "LineString", linha.geom_type
if Point(linha.coords[0]).y < Point(linha.coords[-1]).y:  # a nascente fica ao norte
    linha = LineString(linha.coords[::-1])
L = linha.length
ss = np.arange(0, L, PASSO_RIO).tolist() + [L]
pts = [linha.interpolate(s) for s in ss]
log(f"arroio: {L / 1000:.1f} km, {len(pts)} pontos")

# altitude do leito: uma amostra por km (Open-Meteo, Copernicus DEM 90 m)
s_km = np.arange(0, L, 1000).tolist() + [L]
pk = gpd.GeoSeries([linha.interpolate(s) for s in s_km], crs=UTM).to_crs(4326)
alt = []
for i in range(0, len(pk), 90):
    lote = pk.iloc[i:i + 90]
    q = urllib.parse.urlencode({"latitude": ",".join(f"{p.y:.5f}" for p in lote),
                                "longitude": ",".join(f"{p.x:.5f}" for p in lote)})
    with urllib.request.urlopen(f"https://api.open-meteo.com/v1/elevation?{q}", timeout=30) as resp:
        alt += json.load(resp)["elevation"]
alt = np.minimum.accumulate(np.array(alt, float))  # o leito só desce
alt = np.maximum(alt, 0)
z = np.interp(ss, s_km, alt)
z = np.convolve(np.pad(z, 20, mode="edge"), np.ones(41) / 41, mode="valid")  # suaviza (~2 km)
saida["arroio"] = {
    "x": [xy(p.x, p.y)[0] for p in pts], "y": [xy(p.x, p.y)[1] for p in pts],
    "s": [round(s) for s in ss], "z": [round(float(v), 1) for v in z],
}

sens = {}
for k, v in SENSORES.items():
    p = gpd.GeoSeries([Point(v["lon"], v["lat"])], crs=4326).to_crs(UTM).iloc[0]
    s = linha.project(p)
    q = linha.interpolate(s)
    sens[k] = {**v, "x": xy(q.x, q.y)[0], "y": xy(q.x, q.y)[1], "s": round(s), "z": round(float(np.interp(s, ss, z)), 1)}
    log(k, sens[k])
saida["sensores"] = sens

# ---------- mancha no curso baixo (modelo de canal da plataforma) ----------
s_j = sens["jusante"]["s"]
trecho = LineString([linha.interpolate(s).coords[0] for s in np.arange(s_j - 7000, L, 20)])
jan = trecho.buffer(MAX_DIST + 300).bounds
with rasterio.open(MDT) as rr:
    w = from_bounds(*jan, transform=rr.transform)
    h_, w_ = int(w.height * rr.res[0] / RES), int(w.width * rr.res[0] / RES)
    zz = rr.read(1, window=w, out_shape=(h_, w_), resampling=Resampling.average).astype("float32")
    t = rasterio.windows.transform(w, rr.transform) * rasterio.Affine.scale(w.width / w_, w.height / h_)
zz[(zz > 1e30) | (zz < -50)] = np.nan
valido = ~np.isnan(zz)
forma = zz.shape
canal = features.rasterize([(trecho, 1)], out_shape=forma, transform=t, all_touched=True).astype(bool) & valido
agua_m = features.rasterize([(g, 1) for g in ler("osm_agua.geojson").geometry if g.intersects(box(*jan))],
                            out_shape=forma, transform=t, all_touched=False).astype(bool)
fundo = ndimage.minimum_filter(np.where(valido, zz, np.inf), size=5)
dist, (il, ic) = ndimage.distance_transform_edt(~canal, sampling=RES, return_indices=True)
hand = zz - fundo[il, ic]
perto = valido & (dist <= MAX_DIST) & ~agua_m

e = gpd.read_file(DADOS / "pelotas.gpkg", layer="enderecos_cnefe", columns=["COD_ESPECI", "LATITUDE", "LONGITUDE"], ignore_geometry=True)
e = e[e.COD_ESPECI.isin(["Domicílio particular", "1"])]
D = gpd.GeoSeries(gpd.points_from_xy(e.LONGITUDE.astype(float), e.LATITUDE.astype(float)), crs=4326).to_crs(UTM)
dl, dc = rasterio.transform.rowcol(t, D.x.values, D.y.values)
dl, dc = np.asarray(dl), np.asarray(dc)
ok = (dl >= 0) & (dl < forma[0]) & (dc >= 0) & (dc < forma[1])
dl, dc = dl[ok], dc[ok]

borda_canal = ndimage.binary_dilation(canal, iterations=3)
manchas, casas = {}, {}
for nivel in NIVEIS_MANCHA:
    m = perto & (hand < nivel)
    rot, n = ndimage.label(m | canal, structure=np.ones((3, 3), bool))
    ligados = np.unique(rot[borda_canal & (rot > 0)])
    m = np.isin(rot, ligados) & m
    partes = [shape(g) for g, v in features.shapes(m.astype("uint8"), mask=m, transform=t, connectivity=8) if v == 1]
    g = shapely.union_all(partes).buffer(RES * 0.9, quad_segs=3).buffer(-RES * 0.9, quad_segs=3).simplify(RES * 0.8)
    g = shapely.union_all([p for p in getattr(g, "geoms", [g]) if p.area >= 12 * RES * RES])
    manchas[str(nivel)] = d_geom(g)
    casas[str(nivel)] = int(m[dl, dc].sum())
    log(f"mancha {nivel} m: {g.area / 1e6:.2f} km², {casas[str(nivel)]} casas")
saida["manchas"] = manchas
saida["casas"] = casas

# ---------- 16/08/2026 na estação da zona rural (dados reais, ANA 88851000) ----------
import pandas as pd

ev = pd.read_csv(DADOS / "eventos" / "ana_88851000_2026-08-15a17.csv", parse_dates=["hora"])
ev = ev[(ev.hora >= "2026-08-16 06:00") & (ev.hora <= "2026-08-16 12:00")]
base = ev[(ev.hora >= "2026-08-16 06:30") & (ev.hora <= "2026-08-16 07:00")].nivel_m.mean()
saida["evento"] = {
    "data": "16/08/2026", "fonte": "ANA 88851000 (estação DC-RS do Arroio Pelotas)",
    "hora": [round(h.hour + h.minute / 60, 4) for h in ev.hora],
    "chuva_mm": [round(float(v), 1) for v in ev.chuva_mm.fillna(0)],
    "subida_m": [None if pd.isna(v) else round(float(v - base), 2) for v in ev.nivel_m],
}
log("evento:", len(ev), "leituras; subida máx", round(float(ev.nivel_m.max() - base), 2), "m; chuva",
    round(float(ev.chuva_mm.sum()), 1), "mm")

# ---------- nomes ----------
lug = ler("osm_lugares.geojson")
quero = {"Pelotas": "cidade", "Quilombo": "vila"}
rot = []
for nome, tipo in quero.items():
    f = lug[lug.nome == nome]
    if len(f):
        p = f.geometry.iloc[0]
        rot.append({"nome": nome, "tipo": tipo, "x": xy(p.x, p.y)[0], "y": xy(p.x, p.y)[1]})
# relevo (posição escolhida à mão, como na plataforma)
for nome, tipo, lon, lat in [("Serra dos Tapes", "serra", -52.70, -31.40)]:
    p = gpd.GeoSeries([Point(lon, lat)], crs=4326).to_crs(UTM).iloc[0]
    rot.append({"nome": nome, "tipo": tipo, "x": xy(p.x, p.y)[0], "y": xy(p.x, p.y)[1]})
saida["lugares"] = rot

SAIDA.parent.mkdir(parents=True, exist_ok=True)
SAIDA.write_text(json.dumps(saida, ensure_ascii=False, separators=(",", ":")))
log(f"{SAIDA} ({SAIDA.stat().st_size / 1e6:.2f} MB)", {k: len(json.dumps(v)) // 1000 for k, v in saida.items()})
