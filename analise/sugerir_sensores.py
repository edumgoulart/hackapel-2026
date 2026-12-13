"""Onde mais faltam medidores de nível nos canais e arroios de Pelotas.

Parte da exposição calculada em `analise/exposicao_arroios.py` (altura de cada
endereço acima do leito do curso d'água mais próximo) e:

1. resume, por canal/arroio, os domicílios a até 1 m e 2 m acima do leito, os
   que alagaram em 2024, os que ficaram fora do mapa de risco de 2024 e as
   escolas e unidades de saúde baixas;
2. corta cada curso d'água em trechos de ~1 km, projeta cada domicílio no
   trecho mais próximo do seu curso e conta as casas baixas por trecho;
3. dá uma nota a cada trecho (casas baixas, 2024, escolas/saúde, histórico da
   seção 7 da pesquisa, sub-bacia sem sensor, ponte para instalar), descarta
   os trechos a menos de ~1 km (1,2 km) de um sensor que já temos no mesmo curso, e
   escolhe os melhores sem repetir trecho vizinho;
4. acrescenta pontos de aviso antecipado (montante) e de sub-bacia sem
   nenhum sensor, que não aparecem pela contagem de casas;
5. põe cada ponto em cima da linha do curso d'água, de preferência numa
   ponte/cruzamento de rua a até 300 m.

Saídas (só contagens agregadas, nenhum endereço):
- plataforma/sugestoes_sensores.json
- analise/sugestoes_sensores.md

Uso (da raiz do repo): .venv/bin/python analise/sugerir_sensores.py
"""
import ast
import json
import re
import unicodedata
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import LineString, MultiLineString, Point
from shapely.ops import linemerge, nearest_points, substring, unary_union

RAIZ = Path(__file__).resolve().parent.parent
DP = RAIZ / "dados_processados"
UTM = 31982  # SIRGAS 2000 / UTM 22S
TRECHO_M = 1000
RAIO_PONTE_M = 300
DIST_SENSOR_MESMO_CURSO_M = 1200  # "~1 km" com folga
DIST_SENSOR_QUALQUER_M = 400
DIST_ENTRE_PONTOS_M = 800
N_URBANOS = 7

# Sensores que já estão na plataforma (lat, lon).
SENSORES_EXISTENTES = [
    ("Canal São Gonçalo — Porto", -31.782, -52.333),
    ("Arroio Pelotas — ponte da Av. Adolfo Fetter", -31.753, -52.287),
    ("Arroio Pelotas — foz no São Gonçalo", -31.77289, -52.2811),
    ("Canal do Pepino", -31.7728, -52.33127),
    ("Canal Dunas", -31.74835, -52.30227),
    ("Canal Santa Bárbara", -31.76118, -52.35514),
    ("Canal Santa Bárbara — saída da barragem", -31.7298, -52.3660),
    ("Arroio Fragata — entrada do bairro", -31.7263, -52.44043),
    ("Pontal da Barra — foz do São Gonçalo", -31.786, -52.228),
    ("Arroio Quilombo", -31.51514, -52.48869),
    ("Arroio Pelotas zona rural (DC-RS/ANA 88851000)", -31.5928, -52.4115),
    ("Eclusa do São Gonçalo (ANA 88690050)", -31.8111, -52.3892),
]

# Nomes diferentes para o mesmo curso d'água (GeoPelotas x OSM, grafias).
APELIDOS = {
    "Arroio Santa Bárbara": "Santa Bárbara",
    "Vala Juvenal F. da Silva": "Vala Juvenal F. Silva",
    "leolpoldo brod": "Leopoldo Brod - Pestano",
    "Canal São Gonçalo": "São Gonçalo",
}

# Canais cuja linha oficial passa ao lado do canal real (seção 1.1 da pesquisa): número menos firme.
LINHA_DESLOCADA = {
    "Vala Cond. Granada", "Drenagem Condomínio Granada", "Drenagem Tuiutu", "Leopoldo Brod - Pestano",
    "Canal residencial 25 de julho", "região 8", "Germani - Leste", "Germani - Oeste", "Canal Sanga Funda",
    "Ceval-Mauá", "Canal Verona 2", "Canal da Av. Francisco Caruccio",
}

# Histórico (seções 3.2 e 7 da pesquisa) por curso d'água: entra na nota e no motivo.
HISTORICO = {
    "Santa Bárbara": "bacia que o secretário de Defesa Civil chamou de causa mais frequente das enchentes (nov/2025); Vila Farroupilha retirada de barco em mai/2024",
    "Ceval-Mauá": "área da Ceval/Simões Lopes atingida com a Vila Farroupilha em mai/2024 (canal cheio com o São Gonçalo alto)",
    "Farroupilha": "Vila Farroupilha: 25 famílias retiradas de barco em 22–24/05/2024",
    "Dunas - Arroio Pelotas": "casas do Dunas atingidas no ciclone de 09–10/12/2025 e alagamentos no tornado de 12/02/2026",
    "Pepino": "transbordou em 1956, 1959 e 1997; casas desabaram na margem em jun/2026",
    "Arroio Pelotas": "subiu 3,1 m em 4 h em 16/08/2026 e a única estação parou de transmitir no meio da subida; a de 2025 foi levada pela água",
    "Arroio Fragata": "2009: caiu a ponte da BR-116; tempo de concentração de ~13 h",
    "Vila Peres": "polígono de 2024 em Três Vendas/Vila Peres alagado por chuva e drenagem, longe da lagoa",
    "Lindóia": "água em casas da Cohab Lindóia em ago/2025 e ago/2026",
    "Canal da casa de bombas Leste": "canal que chega à Casa de Bombas Leste: o nível aqui mostra se a bomba está dando conta "
                                     "(bombas paradas por falta de luz alagaram a cidade em 1990 e 1997)",
}

# Histórico por bairro, para cursos sem nome (seção 7.1 da pesquisa).
HISTORICO_BAIRRO = {
    "BALNEÁRIO DOS PRAZERES": "arroios transbordaram nos Prazeres, Dunas e Laranjal em out/2019",
}

# Pontos que a contagem de casas não acha: aviso antecipado (montante) e sub-bacia sem sensor.
# A coordenada é só a referência; o script põe o ponto em cima do curso (na ponte, se houver).
PONTOS_FIXOS = [
    {"id": "arroio-pelotas-br116", "curso": "Arroio Pelotas", "ref": (-31.6313, -52.3262), "prioridade": 1,
     "lugar": "ponte da BR-116",
     "motivo": "Montante do trecho urbano, entre a estação rural da DC-RS e a Av. Adolfo Fetter: deve dar horas de "
               "antecedência (inf.) para Vila Princesa e Santa Rita e redundância para a estação que parou de transmitir "
               "no meio da subida de 16/08/2026."},
    {"id": "fragata-passo-dos-carros", "curso": "Arroio Fragata", "ref": (-31.7139, -52.4767), "prioridade": 2,
     "lugar": "régua de Passo dos Carros (ANA 88750000)",
     "motivo": "Montante do Fragata (tempo de concentração de ~13 h; ponte da BR-116 caiu em 2009). Pôr telemetria na "
               "régua do SGB/ANA aproveita a série histórica para calibrar."},
    {"id": "corrientes-br116", "curso": "Arroio Corrientes", "ref": (-31.4801, -52.2128), "prioridade": 3,
     "lugar": "ponte da BR-116",
     "motivo": "Sub-bacia do Corrientes (297 km²) sem nenhum sensor; enxurradas desses arroios já cortaram a BR-116 "
               "(1998, Turuçu). Mostra quando a BR-116 e as estradas rurais da bacia podem ser cortadas."},
]


def normaliza(nome: str) -> str:
    return APELIDOS.get(nome, nome)


def slug(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def titulo(s):
    if not isinstance(s, str) or not s:
        return None
    t = s.title()
    return re.sub(r"\b(Da|De|Do|Das|Dos|E)\b", lambda m: m.group(1).lower(), t)


def nome_curso(n: str) -> str:
    if n.startswith("(sem nome"):
        tipo = {"stream": "Arroio", "drain": "Dreno", "ditch": "Vala", "canal": "Canal", "river": "Arroio"}
        return f"{tipo.get(n.split(': ')[1].rstrip(')'), 'Curso')} sem nome"
    if n.lower().startswith(("arroio", "canal", "vala", "drenagem", "sanga", "são gonçalo")):
        return n if not n.startswith("São Gonçalo") else "Canal São Gonçalo"
    return f"Canal {n}"


def casas_bombas() -> list:
    """Lê CASAS_BOMBAS de plataforma/app/camadas.py sem importar o pacote (que puxa a config da API)."""
    arv = ast.parse((RAIZ / "plataforma/app/camadas.py").read_text())
    for no in arv.body:
        if isinstance(no, ast.Assign) and any(getattr(t, "id", None) == "CASAS_BOMBAS" for t in no.targets):
            return ast.literal_eval(no.value)
    return []


def ponto_utm(lat, lon):
    return gpd.GeoSeries([Point(lon, lat)], crs=4326).to_crs(UTM).iloc[0]


def carrega():
    cursos = gpd.read_file(DP / "arroios.gpkg", layer="cursos_dagua").to_crs(UTM)
    cursos["curso"] = cursos.nome.map(normaliza)
    sub = gpd.read_file(DP / "arroios.gpkg", layer="subbacias").to_crs(UTM)[["subbacia", "geometry"]]
    micro = gpd.read_file(DP / "pelotas.gpkg", layer="microrregioes").to_crs(UTM)[["nomemicro", "geometry"]]
    micro["geometry"] = micro.geometry.force_2d()

    e = pd.read_parquet(DP / "enderecos.parquet", columns=["COD_UNICO_", "COD_ESPECI", "LATITUDE", "LONGITUDE",
                                                         "alagado_2024", "risco_2024", "nomemicro"])
    x = pd.read_parquet(DP / "exposicao_arroios.parquet")
    d = e[e.COD_ESPECI == "Domicílio particular"].drop_duplicates("COD_UNICO_").merge(x, on="COD_UNICO_")
    d = d[d.curso_dagua_proximo.notna() & d.altura_sobre_leito_m.notna()].copy()
    d["curso"] = d.curso_dagua_proximo.map(normaliza)
    dom = gpd.GeoDataFrame(d, geometry=gpd.points_from_xy(d.LONGITUDE, d.LATITUDE), crs=4326).to_crs(UTM)

    # escolas e saúde: herdam leito e curso do endereço do CNEFE mais próximo (até 60 m)
    eq = gpd.read_file(DP / "pelotas.gpkg", layer="equipamentos").to_crs(UTM)[["tipo", "altitude_m", "geometry"]]
    ex = e[["COD_UNICO_", "LATITUDE", "LONGITUDE"]].drop_duplicates("COD_UNICO_").merge(x, on="COD_UNICO_")
    ex = ex[ex.curso_dagua_proximo.notna()]
    gex = gpd.GeoDataFrame(ex[["curso_dagua_proximo", "z_leito_m"]],
                           geometry=gpd.points_from_xy(ex.LONGITUDE, ex.LATITUDE), crs=4326).to_crs(UTM)
    eq = gpd.sjoin_nearest(eq, gex, how="inner", max_distance=60)
    eq = eq[~eq.index.duplicated()].drop(columns="index_right")
    eq["altura_sobre_leito_m"] = eq.altitude_m - eq.z_leito_m
    eq["curso"] = eq.curso_dagua_proximo.map(normaliza)
    return cursos, sub, micro, dom, gpd.GeoDataFrame(eq, crs=UTM)


def partes(geom):
    g = linemerge(geom) if isinstance(geom, MultiLineString) else geom
    return list(g.geoms) if hasattr(g, "geoms") else [g]


def trechos(cursos) -> gpd.GeoDataFrame:
    """Corta cada curso (juntando as linhas com o mesmo nome) em pedaços de ~1 km."""
    linhas = []
    for curso, grp in cursos.groupby("curso"):
        for k, parte in enumerate(partes(unary_union(list(grp.geometry)))):
            L = parte.length
            n = max(1, int(round(L / TRECHO_M)))
            for i in range(n):
                seg = substring(parte, i * L / n, (i + 1) * L / n)
                if isinstance(seg, LineString) and seg.length > 0:
                    linhas.append({"curso": curso, "parte": k, "ordem": i, "km_trecho": seg.length / 1000,
                                   "geometry": seg})
    t = gpd.GeoDataFrame(linhas, crs=UTM)
    t["trecho_id"] = np.arange(len(t))
    return t


def atribui(pts, tre) -> pd.Series:
    """Trecho mais próximo do mesmo curso para cada ponto."""
    out = pd.Series(-1, index=pts.index)
    for curso, grp in pts.groupby("curso"):
        alvo = tre[tre.curso == curso]
        if alvo.empty:
            continue
        j = gpd.sjoin_nearest(grp[["geometry"]], alvo[["trecho_id", "geometry"]], how="left")
        j = j[~j.index.duplicated()]
        out.loc[j.index] = j.trecho_id.values
    return out


def travessias(cursos) -> gpd.GeoDataFrame:
    """Pontos onde uma rua ou rodovia cruza um curso d'água (pontes e bueiros)."""
    ruas = gpd.read_file(DP / "osm_ruas_cidade.geojson")[["nome", "geometry"]]
    vias = gpd.read_file(DP / "osm_vias.geojson")
    vias["nome"] = vias.nome.fillna(vias.ref)
    vias.loc[vias.ref.notna() & vias.ref.str.startswith("BR"), "nome"] = vias.ref.str.split(";").str[0]
    r = pd.concat([ruas, vias[["nome", "geometry"]]], ignore_index=True)
    r = gpd.GeoDataFrame(r, crs=4326).to_crs(UTM).explode(index_parts=False)
    j = gpd.sjoin(r, cursos[["curso", "geometry"]], predicate="intersects")
    pts = []
    for _, row in j.iterrows():
        inter = row.geometry.intersection(cursos.geometry.loc[row.index_right])
        for p in getattr(inter, "geoms", [inter]):
            if isinstance(p, Point):
                pts.append({"curso": row.curso, "via": row.nome, "geometry": p})
    return gpd.GeoDataFrame(pts, crs=UTM)


def ponto_no_curso(alvo: Point, curso: str, cursos, trav):
    """Leva o ponto para a linha do curso; prefere uma travessia de rua a até 300 m."""
    linhas = cursos[cursos.curso == curso].union_all()
    no_leito = nearest_points(linhas, alvo)[0]
    tv = trav[trav.curso == curso]
    via = None
    if len(tv):
        dist = tv.distance(no_leito)
        i = dist.idxmin()
        com_nome = dist[tv.via.notna()]
        if len(com_nome) and com_nome.min() <= dist.loc[i] + 150:
            i = com_nome.idxmin()
        if dist.loc[i] <= RAIO_PONTE_M:
            via = tv.loc[i, "via"] if isinstance(tv.loc[i, "via"], str) else ""
            no_leito = nearest_points(linhas, tv.loc[i, "geometry"])[0]  # garante que fica na linha
    return no_leito, via


def sensores_existentes(cursos, sub):
    s = gpd.GeoDataFrame({"nome": [a for a, _, _ in SENSORES_EXISTENTES]},
                         geometry=gpd.points_from_xy([c for _, _, c in SENSORES_EXISTENTES],
                                                     [b for _, b, _ in SENSORES_EXISTENTES]), crs=4326).to_crs(UTM)
    j = gpd.sjoin_nearest(s, cursos[["curso", "geometry"]], how="left", max_distance=300, distance_col="d")
    j = j[~j.index.duplicated()]
    s["curso"] = j.curso
    s["subbacia"] = gpd.sjoin(s[["geometry"]], sub, how="left", predicate="within").subbacia
    return s


def perto_de_sensor(p: Point, curso: str, sens) -> str | None:
    d = sens.distance(p)
    mesmo = sens.curso == curso
    hit = sens[(mesmo & (d < DIST_SENSOR_MESMO_CURSO_M)) | (d < DIST_SENSOR_QUALQUER_M)]
    return None if hit.empty else hit.nome.iloc[0]


def bairro_de(p: Point, micro, fallback=None):
    m = micro[micro.contains(p) & (micro.nomemicro != "VAZIO URBANO")]
    if len(m):
        return titulo(m.nomemicro.iloc[0])
    return titulo(fallback) if fallback else "Zona rural"


def subbacia_de(p: Point, sub):
    m = sub[sub.contains(p)]
    return m.subbacia.iloc[0] if len(m) else None


def moda(s):
    s = s.dropna()
    return s.mode().iat[0] if len(s) else None


def main():
    cursos, sub, micro, dom, eq = carrega()
    tre = trechos(cursos)
    dom["trecho_id"] = atribui(dom, tre)
    eq["trecho_id"] = atribui(eq, tre)
    trav = travessias(cursos)
    sens = sensores_existentes(cursos, sub)
    bombas = casas_bombas()
    gb = gpd.GeoDataFrame(bombas, geometry=gpd.points_from_xy([b["lon"] for b in bombas], [b["lat"] for b in bombas]),
                          crs=4326).to_crs(UTM)

    dom["b1"] = dom.altura_sobre_leito_m <= 1
    dom["b2"] = dom.altura_sobre_leito_m <= 2
    dom["al2"] = dom.b2 & dom.alagado_2024
    dom["fora1"] = dom.b1 & ~dom.risco_2024 & ~dom.alagado_2024
    eq["eq2"] = eq.altura_sobre_leito_m <= 2
    eq["eq1"] = eq.altura_sobre_leito_m <= 1

    # ---------- 1. resumo por curso d'água ----------
    por_curso = dom.groupby("curso").agg(
        domicilios=("COD_UNICO_", "size"), ate_1m=("b1", "sum"), ate_2m=("b2", "sum"),
        alagados_2024_ate_2m=("al2", "sum"), fora_risco_ate_1m=("fora1", "sum"),
        subbacia=("subbacia", moda))
    por_curso = por_curso.join(eq.groupby("curso").agg(escolas_saude_ate_2m=("eq2", "sum")), how="left").fillna(
        {"escolas_saude_ate_2m": 0})
    por_curso = por_curso.sort_values("ate_1m", ascending=False)
    print("Domicílios por curso d'água mais próximo (top 20):")
    print(por_curso.head(20).to_string())

    # ---------- 2. resumo por trecho de ~1 km ----------
    baixos = dom[dom.b2]
    agg = baixos.groupby("trecho_id").agg(
        casas_ate_1m=("b1", "sum"), casas_ate_2m=("b2", "sum"), alagados_2024=("al2", "sum"),
        fora_risco_ate_1m=("fora1", "sum"), subbacia=("subbacia", moda), bairro_moda=("nomemicro", moda))
    agg = agg.join(eq[eq.eq2].groupby("trecho_id").size().rename("escolas_saude_ate_2m"), how="left")
    agg["escolas_saude_ate_2m"] = agg.escolas_saude_ate_2m.fillna(0).astype(int)
    t = tre.set_index("trecho_id").join(agg, how="inner")
    t = t[t.casas_ate_1m > 0].copy()

    # centro das casas baixas do trecho (≤1 m), para pôr o ponto em cima delas
    cen = dom[dom.b1].groupby("trecho_id").geometry.apply(lambda g: Point(g.x.median(), g.y.median()))
    t["alvo"] = cen.reindex(t.index)

    sub_com_sensor = set(sens.subbacia.dropna())
    # casas dentro do mapa de risco de 2024 contam metade: já estão sob o aviso da cheia da lagoa
    nota = (t.fora_risco_ate_1m + 0.5 * (t.casas_ate_1m - t.fora_risco_ate_1m)
            + 0.3 * (t.casas_ate_2m - t.casas_ate_1m) + 0.3 * t.alagados_2024 + 30 * t.escolas_saude_ate_2m)
    t["historico"] = [HISTORICO.get(c) or HISTORICO_BAIRRO.get(b) for c, b in zip(t.curso, t.bairro_moda)]
    nota *= np.where(t.historico.notna(), 1.25, 1.0)
    nota *= np.where(t.curso.str.contains("casa de bombas", case=False), 1.15, 1.0)
    nota *= np.where(~t.subbacia.isin(sub_com_sensor), 1.2, 1.0)
    nota *= np.where(t.curso.isin(LINHA_DESLOCADA), 0.85, 1.0)
    t["nota"] = nota
    print(t.sort_values("nota", ascending=False)[["curso", "bairro_moda", "casas_ate_1m", "fora_risco_ate_1m", "escolas_saude_ate_2m", "nota"]].head(14).round(0).to_string())

    escolhidos = []
    descartes = []
    reserva = []
    for tid, row in t.sort_values("nota", ascending=False).iterrows():
        if len(escolhidos) >= N_URBANOS:
            if len(reserva) < 4 and row.curso not in {e["curso"] for e in escolhidos} | {r["curso"] for r in reserva}:
                reserva.append({"curso": row.curso, "bairro": titulo(row.bairro_moda), "casas_ate_1m": int(row.casas_ate_1m),
                                "fora": int(row.fora_risco_ate_1m), "alagados": int(row.alagados_2024)})
            continue
        p, via = ponto_no_curso(row.alvo, row.curso, cursos, trav)
        viz = perto_de_sensor(p, row.curso, sens)
        if viz:
            descartes.append((row.curso, int(row.casas_ate_1m), viz))
            continue
        if any(e["curso"] == row.curso and e["geom"].distance(p) < 1500 for e in escolhidos):
            continue
        if sum(e["curso"] == row.curso for e in escolhidos) >= 2:
            continue
        if sum(e["subbacia"] == row.subbacia for e in escolhidos) >= 3:
            continue
        if any(e["geom"].distance(p) < DIST_ENTRE_PONTOS_M for e in escolhidos):
            continue
        escolhidos.append({"trecho_id": tid, "curso": row.curso, "geom": p, "via": via, "subbacia": row.subbacia,
                           "row": row, "fixo": None})

    print("\nTrechos fortes descartados por já ter sensor perto no mesmo curso:")
    for c, n, s in descartes[:10]:
        print(f"  {c}: {n} casas até 1 m — perto de '{s}'")

    # ---------- 3. pontos fixos (montante e sub-bacia sem sensor) ----------
    for f in PONTOS_FIXOS:
        alvo = ponto_utm(*f["ref"])
        p, via = ponto_no_curso(alvo, f["curso"], cursos, trav)
        viz = perto_de_sensor(p, f["curso"], sens)
        if viz:
            print(f"ponto fixo {f['id']} descartado: perto de {viz}")
            continue
        # o trecho que o ponto representa: o trecho do curso em que ele cai
        alvo_t = tre[tre.curso == f["curso"]]
        tid = alvo_t.geometry.distance(p).idxmin()
        tid = alvo_t.loc[tid, "trecho_id"]
        row = t.loc[tid] if tid in t.index else None
        escolhidos.append({"trecho_id": tid, "curso": f["curso"], "geom": p, "via": via,
                           "subbacia": subbacia_de(p, sub), "row": row, "fixo": f})

    # ---------- 4. prioridade, nome e motivo ----------
    urb = [e for e in escolhidos if e["fixo"] is None]
    for i, e in enumerate(urb):
        e["prioridade"] = 1 if i < 3 else (2 if i < 5 else 3)
    for e in escolhidos:
        if e["fixo"]:
            e["prioridade"] = e["fixo"]["prioridade"]

    saida = []
    usados = set()
    for e in escolhidos:
        p = e["geom"]
        ll = gpd.GeoSeries([p], crs=UTM).to_crs(4326).iloc[0]
        row = e["row"]
        bairro = bairro_de(p, micro, None if row is None else row.bairro_moda)
        sb = e["subbacia"] or subbacia_de(p, sub)
        cur = nome_curso(e["curso"])
        if e["fixo"]:
            lugar = e["fixo"]["lugar"]
        elif e["via"] == "":
            lugar = f"{bairro}, cruzamento de rua"
        elif e["via"]:
            lugar = f"{bairro}, ponte da {e['via']}" if e["via"].startswith("BR") else f"{bairro}, cruzamento com a {e['via']}"
        else:
            lugar = bairro
        c1 = 0 if row is None else int(row.casas_ate_1m)
        c2 = 0 if row is None else int(row.casas_ate_2m)
        al = 0 if row is None else int(row.alagados_2024)
        esc = 0 if row is None else int(row.escolas_saude_ate_2m)
        fora = 0 if row is None else int(row.fora_risco_ate_1m)
        if e["fixo"]:
            motivo = e["fixo"]["motivo"]
        else:
            partes_m = [f"{c1} domicílios até 1 m acima do leito neste trecho de ~1 km"
                        + (f", {fora} deles fora do mapa de risco de 2024 e sem alagamento registrado" if fora else "")
                        + (f"; {al} alagaram em 2024" if al else "")
                        + (f"; {esc} {'escola ou unidade de saúde' if esc == 1 else 'escolas ou unidades de saúde'} a até 2 m"
                           if esc else "") + "."]
            if isinstance(row.historico, str):
                partes_m.append(row.historico[0].upper() + row.historico[1:] + ".")
            if sb not in sub_com_sensor:
                partes_m.append("Sub-bacia sem nenhum sensor de nível.")
            elif not any(sens.curso == e["curso"]):
                partes_m.append("Curso sem sensor.")
            db = gb.distance(p)
            if len(db) and db.min() < 800:
                partes_m.append(f"A {int(db.min())} m da {bombas[int(db.idxmin())]['nome']}: medir também o poço.")
            if e["curso"] in LINHA_DESLOCADA:
                partes_m.append("Linha oficial do canal desalinhada do relevo: conferir em campo.")
            motivo = " ".join(partes_m)
        base = slug(e["curso"].replace("(sem nome: ", "").rstrip(")") + " " + (bairro or ""))
        sid = e["fixo"]["id"] if e["fixo"] else base[:40].strip("-")
        k = 2
        while sid in usados:
            sid = f"{base[:37]}-{k}"
            k += 1
        usados.add(sid)
        saida.append({
            "id": sid, "nome": f"{cur} — {lugar}",
            "lat": round(ll.y, 5), "lon": round(ll.x, 5),
            "curso_dagua": cur, "subbacia": sb, "bairro": bairro, "prioridade": int(e["prioridade"]),
            "casas_ate_1m": c1, "casas_ate_2m": c2, "alagados_2024": al, "motivo": motivo,
        })
    saida.sort(key=lambda s: (s["prioridade"], -s["casas_ate_1m"]))
    (RAIZ / "plataforma/sugestoes_sensores.json").write_text(json.dumps(saida, ensure_ascii=False, indent=2) + "\n")

    # conferência: o ponto está na linha do curso?
    for s in saida:
        p = ponto_utm(s["lat"], s["lon"])
        d = cursos[cursos.curso.map(nome_curso) == s["curso_dagua"]].distance(p).min()
        assert d < 2, (s["id"], d)

    # sub-bacias sem sensor que ficaram sem ponto: onde uma BR cruza o arroio principal
    extra = {}
    for b in set(sub.subbacia) - sub_com_sensor - {s["subbacia"] for s in saida}:
        poly = sub[sub.subbacia == b].geometry.iloc[0]
        tv = trav[trav.within(poly) & trav.via.fillna("").str.startswith("BR") & trav.curso.str.startswith("Arroio")]
        if len(tv):
            r = tv.iloc[0]
            ll = gpd.GeoSeries([r.geometry], crs=UTM).to_crs(4326).iloc[0]
            extra[b] = f"{r.via} sobre o {r.curso} ({ll.y:.5f} / {ll.x:.5f})".replace(".", ",").replace("BR-", "BR-")
    escreve_md(saida, por_curso, reserva, sub_com_sensor, extra)
    print(json.dumps(saida, ensure_ascii=False, indent=1))


def escreve_md(saida, por_curso, reserva, sub_com_sensor, extra):
    fmt = lambda v: f"{v:.5f}".replace(".", ",")
    linhas = [
        "# Onde mais faltam medidores de nível (canais e arroios de Pelotas)",
        "",
        "> Gerado por [`sugerir_sensores.py`](sugerir_sensores.py). Os pontos também estão em "
        "[`plataforma/sugestoes_sensores.json`](../plataforma/sugestoes_sensores.json). Só contagens agregadas.",
        "",
        "## Pontos sugeridos",
        "",
        "| # | Ponto | Coordenada | Prioridade | Casas até 1 m | Até 2 m | Alagadas em 2024 | Motivo |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for i, s in enumerate(saida, 1):
        linhas.append(f"| {i} | **{s['nome']}** | {fmt(s['lat'])} / {fmt(s['lon'])} | {s['prioridade']} | "
                      f"{s['casas_ate_1m']} | {s['casas_ate_2m']} | {s['alagados_2024']} | {s['motivo']} |")
    linhas += [
        "",
        "Casas = domicílios particulares do CNEFE cujo curso d'água mais próximo é esse e que caem no trecho de ~1 km "
        "onde está o ponto. Alagadas em 2024 = domicílios até 2 m acima do leito, no trecho, dentro das manchas de 2024. "
        "Nos pontos de montante e de sub-bacia rural o valor é baixo ou zero de propósito: eles servem para avisar antes, "
        "não para contar casas.",
        "",
        "## Critério",
        "",
        "Cada endereço foi projetado no trecho de ~1 km mais próximo do seu curso d'água (o mesmo usado em "
        "`exposicao_arroios.py`). A nota de cada trecho soma os domicílios até 1 m acima do leito, 0,3 × os de 1 a 2 m, "
        "0,3 × os que alagaram em 2024 e 30 por escola ou unidade de saúde até 2 m. As casas até 1 m que já estão dentro "
        "do mapa de risco de 2024 contam metade, porque já ficam sob o aviso da cheia da lagoa: o foco é o risco escondido "
        "(seção 1.1). A nota é multiplicada por 1,25 se o curso ou o bairro aparece nos casos reais (seções 3.2 e 7 da "
        "pesquisa), por 1,15 se o canal chega a uma casa de bombas, por 1,2 se a sub-bacia não tem sensor e por 0,85 se a linha "
        "oficial do canal passa ao lado do canal real (seção 1.1). Ficam de fora os trechos a menos de 1 km de um sensor "
        "que já temos no mesmo curso (usamos 1,2 km de folga; ou a 400 m de qualquer sensor), e os pontos ficam a pelo menos "
        "800 m um do outro "
        f"(1,5 km no mesmo curso, no máximo 2 por curso e 3 por sub-bacia). Os {N_URBANOS} melhores viram pontos urbanos (prioridade 1 "
        "para os 3 primeiros). Somam-se pontos de **aviso antecipado** a montante e de **sub-bacia sem nenhum sensor**, "
        "que a contagem de casas não acha. O ponto final fica em cima da linha do curso, numa travessia de rua ou ponte "
        "a até 300 m quando existe (mais fácil de instalar e de manter, seção 5.6).",
        "",
        "**Próximos da fila** (ficaram de fora só pelo limite de pontos): "
        + "; ".join(f"{nome_curso(r['curso'])} ({r['bairro']}, {r['casas_ate_1m']} casas até 1 m, {r['fora']} fora do risco, "
                    f"{r['alagados']} alagadas em 2024)" for r in reserva) + ".",
        "",
        "## Domicílios por curso d'água (os 15 com mais casas até 1 m)",
        "",
        "| Curso d'água | Sub-bacia | Domicílios até 1 m | Até 2 m | Alagados em 2024 (até 2 m) | Até 1 m fora do risco e não alagados | Escolas/saúde até 2 m |",
        "|---|---|---|---|---|---|---|",
    ]
    for c, r in por_curso.head(15).iterrows():
        nc = "Arroios sem nome (vários, somados)" if c.startswith("(sem nome") else nome_curso(c)
        linhas.append(f"| {nc} | {r.subbacia} | {int(r.ate_1m)} | {int(r.ate_2m)} | "
                      f"{int(r.alagados_2024_ate_2m)} | {int(r.fora_risco_ate_1m)} | {int(r.escolas_saude_ate_2m)} |")
    sem = sorted(set(gpd.read_file(DP / "arroios.gpkg", layer="subbacias").subbacia) - sub_com_sensor)
    cobertas = {s["subbacia"] for s in saida}
    linhas += [
        "",
        f"Sub-bacias oficiais sem nenhum sensor da plataforma: {', '.join(sem)}. "
        + " ".join(f"A {b} continua sem ponto sugerido{(': a ponte da ' + extra[b]) if b in extra else ''}."
                   for b in sem if b not in cobertas),
        "",
        "## Cuidados",
        "",
        "- **MDT de 2015** (LIDAR 50 cm): aterros, obras e canais posteriores não aparecem.",
        "- **Distância em linha reta** até o curso mais próximo, não o caminho real da água (não é um HAND completo). "
        "A altura sobre o leito diz quem fica embaixo d'água *se* o canal subir, não a chance de subir.",
        "- Nos canais largos e com água (Arroio Pelotas, Santa Bárbara) o LIDAR mede a lâmina d'água de 2015, não o fundo.",
        "- Algumas linhas oficiais passam ao lado do canal real (Granada, Ceval–Mauá, região 8, Sanga Funda, Verona 2 etc.): "
        "nesses trechos os números são os menos firmes e o ponto precisa ser conferido em campo.",
        "- Casas = endereços de domicílio particular do CNEFE (Censo 2022), não pessoas; as coordenadas do CNEFE "
        "têm erro de alguns metros.",
        "- Escolas e saúde herdam a cota do leito do endereço do CNEFE mais próximo (até 60 m).",
        "- O trecho de ~1 km é uma divisão geométrica da linha, não a área de contribuição do ponto.",
        "- Só 2 das 8 casas de bombas do SANEP têm coordenada, e as duas já ficam a menos de 1 km de sensores da plataforma "
        "(Anglo: Porto e Pepino; a sem nome: saída da barragem do Santa Bárbara). "
        "O nível do poço e a energia das outras 6 (Castilho, Doquinhas, Farroupilha, Leste, Olvebra, Pontal da Barra) "
        "continuam sendo prioridade, mas dependem da localização do SANEP.",
        "- Travessias de rua vêm do OpenStreetMap: confirmar em campo se é ponte, bueiro ou galeria e se o órgão dono "
        "(Prefeitura, SANEP, DNIT) autoriza a instalação.",
        "- Captação da ETA Moreira (Arroio Moreira, parou no ciclone de dez/2025): vale um sensor, mas não temos a "
        "coordenada da captação nos dados.",
    ]
    (RAIZ / "analise/sugestoes_sensores.md").write_text("\n".join(linhas) + "\n")


if __name__ == "__main__":
    main()
