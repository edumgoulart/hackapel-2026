"""Exposição dos domicílios aos arroios e canais urbanos de Pelotas.

Para cada endereço do CNEFE, acha o curso d'água mais próximo (canais de
macrodrenagem da Prefeitura/GeoPelotas + arroios do OpenStreetMap, até 500 m) e calcula quantos metros o terreno está acima do leito dele, usando
o MDT de 50 cm do kit. É uma aproximação do HAND (Height Above Nearest
Drainage) por distância em linha reta, não pelo caminho do escoamento.

Saídas:
- dados_processados/arroios.gpkg, camadas `cursos_dagua` (rede com nome, fonte,
  tipo e cota mediana do leito onde o MDT cobre) e `subbacias` (7 sub-bacias
  oficiais com o resumo de exposição).
- dados_processados/exposicao_arroios.parquet: COD_UNICO_, arroio mais
  próximo, distância e altura acima do leito.

Requer o MDT (ver README) e internet na primeira execução (baixa OSM e GeoPelotas).
Dados do OSM: © colaboradores do OpenStreetMap, licença ODbL. Canais e
sub-bacias: Prefeitura de Pelotas (GeoPelotas, ArcGIS REST público).

Uso: .venv/bin/python analise/exposicao_arroios.py
"""
import json
import urllib.parse
import urllib.request
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.enums import Resampling
from shapely.geometry import LineString

RAIZ = Path(__file__).resolve().parent.parent
MDT = RAIZ / "HackaPel 2026 - Material de Apoio/MDT - Modelo Digital de Terreno/mdt_50cm_2015_mosaico32bts.tif"
OUT = RAIZ / "dados_processados"
CACHE = OUT / "osm_waterways.json"
GEOPEL = "https://services7.arcgis.com/eZCVR8OCOrxMQJ75/arcgis/rest/services/Bacia_Pelotas/FeatureServer"
CACHE_CANAIS = OUT / "geopelotas_canais_macrodrenagem.geojson"
CACHE_BACIAS = OUT / "geopelotas_subbacias.geojson"
BBOX = (-31.95, -52.60, -31.55, -52.05)  # sul, oeste, norte, leste
TIPOS = ["river", "stream", "canal", "drain", "ditch"]
LAGOA_CANAL = {"São Gonçalo", "Canal São Gonçalo"}  # já monitorados (ANA/FURG)


def baixa_osm() -> dict:
    if CACHE.exists():
        return json.loads(CACHE.read_text())
    s, w, n, e = BBOX
    q = f'[out:json][timeout:90];(way["waterway"]({s},{w},{n},{e}););out tags geom;'
    req = urllib.request.Request(
        "https://overpass-api.de/api/interpreter",
        data=urllib.parse.urlencode({"data": q}).encode(),
        headers={"User-Agent": "hackapel-analise/1.0"},
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        d = json.load(r)
    CACHE.write_text(json.dumps(d))
    return d


def baixa_geopelotas(camada: int, cache: Path) -> gpd.GeoDataFrame:
    if not cache.exists():
        url = f"{GEOPEL}/{camada}/query?where=1%3D1&outFields=*&outSR=4326&f=geojson"
        req = urllib.request.Request(url, headers={"User-Agent": "hackapel-analise/1.0"})
        with urllib.request.urlopen(req, timeout=120) as r:
            cache.write_bytes(r.read())
    return gpd.read_file(cache)


def cursos_dagua() -> gpd.GeoDataFrame:
    """Canais oficiais da Prefeitura + arroios do OSM que não duplicam um canal oficial."""
    can = baixa_geopelotas(4, CACHE_CANAIS)
    can = gpd.GeoDataFrame({"osm_id": -can.FID, "nome": can.Nome.str.strip(), "tipo": "canal_macrodrenagem",
                            "fonte": "GeoPelotas", "geometry": can.geometry}, crs=can.crs).explode(index_parts=False)
    osm = cursos_osm()
    osm["fonte"] = "OSM"
    # descarta trechos do OSM cujo meio fica a menos de 30 m de um canal oficial
    can_utm, osm_utm = can.to_crs(31982), osm.to_crs(31982)
    meio = osm_utm.geometry.interpolate(0.5, normalized=True)
    perto = gpd.GeoSeries(meio, crs=31982).distance(can_utm.union_all()) < 30
    g = pd.concat([can, osm[~perto.values]], ignore_index=True)
    return gpd.GeoDataFrame(g, crs=4326)


def cursos_osm() -> gpd.GeoDataFrame:
    linhas = []
    for el in baixa_osm()["elements"]:
        tags = el.get("tags", {})
        if el["type"] == "way" and len(el.get("geometry", [])) > 1 and tags.get("waterway") in TIPOS:
            linhas.append({
                "osm_id": el["id"],
                "nome": tags.get("name"),
                "tipo": tags["waterway"],
                "geometry": LineString([(p["lon"], p["lat"]) for p in el["geometry"]]),
            })
    g = gpd.GeoDataFrame(linhas, crs=4326)
    g["nome"] = g.nome.fillna("(sem nome: " + g.tipo + ")")
    return g


def mdt_fundo(fator=8):
    """MDT reamostrado (4 m) com mínimo numa janela 3x3, para pegar o fundo do canal."""
    with rasterio.open(MDT) as r:
        H, W = r.height // fator, r.width // fator
        a = r.read(1, out_shape=(H, W), resampling=Resampling.nearest).astype("float32")
        tr = r.transform * r.transform.scale(r.width / W, r.height / H)
        crs = r.crs
    a[(a > 1e30) | (a < -50)] = np.nan
    p = np.pad(a, 1, constant_values=np.nan)
    with np.errstate(all="ignore"):
        fundo = np.nanmin(np.stack([p[i:i + H, j:j + W] for i in range(3) for j in range(3)]), axis=0)
    return fundo, tr, crs


def pontos_do_leito(g, fundo, tr, crs, passo=10):
    g = g.to_crs(crs)
    pts = []
    for _, row in g.iterrows():
        for d in np.arange(0, row.geometry.length, passo):
            q = row.geometry.interpolate(d)
            pts.append((row.osm_id, row.nome, row.tipo, q.x, q.y))
    P = pd.DataFrame(pts, columns=["osm_id", "arroio", "tipo", "x", "y"])
    col, lin = ~tr * (P.x.values, P.y.values)
    col, lin = np.floor(col).astype(int), np.floor(lin).astype(int)
    ok = (col >= 0) & (col < fundo.shape[1]) & (lin >= 0) & (lin < fundo.shape[0])
    z = np.full(len(P), np.nan, dtype="float32")
    z[ok] = fundo[lin[ok], col[ok]]
    P["z_leito"] = z
    P = P.dropna(subset=["z_leito"])
    return gpd.GeoDataFrame(P, geometry=gpd.points_from_xy(P.x, P.y), crs=crs)


def main():
    g = cursos_dagua()
    fundo, tr, crs = mdt_fundo()
    leito = pontos_do_leito(g, fundo, tr, crs)
    z = leito.groupby("osm_id").z_leito.median().rename("z_leito_mediana_m")
    g = g.merge(z, left_on="osm_id", right_index=True, how="left")
    g["km"] = g.to_crs(31982).length / 1000
    g.to_file(OUT / "arroios.gpkg", layer="cursos_dagua", driver="GPKG")

    bacias = baixa_geopelotas(3, CACHE_BACIAS)[["nome", "area_km2", "geometry"]].rename(columns={"nome": "subbacia"})
    e = pd.read_parquet(OUT / "enderecos.parquet")
    e = e[e.altitude_m.notna()]
    ge = gpd.GeoDataFrame(e, geometry=gpd.points_from_xy(e.LONGITUDE, e.LATITUDE), crs=4326).to_crs(crs)
    j = gpd.sjoin_nearest(ge, leito[["arroio", "tipo", "z_leito", "geometry"]], how="left",
                          max_distance=500, distance_col="dist_m")
    j = j[~j.index.duplicated()].drop(columns="index_right")
    j["altura_sobre_leito_m"] = j.altitude_m - j.z_leito
    jb = gpd.sjoin(j[["geometry"]], bacias.to_crs(crs), how="left", predicate="within")
    j["subbacia"] = jb[~jb.index.duplicated()].subbacia
    saida = j[["COD_UNICO_", "subbacia", "arroio", "tipo", "dist_m", "z_leito", "altura_sobre_leito_m"]]
    saida = saida.rename(columns={"arroio": "curso_dagua_proximo", "tipo": "tipo_curso", "z_leito": "z_leito_m"})
    # um endereço pode ter várias linhas (uma por espécie) no mesmo ponto: guarda uma por COD_UNICO_
    saida = saida.drop_duplicates("COD_UNICO_")
    saida.to_parquet(OUT / "exposicao_arroios.parquet", index=False)

    # resumo: domicílios baixos em relação a arroios e canais urbanos (sem lagoa e São Gonçalo)
    d = j[(j.COD_ESPECI == "Domicílio particular") & j.arroio.notna() & ~j.arroio.isin(LAGOA_CANAL)]
    for lim in (1, 2, 3):
        s = d[d.altura_sobre_leito_m <= lim]
        fora = s[~s.risco_2024 & ~s.alagado_2024]
        print(f"até {lim} m acima do leito: {len(s):>6} domicílios | alagados em 2024: {s.alagado_2024.sum():>5} "
              f"| fora do mapa de risco e não alagados: {len(fora):>6} (altitude mediana {fora.altitude_m.median():.1f} m)")
    s = d[(d.altura_sobre_leito_m <= 2) & ~d.risco_2024 & ~d.alagado_2024]
    print("\nMicrorregiões com mais domicílios até 2 m acima de um arroio e fora do mapa de risco de 2024:")
    print(s.nomemicro.value_counts().head(12).to_string())
    print("\nCursos d'água mais próximos desses domicílios:")
    print(s.arroio.value_counts().head(15).to_string())

    res = d.assign(baixo=d.altura_sobre_leito_m <= 2).groupby("subbacia").apply(lambda x: pd.Series({
        "dom_ate_2m": int(x.baixo.sum()),
        "alagados_2024": int((x.baixo & x.alagado_2024).sum()),
        "fora_risco_nao_alagados": int((x.baixo & ~x.risco_2024 & ~x.alagado_2024).sum()),
    }))
    bacias = bacias.merge(res, left_on="subbacia", right_index=True, how="left")
    bacias.to_file(OUT / "arroios.gpkg", layer="subbacias", driver="GPKG")
    print("\nPor sub-bacia oficial (domicílios até 2 m acima do leito):")
    print(bacias.drop(columns="geometry").sort_values("fora_risco_nao_alagados", ascending=False).to_string(index=False))


if __name__ == "__main__":
    main()
