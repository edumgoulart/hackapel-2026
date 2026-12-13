"""Baixa do OpenStreetMap as rodovias (BRs), as avenidas principais e os nomes de lugares da região,
para o mapa ter referência sem depender de mapa de fundo em quadradinhos.

Uso: .venv/bin/python plataforma/scripts/baixar_vias_osm.py [vias] [lugares] [ruas] [municipio]   (sem nada: tudo)
Grava dados_processados/osm_vias.geojson, osm_lugares.geojson, osm_ruas_cidade.geojson (ruas da zona urbana)
e ibge_pelotas.geojson (contorno do município, da malha do IBGE).
"""
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import geopandas as gpd
from shapely.geometry import LineString, Point
from shapely.ops import linemerge

CAIXA = (-53.05, -32.30, -51.60, -31.15)  # a mesma de baixar_agua_osm.py
DESTINO = Path(__file__).resolve().parents[2] / "dados_processados"
OVERPASS = "https://overpass-api.de/api/interpreter"


ESPELHOS = [OVERPASS, "https://overpass.kumi.systems/api/interpreter", "https://overpass.private.coffee/api/interpreter"]


def _post(q: str) -> list:
    """Tenta o Overpass principal e, se der erro (502, 504, fila cheia), os espelhos."""
    erro = None
    for url in ESPELHOS:
        try:
            req = urllib.request.Request(url, data=urllib.parse.urlencode({"data": q}).encode(),
                                         headers={"User-Agent": "plataforma-hackapel/0.1"})
            with urllib.request.urlopen(req, timeout=240) as r:
                return json.loads(r.read())["elements"]
        except Exception as e:  # noqa: BLE001
            erro = e
            print(f"{url}: {e}", file=sys.stderr)
    raise erro


def overpass(corpo: str) -> list:
    o, s, l, n = CAIXA
    return _post(f"[out:json][timeout:180][bbox:{s},{o},{n},{l}];{corpo}")


def vias():
    els = overpass('way["highway"~"^(motorway|trunk|primary|secondary)(_link)?$"];out geom;')
    linhas = []
    for e in els:
        t = e.get("tags", {})
        if len(e.get("geometry") or []) < 2:
            continue
        ref = t.get("ref", "")
        br = ";".join(r.strip() for r in ref.split(";") if r.strip().upper().startswith("BR"))
        # rodovia (motorway/trunk e as alças) conta como BR mesmo sem o número no OSM: trevos, viadutos e alças
        # muitas vezes vêm sem "ref" e ficavam no cinza claro das avenidas
        rodovia = t["highway"].startswith(("motorway", "trunk"))
        classe = "br" if br or rodovia else ("principal" if t["highway"].startswith("primary") else "secundaria")
        linhas.append({"classe": classe, "ref": br or ref or None, "nome": t.get("name"),
                       "geometry": LineString([(p["lon"], p["lat"]) for p in e["geometry"]])})
    g = gpd.GeoDataFrame(linhas, crs=4326)
    # junta os trechos de cada via para o arquivo ficar leve
    juntos = []
    for (classe, ref, nome), grp in g.groupby(["classe", g.ref.fillna(""), g.nome.fillna("")]):
        geo = linemerge(list(grp.geometry))
        juntos.append({"classe": classe, "ref": ref or None, "nome": nome or None, "geometry": geo.simplify(0.00005)})
    g = gpd.GeoDataFrame(juntos, crs=4326)
    g.to_file(DESTINO / "osm_vias.geojson", driver="GeoJSON")
    print(f"vias: {len(g)} ({g.classe.value_counts().to_dict()})", file=sys.stderr)


def lugares():
    els = overpass('node["place"~"^(city|town|village|suburb|neighbourhood|hamlet|island|locality)$"]["name"];out;')
    g = gpd.GeoDataFrame([{"nome": e["tags"]["name"], "tipo": e["tags"]["place"], "geometry": Point(e["lon"], e["lat"])}
                          for e in els], crs=4326)
    g.to_file(DESTINO / "osm_lugares.geojson", driver="GeoJSON")
    print(f"lugares: {len(g)} ({g.tipo.value_counts().to_dict()})", file=sys.stderr)


CIDADE = (-52.50, -31.82, -52.12, -31.60)  # zona urbana, Laranjal e Z3 (oeste, sul, leste, norte)


def ruas():
    """Ruas da cidade (as que não são avenida principal), com nome, para o zoom de perto."""
    import time
    o, s, l, n = CIDADE
    els, vistos = [], set()
    # em 4 pedaços: a consulta inteira de uma vez costuma levar 502 do Overpass
    for (a, b) in [(o, (o + l) / 2), ((o + l) / 2, l)]:
        for (c, d) in [(s, (s + n) / 2), ((s + n) / 2, n)]:
            q = (f'[out:json][timeout:120][bbox:{c},{a},{d},{b}];'
                 'way["highway"~"^(tertiary|tertiary_link|residential|unclassified|living_street|pedestrian)$"];out geom;')
            for e in _post(q):
                if e["id"] not in vistos:
                    vistos.add(e["id"])
                    els.append(e)
            time.sleep(3)
    g = gpd.GeoDataFrame([{"classe": "terciaria" if e["tags"]["highway"].startswith("tertiary") else "rua",
                           "nome": e["tags"].get("name"),
                           "geometry": LineString([(p["lon"], p["lat"]) for p in e["geometry"]])}
                          for e in els if len(e.get("geometry") or []) > 1], crs=4326)
    g["geometry"] = g.geometry.simplify(0.00002)  # ~2 m
    g.to_file(DESTINO / "osm_ruas_cidade.geojson", driver="GeoJSON")
    print(f"ruas: {len(g)} ({g.classe.value_counts().to_dict()})", file=sys.stderr)


def municipio():
    url = ("https://servicodados.ibge.gov.br/api/v3/malhas/municipios/4314407"
           "?formato=application/vnd.geo%2Bjson&qualidade=maxima")
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "plataforma-hackapel/0.1"}), timeout=60) as r:
        g = gpd.read_file(r.read().decode())
    g["nome"] = "Pelotas"
    g[["nome", "geometry"]].to_file(DESTINO / "ibge_pelotas.geojson", driver="GeoJSON")
    print(f"município: caixa {g.total_bounds.round(3)}", file=sys.stderr)


if __name__ == "__main__":
    etapas = {"vias": vias, "lugares": lugares, "ruas": ruas, "municipio": municipio}
    for nome in (sys.argv[1:] or etapas):
        etapas[nome]()
