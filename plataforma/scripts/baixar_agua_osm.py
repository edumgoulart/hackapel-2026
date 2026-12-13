"""Baixa do OpenStreetMap a água da região (Lagoa dos Patos, São Gonçalo, lagoas, represas e rios largos)
numa caixa maior que o limite do mapa, para não sobrar canto vazio no zoom mínimo.

Uso: .venv/bin/python plataforma/scripts/baixar_agua_osm.py          (polígonos de água)
     .venv/bin/python plataforma/scripts/baixar_agua_osm.py --rios   (rios e arroios da região, só contexto)
Grava dados_processados/osm_agua.geojson (lon/lat, colunas nome, tipo_agua, area_km2).
"""
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import geopandas as gpd
from shapely.geometry import LineString, Polygon, box
from shapely.ops import linemerge, polygonize, unary_union

CAIXA = (-53.05, -32.30, -51.60, -31.15)  # oeste, sul, leste, norte
SAIDA = Path(__file__).resolve().parents[2] / "dados_processados" / "osm_agua.geojson"
OVERPASS = "https://overpass-api.de/api/interpreter"


def consulta() -> dict:
    o, s, l, n = CAIXA
    bb = f"{s},{o},{n},{l}"
    q = f"""[out:json][timeout:180];
(
  way["natural"="water"]({bb});
  relation["natural"="water"]({bb});
  way["waterway"="riverbank"]({bb});
  relation["waterway"="riverbank"]({bb});
  way["landuse"="reservoir"]({bb});
);
out geom;"""
    req = urllib.request.Request(OVERPASS, data=urllib.parse.urlencode({"data": q}).encode(),
                                 headers={"User-Agent": "plataforma-hackapel/0.1"})
    with urllib.request.urlopen(req, timeout=240) as r:
        return json.loads(r.read())


def linha(geom):
    return LineString([(p["lon"], p["lat"]) for p in geom])


def poligono_relacao(rel) -> Polygon | None:
    fora = [linha(m["geometry"]) for m in rel["members"] if m.get("geometry") and m.get("role", "outer") in ("outer", "")]
    dentro = [linha(m["geometry"]) for m in rel["members"] if m.get("geometry") and m.get("role") == "inner"]
    ext = unary_union(list(polygonize(linemerge(fora)))) if fora else None
    if ext is None or ext.is_empty:
        return None
    if dentro:
        ilhas = unary_union(list(polygonize(linemerge(dentro))))
        if not ilhas.is_empty:
            ext = ext.difference(ilhas)
    return ext


def main():
    dados = consulta()
    linhas = []
    for e in dados["elements"]:
        t = e.get("tags", {})
        if e["type"] == "way":
            g = e.get("geometry") or []
            if len(g) < 4 or (g[0]["lat"], g[0]["lon"]) != (g[-1]["lat"], g[-1]["lon"]):
                continue
            geo = Polygon([(p["lon"], p["lat"]) for p in g])
        else:
            geo = poligono_relacao(e)
        if geo is None or geo.is_empty:
            continue
        tipo = t.get("water") or ("reservoir" if t.get("landuse") == "reservoir" else
                                  "river" if t.get("waterway") == "riverbank" else None)
        linhas.append({"nome": t.get("name"), "tipo_agua": tipo, "geometry": geo.buffer(0)})
    g = gpd.GeoDataFrame(linhas, crs=4326)
    g["geometry"] = g.geometry.intersection(box(*CAIXA))
    g = g[~g.geometry.is_empty]
    g["area_km2"] = g.to_crs(31982).area / 1e6
    g = g[g.area_km2 >= 0.005].copy()  # tira poças e piscinas
    g["geometry"] = g.geometry.simplify(0.00008)
    g.to_file(SAIDA, driver="GeoJSON")
    print(f"{len(g)} polígonos, caixa {g.total_bounds.round(3)} -> {SAIDA}", file=sys.stderr)
    print(g.drop(columns="geometry").sort_values("area_km2").tail(10).to_string())




def rios_regiao():
    """Rios e arroios (linhas) da caixa toda, só como contexto fora da área estudada."""
    o, s, l, n = CAIXA
    q = f"""[out:json][timeout:180];way["waterway"~"^(river|stream)$"]({s},{o},{n},{l});out geom;"""
    req = urllib.request.Request(OVERPASS, data=urllib.parse.urlencode({"data": q}).encode(),
                                 headers={"User-Agent": "plataforma-hackapel/0.1"})
    with urllib.request.urlopen(req, timeout=240) as r:
        els = json.loads(r.read())["elements"]
    g = gpd.GeoDataFrame([{"nome": e.get("tags", {}).get("name"), "tipo": e["tags"]["waterway"], "geometry": linha(e["geometry"])}
                          for e in els if len(e.get("geometry") or []) > 1], crs=4326)
    g["geometry"] = g.geometry.simplify(0.00008)
    destino = SAIDA.with_name("osm_rios_regiao.geojson")
    g.to_file(destino, driver="GeoJSON")
    print(f"{len(g)} linhas -> {destino}", file=sys.stderr)


if __name__ == "__main__":
    rios_regiao() if "--rios" in sys.argv else main()
