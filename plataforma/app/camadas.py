"""Camadas do mapa (canais, arroios e sub-bacias) e busca do curso d'água mais próximo de um ponto."""
import json
from functools import lru_cache

import geopandas as gpd
from shapely.geometry import Point

from . import config

UTM = 31982  # SIRGAS 2000 / UTM 22S, em metros


@lru_cache
def _cursos():
    g = gpd.read_file(config.ARROIOS_GPKG, layer="cursos_dagua")
    return g, g.to_crs(UTM)


@lru_cache
def _subbacias():
    g = gpd.read_file(config.ARROIOS_GPKG, layer="subbacias")
    return g, g.to_crs(UTM)


RIBEIRINHO, URBANO = "ribeirinho", "drenagem_urbana"
NOME_TIPO = {"river": "rio", "stream": "arroio", "canal_macrodrenagem": "canal de macrodrenagem",
             "canal": "canal", "drain": "dreno", "ditch": "vala"}


def classe(nome, tipo) -> str:
    """Rio/arroio natural e São Gonçalo = margem ribeirinha; canais, drenos e valas = escoamento urbano."""
    n = (nome or "").lower()
    if tipo in ("river", "stream") or n.startswith("arroio") or "gonçalo" in n:
        return RIBEIRINHO
    return URBANO


@lru_cache
def cursos_geojson() -> dict:
    g, _ = _cursos()
    g = g[["nome", "tipo", "fonte", "km", "z_leito_mediana_m", "geometry"]].copy()
    g["classe"] = [classe(n, t) for n, t in zip(g.nome, g.tipo)]
    g["tipo_pt"] = g.tipo.map(NOME_TIPO).fillna(g.tipo)
    g["geometry"] = g.geometry.simplify(0.00005)  # ~5 m
    g["nome"] = g.nome.fillna("").where(~g.nome.fillna("").str.startswith("(sem nome"), "")
    g["km"] = g.km.round(2)
    return json.loads(g.to_json(drop_id=True))


@lru_cache
def bairros_geojson() -> dict:
    """Microrregiões do kit (bairros), com a macrorregião administrativa de cada uma."""
    g = gpd.read_file(config.RAIZ_REPO / "dados_processados" / "pelotas.gpkg", layer="microrregioes").to_crs(4326)
    g = g[["nomemicro", "nomemacro", "geometry"]].rename(columns={"nomemicro": "nome", "nomemacro": "regiao"})
    g["geometry"] = g.geometry.force_2d().simplify(0.00005)
    _ponto_rotulo(g)
    return json.loads(g.to_json(drop_id=True))


def _ponto_rotulo(g):
    """Ponto de dentro do polígono para escrever o nome (o centroide pode cair fora)."""
    p = g.to_crs(UTM).geometry.representative_point().to_crs(4326)
    g["rot_lat"], g["rot_lon"] = p.y.round(5), p.x.round(5)


@lru_cache
def regioes_geojson() -> dict:
    """As macrorregiões administrativas da cidade (Centro, Fragata, Três Vendas, Areal...), juntando os bairros."""
    g = gpd.read_file(config.RAIZ_REPO / "dados_processados" / "pelotas.gpkg", layer="microrregioes").to_crs(UTM)
    g["geometry"] = g.geometry.force_2d().buffer(1)
    r = g.dissolve("nomemacro").reset_index()[["nomemacro", "geometry"]].rename(columns={"nomemacro": "nome"})
    r["geometry"] = r.geometry.buffer(-1).simplify(5)
    r = r.to_crs(4326)
    _ponto_rotulo(r)
    return json.loads(r.to_json(drop_id=True))


@lru_cache
def ruas_geojson() -> dict:
    """Ruas da zona urbana (OSM), para o zoom de perto. Sem nada a menos de LIMPA_BR_M da BR (igual às vias)."""
    g = gpd.read_file(config.RAIZ_REPO / "dados_processados" / "osm_ruas_cidade.geojson").to_crs(UTM)
    br = gpd.read_file(config.RAIZ_REPO / "dados_processados" / "osm_vias.geojson").to_crs(UTM)
    g = _longe_da_br(g, br[br.classe == "br"]).to_crs(4326)
    return json.loads(g.to_json(drop_id=True))


@lru_cache
def municipio_geojson() -> dict:
    """Contorno do município de Pelotas (malha do IBGE)."""
    g = gpd.read_file(config.RAIZ_REPO / "dados_processados" / "ibge_pelotas.geojson")
    return json.loads(g.to_json(drop_id=True))


@lru_cache
def agua_geojson() -> dict:
    """Lagoa dos Patos, São Gonçalo, lagoas e represas (polígonos do OpenStreetMap)."""
    g = gpd.read_file(config.RAIZ_REPO / "dados_processados" / "osm_agua.geojson")
    g["nome"] = g.nome.fillna("")
    g.loc[(g.nome == "") & (g.tipo_agua == "river") & (g.area_km2 > 10), "nome"] = "Canal São Gonçalo"
    g["area_km2"] = g.area_km2.round(2)
    return json.loads(g.to_json(drop_id=True))


@lru_cache
def rios_regiao_geojson() -> dict:
    """Rios e arroios fora da área estudada, para o mapa não acabar no meio do campo."""
    g = gpd.read_file(config.RAIZ_REPO / "dados_processados" / "osm_rios_regiao.geojson")
    g["nome"] = g.nome.fillna("")
    g["geometry"] = g.geometry.simplify(0.0002)
    return json.loads(g.to_json(drop_id=True))


@lru_cache
def zonas_baixas_geojson(limite_m: float = 1.0, celula_m: int = 250) -> dict:
    """Quadrados de 250 m com domicílios até 1 m acima do curso d'água mais próximo,
    separados em margem ribeirinha e escoamento urbano (pelo curso mais próximo)."""
    import pandas as pd
    from shapely.geometry import box as caixa

    raiz = config.RAIZ_REPO / "dados_processados"
    e = pd.read_parquet(raiz / "enderecos.parquet", columns=["COD_UNICO_", "COD_ESPECI", "LATITUDE", "LONGITUDE"])
    x = pd.read_parquet(raiz / "exposicao_arroios.parquet")
    d = e[e.COD_ESPECI == "Domicílio particular"].drop_duplicates("COD_UNICO_").merge(x, on="COD_UNICO_")
    d = d[(d.altura_sobre_leito_m <= limite_m) & d.curso_dagua_proximo.notna()]
    d["classe"] = [classe(n, t) for n, t in zip(d.curso_dagua_proximo, d.tipo_curso)]
    p = gpd.GeoDataFrame(d, geometry=gpd.points_from_xy(d.LONGITUDE, d.LATITUDE), crs=4326).to_crs(UTM)
    p["cx"], p["cy"] = (p.geometry.x // celula_m).astype(int), (p.geometry.y // celula_m).astype(int)
    grp = p.groupby(["cx", "cy"])
    resumo = grp.agg(domicilios=("COD_UNICO_", "size"),
                     ribeirinhos=("classe", lambda s: int((s == RIBEIRINHO).sum())),
                     curso=("curso_dagua_proximo", lambda s: s.mode().iat[0]),
                     altura_media_m=("altura_sobre_leito_m", "mean")).reset_index()
    resumo["classe"] = [RIBEIRINHO if r * 2 >= n else URBANO for r, n in zip(resumo.ribeirinhos, resumo.domicilios)]
    resumo["altura_media_m"] = resumo.altura_media_m.round(2)
    geo = [caixa(cx * celula_m, cy * celula_m, (cx + 1) * celula_m, (cy + 1) * celula_m) for cx, cy in zip(resumo.cx, resumo.cy)]
    z = gpd.GeoDataFrame(resumo.drop(columns=["cx", "cy", "ribeirinhos"]), geometry=geo, crs=UTM).to_crs(4326)
    return json.loads(z.to_json(drop_id=True))


@lru_cache
def manchas_baixas_geojson(limite_m: float = 1.0) -> dict:
    """Manchas contínuas onde há domicílios até 1 m acima do curso d'água mais próximo.
    Cada casa vira um círculo de 45 m; os círculos se juntam e a borda é alisada (sem quadriculado).
    Separadas em margem ribeirinha e escoamento urbano pelo curso mais próximo de cada casa."""
    import pandas as pd

    raiz = config.RAIZ_REPO / "dados_processados"
    e = pd.read_parquet(raiz / "enderecos.parquet", columns=["COD_UNICO_", "COD_ESPECI", "LATITUDE", "LONGITUDE"])
    x = pd.read_parquet(raiz / "exposicao_arroios.parquet")
    d = e[e.COD_ESPECI == "Domicílio particular"].drop_duplicates("COD_UNICO_").merge(x, on="COD_UNICO_")
    d = d[(d.altura_sobre_leito_m <= limite_m) & d.curso_dagua_proximo.notna()]
    d["classe"] = [classe(n, t) for n, t in zip(d.curso_dagua_proximo, d.tipo_curso)]
    p = gpd.GeoDataFrame(d, geometry=gpd.points_from_xy(d.LONGITUDE, d.LATITUDE), crs=4326).to_crs(UTM)
    partes = []
    for cl, grp in p.groupby("classe"):
        mancha = grp.geometry.buffer(45, 8).union_all().buffer(35).buffer(-35).simplify(6)
        pol = gpd.GeoDataFrame(geometry=[mancha], crs=UTM).explode(index_parts=False).reset_index(drop=True)
        pol["classe"] = cl
        j = gpd.sjoin(grp[["COD_UNICO_", "curso_dagua_proximo", "altura_sobre_leito_m", "geometry"]], pol, predicate="within")
        r = j.groupby("index_right").agg(domicilios=("COD_UNICO_", "size"),
                                         curso=("curso_dagua_proximo", lambda s: s.mode().iat[0]),
                                         altura_media_m=("altura_sobre_leito_m", "mean"))
        pol = pol.join(r)
        partes.append(pol[pol.domicilios >= 3])
    z = gpd.GeoDataFrame(pd.concat(partes, ignore_index=True), crs=UTM).to_crs(4326)
    z["domicilios"] = z.domicilios.astype(int)
    z["altura_media_m"] = z.altura_media_m.round(2)
    return json.loads(z.to_json(drop_id=True))


COLADA_NA_BR_M = 25      # trecho de outra via a até 25 m da BR...
COLADA_MIN_M = 80        # ...por pelo menos 80 m (corre junto dela, não só cruza) é desenhado como BR
LIMPA_BR_M = 45          # nenhuma via clara a menos disso da BR (alças, retornos, laterais): ou é BR ou some
SOBRA_MIN_M = 60         # pedacinho de via clara que sobra do corte e fica menor que isso também some


def _longe_da_br(g: gpd.GeoDataFrame, br: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Apaga das vias claras tudo a menos de LIMPA_BR_M da BR, e os tocos curtos que o corte deixa encostados nela."""
    perto = br.union_all().buffer(LIMPA_BR_M)
    g = g.assign(geometry=g.geometry.difference(perto)).explode(index_parts=False)
    toco = (g.length < SOBRA_MIN_M) & g.intersects(perto.buffer(1))
    return g[~g.is_empty & ~toco]


@lru_cache
def vias_geojson() -> dict:
    """BRs (cinza escuro no mapa) e avenidas principais do OSM.

    No OSM, alças, saídas, laterais, viadutos e trechos de rodovia sem o número "BR" vêm como via comum e
    ficavam no cinza claro das avenidas, colados na BR. O pedaço que corre junto da BR vira classe "br" (sem
    número, então não ganha placa). Qualquer outro pedaço de via clara a menos de LIMPA_BR_M da BR é apagado:
    perto da BR só aparece cinza escuro."""
    g = gpd.read_file(config.RAIZ_REPO / "dados_processados" / "osm_vias.geojson").to_crs(UTM)
    br = g[g.classe == "br"]
    faixa = br.union_all().buffer(COLADA_NA_BR_M)
    outros = g[g.classe != "br"].copy()
    colado = outros.assign(geometry=outros.geometry.intersection(faixa)).explode(index_parts=False)
    colado = colado[~colado.is_empty & (colado.length >= COLADA_MIN_M)]
    tirar = colado.geometry.buffer(1).groupby(level=0).agg(lambda s: s.union_all())
    outros.loc[tirar.index, "geometry"] = outros.loc[tirar.index].geometry.difference(gpd.GeoSeries(tirar, crs=UTM))
    # o resto que ainda encosta na BR (retorno, alça curta, rua cortada) sai do mapa
    outros = _longe_da_br(outros, br)
    colado = colado.assign(classe="br", ref=None)
    import pandas as pd
    v = gpd.GeoDataFrame(pd.concat([br, colado, outros], ignore_index=True), crs=UTM).to_crs(4326)
    return json.loads(v.to_json(drop_id=True))


@lru_cache
def lugares_geojson() -> dict:
    """Nomes de cidades, bairros e localidades do OSM."""
    g = gpd.read_file(config.RAIZ_REPO / "dados_processados" / "osm_lugares.geojson")
    return json.loads(g.to_json(drop_id=True))


# Casas de bombas do SANEP. Só a Anglo está no OpenStreetMap; as outras 6 (Castilho, Doquinhas,
# Farroupilha, Leste, Olvebra, Pontal da Barra) precisam de coordenada do SANEP.
CASAS_BOMBAS = [
    {"nome": "Casa de Bombas Anglo", "lat": -31.780464, "lon": -52.3257619, "fonte": "OSM (SANEP)"},
    {"nome": "Estação de bombeamento (sem nome no OSM)", "lat": -31.7292879, "lon": -52.3691723, "fonte": "OSM"},
]


@lru_cache
def subbacias_geojson() -> dict:
    g, _ = _subbacias()
    g = g.copy()
    g["geometry"] = g.geometry.simplify(0.0002)
    return json.loads(g.to_json(drop_id=True))


def onde(lat: float, lon: float, raio_m: float = 400) -> dict:
    """Curso d'água mais próximo (até raio_m) e sub-bacia do ponto."""
    p = gpd.GeoSeries([Point(lon, lat)], crs=4326).to_crs(UTM)[0]
    _, cm = _cursos()
    perto = cm[cm.distance(p) <= raio_m]
    curso, dist = None, None
    if len(perto):
        d = perto.distance(p)
        com_nome = perto[~perto.nome.fillna("").str.startswith("(sem nome")]
        alvo = com_nome if len(com_nome) else perto
        i = alvo.distance(p).idxmin()
        curso, dist = alvo.loc[i, "nome"], round(float(d.loc[i]), 1)
    _, sm = _subbacias()
    dentro = sm[sm.contains(p)]
    sub = dentro.iloc[0] if len(dentro) else None
    return {
        "curso_dagua": curso,
        "distancia_m": dist,
        "subbacia": None if sub is None else sub["subbacia"],
        "domicilios_ate_2m_na_subbacia": None if sub is None or sub["dom_ate_2m"] != sub["dom_ate_2m"] else int(sub["dom_ate_2m"]),
    }


# ---------- camadas temáticas (os botões do topo do mapa) ----------

GPKG = config.RAIZ_REPO / "dados_processados" / "pelotas.gpkg"


def _leve(g, tol=0.00003):
    g = g.to_crs(4326)
    g["geometry"] = g.geometry.force_2d().simplify(tol)
    return json.loads(g[~g.geometry.is_empty].to_json(drop_id=True))


@lru_cache
def alagadas_2024_geojson() -> dict:
    """Áreas que alagaram em 2024 (kit). Só a causa: o nome e o relato podem ter dado pessoal (LGPD)."""
    g = gpd.read_file(GPKG, layer="areas_alagadas_2024")
    return _leve(g[["causa", "area_km2", "geometry"]].assign(area_km2=lambda d: d.area_km2.round(3)))


@lru_cache
def cotas_geojson(ate_m: int = 2) -> dict:
    """Áreas abaixo de 2 m ou de 4 m (Decreto 7.072/2025), dizendo se ficam dentro ou fora do dique."""
    g = gpd.read_file(GPKG, layer="cotas_decreto_7072")
    if ate_m <= 2:
        g = g[g.faixa == "0-2m"]
    return _leve(g[["faixa", "local_dique", "geometry"]])


@lru_cache
def risco_2024_geojson() -> dict:
    """Mapa de risco da Defesa Civil de 07/05/2024: evacuação imediata e alerta."""
    return _leve(gpd.read_file(GPKG, layer="mapa_risco_2024")[["nivel", "geometry"]])


@lru_cache
def saude_geojson() -> dict:
    """UBS e hospitais do kit."""
    g = gpd.read_file(GPKG, layer="equipamentos")
    g = g[g.tipo.isin(["UBS", "Hospital"])][["nome", "tipo", "altitude_m", "geometry"]].to_crs(4326)
    g["altitude_m"] = g.altitude_m.round(1)
    return json.loads(g.to_json(drop_id=True))


@lru_cache
def escolas_geojson() -> dict:
    """Escolas do kit (estaduais, municipais e particulares) e faculdades/ensino técnico do OpenStreetMap."""
    g = gpd.read_file(GPKG, layer="equipamentos")
    g = g[g.tipo.str.startswith("Escola")][["nome", "tipo", "altitude_m", "alagado_2024", "geometry"]].to_crs(4326)
    g["altitude_m"] = g.altitude_m.round(1)
    escolas = json.loads(g.to_json(drop_id=True))
    fac = config.RAIZ_REPO / "dados_processados" / "osm_faculdades.geojson"
    if fac.exists():
        escolas["features"] += json.loads(fac.read_text(encoding="utf-8"))["features"]
    return escolas


def sugestoes_sensores() -> list:
    """Pontos onde ainda faltam sensores (plataforma/sugestoes_sensores.json, gerado por analise/sugerir_sensores.py)."""
    p = config.PASTA / "sugestoes_sensores.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
