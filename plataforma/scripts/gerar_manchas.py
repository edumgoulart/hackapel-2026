"""Pré-calcula, com o LIDAR do kit (MDT 50 cm, 2015), a mancha que cada sensor alaga em cada nível.

A API só consulta o resultado (nada de raster na hora do pedido), então o mapa não trava.

Dois modelos, conforme o que o sensor mede:

- canal / arroio: a entrada é quanto a água subiu acima do normal do sensor (mediana de 7 dias), o que
  dispensa saber o zero de cada sensor. O "fundo" do LIDAR de 2015 é o ponto mais baixo do canal, que
  nos canais com água é a própria lâmina normal. Supomos a mesma subida ao longo do trecho do sensor.
  Alaga a célula cuja altura acima do fundo do canal mais próximo (HAND aproximado, até 500 m do canal)
  é menor que a subida, ligada ao canal. Abaixo de 30 cm não conta para a cota (erro vertical do LIDAR).
  Cada trecho de canal é do sensor mais próximo na mesma sub-bacia (até 5 km).
- lagoa (São Gonçalo, Pontal, Eclusa): o nível é a régua, tomada como altitude do MDT (o ajuste com a
  cheia de 2024 indica o mesmo zero; confirmar com a Defesa Civil). Alaga o terreno abaixo do nível,
  ligado à água, fora das áreas "Dentro do Dique" do Decreto 7.072/2025 (supondo o dique de pé).
  Cada ponto é do sensor de lagoa mais próximo.

Para cada sensor e nível (de 10 em 10 cm) grava a mancha (GeoJSON simplificado) e quantos domicílios
(CNEFE), escolas e unidades de saúde ficam dentro. Saída: plataforma/dados/manchas.sqlite.

Uso: .venv/bin/python plataforma/scripts/gerar_manchas.py            (todos os sensores do banco)
Rodar de novo quando entrar sensor novo ou mudar a posição de um.
"""
import json
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
import shapely
from rasterio import features
from rasterio.enums import Resampling
from rasterio.transform import rowcol
from rasterio.windows import Window
from scipy import ndimage
from shapely.geometry import shape

RAIZ = Path(__file__).resolve().parents[2]
DADOS = RAIZ / "dados_processados"
MDT = RAIZ / "HackaPel 2026 - Material de Apoio" / "MDT - Modelo Digital de Terreno" / "mdt_50cm_2015_mosaico32bts.tif"
BANCO = RAIZ / "plataforma" / "dados" / "plataforma.db"
SAIDA = RAIZ / "plataforma" / "dados" / "manchas.sqlite"

RES = 5.0                 # m por célula
MAX_DIST_CANAL = 500      # m: além disso a casa não é "do canal"
MAX_TRECHO = 5000         # m: trecho de canal que um sensor representa
NIVEIS_CANAL = np.round(np.arange(0.1, 3.01, 0.1), 2)
NIVEIS_LAGOA = np.round(np.arange(0.5, 4.01, 0.1), 2)
MIN_CASAS_PERIGO = 10     # nível em que a água "começa a pegar em casas"
NIVEL_MIN_COTA = {"canal": 0.3, "lagoa": 0.5}  # abaixo disso é ruído do LIDAR (canal) ou o nível de sempre (lagoa)
TIPOS_CANAL = {"canal", "arroio", "casa_bombas"}


def log(*a):
    print(f"[{time.strftime('%H:%M:%S')}]", *a, file=sys.stderr, flush=True)


def ler_mdt():
    with rasterio.open(MDT) as r:
        f = RES / r.res[0]
        h, w = int(r.height / f), int(r.width / f)
        z = r.read(1, out_shape=(h, w), resampling=Resampling.average).astype("float32")
        t = r.transform * r.transform.scale(r.width / w, r.height / h)
        crs = r.crs
    z[(z > 1e30) | (z < -50)] = np.nan
    return z, t, crs


def rasterizar(geoms, forma, t, valor=1, todas=True, dtype="uint8"):
    geoms = [(g, valor) for g in geoms if g is not None and not g.is_empty]
    if not geoms:
        return np.zeros(forma, dtype)
    return features.rasterize(geoms, out_shape=forma, transform=t, all_touched=todas, dtype=dtype)


def sensores(crs):
    c = sqlite3.connect(BANCO)
    c.row_factory = sqlite3.Row
    s = pd.DataFrame([dict(r) for r in c.execute("SELECT id, nome, tipo, lat, lon, subbacia FROM sensores WHERE ativo=1")])
    c.close()
    s = s[~s.id.str.startswith("replay")]
    return gpd.GeoDataFrame(s, geometry=gpd.points_from_xy(s.lon, s.lat), crs=4326).to_crs(crs)


def domicilios(crs):
    e = gpd.read_file(DADOS / "pelotas.gpkg", layer="enderecos_cnefe", columns=["COD_UNICO_", "COD_ESPECI", "LATITUDE", "LONGITUDE"],
                      ignore_geometry=True)
    e = e[e.COD_ESPECI.isin(["Domicílio particular", "1"])]
    return gpd.GeoDataFrame(geometry=gpd.points_from_xy(e.LONGITUDE.astype(float), e.LATITUDE.astype(float)), crs=4326).to_crs(crs)


def equipamentos(crs):
    q = gpd.read_file(DADOS / "pelotas.gpkg", layer="equipamentos").to_crs(crs)
    q["grupo"] = np.where(q.tipo.str.startswith("Escola"), "escolas", "saude")
    return q


def indices(gdf, t, forma):
    lin, col = rowcol(t, gdf.geometry.x.values, gdf.geometry.y.values)
    lin, col = np.asarray(lin), np.asarray(col)
    ok = (lin >= 0) & (lin < forma[0]) & (col >= 0) & (col < forma[1])
    return lin[ok], col[ok], ok


def poligono(m, t, janela):
    """Máscara (recortada na janela) -> polígono liso em lon/lat."""
    (l0, l1), (c0, c1) = janela
    sub = m[l0:l1, c0:c1]
    if not sub.any():
        return None
    tj = rasterio.windows.transform(Window(c0, l0, c1 - c0, l1 - l0), t)
    partes = [shape(g) for g, v in features.shapes(sub.astype("uint8"), mask=sub, transform=tj, connectivity=8) if v == 1]
    g = shapely.union_all(partes)
    # tira o serrilhado das células (o mapa não pode ficar quadriculado) e as migalhas
    g = g.buffer(RES * 0.9, quad_segs=3).buffer(-RES * 0.9, quad_segs=3).simplify(RES * 0.6)
    g = shapely.union_all([p for p in getattr(g, "geoms", [g]) if p.area >= 8 * RES * RES])
    return None if g.is_empty else g


def janela_de(zona):
    l, c = np.where(zona)
    if l.size == 0:
        return None
    return (max(l.min() - 2, 0), l.max() + 3), (max(c.min() - 2, 0), c.max() + 3)


def main():
    t0 = time.time()
    z, t, crs = ler_mdt()
    forma = z.shape
    valido = ~np.isnan(z)
    log(f"MDT a {RES:.0f} m: {forma[1]}x{forma[0]} células")

    agua = gpd.read_file(DADOS / "osm_agua.geojson").to_crs(crs)
    agua_m = rasterizar(agua.geometry, forma, t, todas=False).astype(bool)
    grande = agua[agua.area_km2 >= 1]  # São Gonçalo, Lagoa dos Patos, Lagoa Pequena etc.
    sementes = rasterizar(grande.geometry, forma, t, todas=True).astype(bool)

    cursos = gpd.read_file(DADOS / "arroios.gpkg", layer="cursos_dagua").to_crs(crs)
    canal = rasterizar(cursos.geometry, forma, t).astype(bool) & valido
    sub = gpd.read_file(DADOS / "arroios.gpkg", layer="subbacias").to_crs(crs)
    sub_id = features.rasterize([(g, i + 1) for i, g in enumerate(sub.geometry)], out_shape=forma, transform=t, dtype="int16")
    nome_sub = {i + 1: n for i, n in enumerate(sub.subbacia)}

    dique = gpd.read_file(DADOS / "pelotas.gpkg", layer="cotas_decreto_7072").to_crs(crs)
    dentro_dique = rasterizar(dique[dique.local_dique == "Dentro do Dique"].geometry, forma, t, todas=False).astype(bool)

    S = sensores(crs)
    li, co, ok = indices(S, t, forma)
    S = S[ok].copy()
    S["lin"], S["col"] = li, co
    S["modelo"] = np.where(S.tipo == "lagoa", "lagoa", np.where(S.tipo.isin(TIPOS_CANAL), "canal", None))
    log("sensores no MDT:", ", ".join(f"{r.id}({r.modelo})" for r in S.itertuples()))

    # ---------- canal: fundo, HAND aproximado e trecho de cada sensor ----------
    fundo = ndimage.minimum_filter(np.where(valido, z, np.inf), size=5)  # ponto mais baixo a ~10 m (piso conservador)
    dist, (il, ic) = ndimage.distance_transform_edt(~canal, sampling=RES, return_indices=True)
    hand = (z - fundo[il, ic]).astype("float32")
    perto = valido & (dist <= MAX_DIST_CANAL) & ~agua_m
    del fundo
    log("HAND pronto")

    cl, cc = np.where(canal)
    dono_canal = np.full(cl.size, -1, "int32")
    melhor = np.full(cl.size, np.inf)
    sc = S[S.modelo == "canal"].reset_index(drop=True)
    sub_canal = sub_id[cl, cc]
    for k, r in sc.iterrows():
        alvo = [i for i, n in nome_sub.items() if n == r.subbacia] or [sub_id[r.lin, r.col]]
        d = np.hypot(cl - r.lin, cc - r.col) * RES
        pega = np.isin(sub_canal, alvo) & (d <= MAX_TRECHO) & (d < melhor)
        dono_canal[pega], melhor[pega] = k, d[pega]
    mapa_dono = np.full(forma, -1, "int32")
    mapa_dono[cl, cc] = dono_canal
    zona_canal = np.where(perto, mapa_dono[il, ic], -1)
    del dist, il, ic, mapa_dono
    log("trechos:", {r.id: int((zona_canal == k).sum()) for k, r in sc.iterrows()})

    # ---------- lagoa: cada célula do sensor de lagoa mais próximo ----------
    sl = S[S.modelo == "lagoa"].reset_index(drop=True)
    zona_lagoa = np.full(forma, -1, "int32")
    if len(sl):
        marc = np.zeros(forma, "int32")
        for k, r in sl.iterrows():
            marc[r.lin, r.col] = k + 1
        _, (jl, jc) = ndimage.distance_transform_edt(marc == 0, return_indices=True)
        zona_lagoa = np.where(valido & ~agua_m & ~dentro_dique, marc[jl, jc] - 1, -1)
        del jl, jc, marc

    # ---------- o que fica dentro: domicílios e equipamentos ----------
    D = domicilios(crs)
    dl, dc, _ = indices(D, t, forma)
    Q = equipamentos(crs)
    ql, qc, okq = indices(Q, t, forma)
    qgrupo = Q.grupo.values[okq]
    log(f"{dl.size} domicílios e {ql.size} escolas/saúde no MDT")

    estrut = np.ones((3, 3), bool)
    saida = []

    def registrar(sid, nivel, m, janela):
        g = poligono(m, t, janela)
        casas = int(m[dl, dc].sum())
        eq = m[ql, qc]
        geo = None
        if g is not None:
            g4326 = gpd.GeoSeries([g], crs=crs).to_crs(4326).iloc[0]
            geo = json.dumps(shapely.geometry.mapping(shapely.set_precision(g4326, 1e-5)), separators=(",", ":"))
        saida.append((sid, int(round(nivel * 100)), casas, int((eq & (qgrupo == "escolas")).sum()),
                      int((eq & (qgrupo == "saude")).sum()), round(float(m.sum()) * RES * RES / 1e6, 4), geo))

    # canal: o que está abaixo do nível e ligado a um canal
    janelas = {k: janela_de(zona_canal == k) for k in range(len(sc))}
    for h in NIVEIS_CANAL:
        m = (zona_canal >= 0) & (hand <= h)
        rot, _ = ndimage.label(m | canal, structure=estrut)
        ligados = np.unique(rot[canal])
        m &= np.isin(rot, ligados[ligados > 0])
        for k, r in sc.iterrows():
            if janelas[k]:
                registrar(r.id, h, m & (zona_canal == k), janelas[k])
        log(f"canal {h:.1f} m ok")

    # lagoa: banheira ligada à água grande
    janelas = {k: janela_de(zona_lagoa == k) for k in range(len(sl))}
    for h in NIVEIS_LAGOA:
        m = valido & (z <= h) & ~dentro_dique
        rot, _ = ndimage.label(m | sementes, structure=estrut)
        ligados = np.unique(rot[sementes])
        m = np.isin(rot, ligados[ligados > 0]) & ~agua_m & (zona_lagoa >= 0)
        for k, r in sl.iterrows():
            if janelas[k]:
                registrar(r.id, h, m & (zona_lagoa == k), janelas[k])
        log(f"lagoa {h:.1f} m ok")

    # ---------- grava ----------
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    tmp = SAIDA.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    c = sqlite3.connect(tmp)
    c.executescript("""
        CREATE TABLE manchas (sensor_id TEXT, nivel_cm INTEGER, casas INTEGER, escolas INTEGER, saude INTEGER,
                              area_km2 REAL, geojson TEXT, PRIMARY KEY (sensor_id, nivel_cm));
        CREATE TABLE modelos (sensor_id TEXT PRIMARY KEY, modelo TEXT, cota_perigo_m REAL, nivel_min_m REAL,
                              nivel_max_m REAL, passo_m REAL, gerado_em TEXT, parametros TEXT);
    """)
    c.executemany("INSERT INTO manchas VALUES (?,?,?,?,?,?,?)", saida)
    par = json.dumps({"res_m": RES, "nivel_min_cota_m": NIVEL_MIN_COTA, "max_dist_canal_m": MAX_DIST_CANAL, "max_trecho_m": MAX_TRECHO,
                      "min_casas_perigo": MIN_CASAS_PERIGO, "mdt": "MDT LIDAR 50 cm, 2015 (kit)"}, ensure_ascii=False)
    for df, niveis, modelo in ((sc, NIVEIS_CANAL, "canal"), (sl, NIVEIS_LAGOA, "lagoa")):
        for r in df.itertuples():
            cota = c.execute("SELECT min(nivel_cm) FROM manchas WHERE sensor_id=? AND casas>=? AND nivel_cm>=?",
                             (r.id, MIN_CASAS_PERIGO, round(NIVEL_MIN_COTA[modelo] * 100))).fetchone()[0]
            c.execute("INSERT INTO modelos VALUES (?,?,?,?,?,?,?,?)",
                      (r.id, modelo, None if cota is None else cota / 100, float(niveis[0]), float(niveis[-1]), 0.1,
                       datetime.now().isoformat(timespec="seconds"), par))
    c.commit()
    for r in c.execute("SELECT m.sensor_id, m.modelo, m.cota_perigo_m, max(x.casas), round(sum(length(x.geojson))/1e6, 2) "
                       "FROM modelos m JOIN manchas x USING (sensor_id) GROUP BY 1"):
        log(f"{r[0]:<18} {r[1]:<6} começa a pegar casas em {r[2]} m · até {r[3]} casas no nível máximo · {r[4]} MB")
    c.close()
    tmp.replace(SAIDA)
    log(f"pronto em {time.time() - t0:.0f} s -> {SAIDA}")


if __name__ == "__main__":
    main()
