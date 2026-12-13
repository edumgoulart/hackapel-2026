"""Pré-calcula, com o LIDAR do kit (MDT 50 cm, 2015), a mancha que cada sensor alaga em cada nível.

A API só consulta o resultado (nada de raster na hora do pedido), então o mapa não trava.

Dois modelos, conforme o que o sensor mede:

- canal / arroio: a entrada é quanto a água subiu acima do normal do sensor (mediana de 7 dias), o que
  dispensa saber o zero de cada sensor. O "fundo" do LIDAR de 2015 é o ponto mais baixo do canal, que
  nos canais com água é a própria lâmina normal. Supomos a mesma subida ao longo do trecho do sensor.
  Alaga a célula cuja altura acima do fundo do canal mais próximo (HAND aproximado, até 500 m do canal)
  é menor que a subida, ligada ao canal. Abaixo de 30 cm não conta para a cota (erro vertical do LIDAR).
  Área mais baixa que a borda por onde a água entra (buraco) enche de baixo para cima, não de uma vez.
  Cada trecho de canal é do sensor mais próximo SEGUINDO O CANAL (até 1,5 km de canal), na mesma sub-bacia.
  Antes era em linha reta até 5 km, e o sensor pegava afluentes e canais de outros bairros.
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
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from shapely.geometry import shape

RAIZ = Path(__file__).resolve().parents[2]
DADOS = RAIZ / "dados_processados"
MDT = RAIZ / "HackaPel 2026 - Material de Apoio" / "MDT - Modelo Digital de Terreno" / "mdt_50cm_2015_mosaico32bts.tif"
BANCO = RAIZ / "plataforma" / "dados" / "plataforma.db"
SAIDA = RAIZ / "plataforma" / "dados" / "manchas.sqlite"

RES = 5.0                 # m por célula
MAX_DIST_CANAL = 500      # m: além disso a casa não é "do canal"
TRECHO_CANAL = 1500       # m de canal, seguindo a rede, para cada lado do sensor: o trecho que ele representa
NIVEIS_CANAL = np.round(np.arange(0.1, 3.01, 0.1), 2)
NIVEIS_LAGOA = np.round(np.arange(0.5, 4.01, 0.1), 2)
MIN_CASAS_PERIGO = 10     # nível em que a água "começa a pegar em casas"
NIVEL_MIN_COTA = {"canal": 0.3, "lagoa": 0.5}  # abaixo disso é ruído do LIDAR (canal) ou o nível de sempre (lagoa)
TIPOS_CANAL = {"canal", "arroio", "casa_bombas"}
MAX_DIST_BACIA = MAX_DIST_CANAL  # m: o mesmo do sensor; com 1,5 km a água "andava" pelas ruas planas onde o canal corre junto do asfalto
ENCHE_BURACO = 0.3        # m: depois que a água passa a borda de um buraco, quanto mais ela sobe até ele encher todo
FRACAO_PAREDE = 0.15      # mancha do sensor com mais que isso do contorno cortado pela borda do trecho: passou do limite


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


def expandir(janela, n, forma):
    (l0, l1), (c0, c1) = janela
    return (max(l0 - n, 0), min(l1 + n, forma[0])), (max(c0 - n, 0), min(c1 + n, forma[1]))


def slug(nome):
    import unicodedata
    s = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode().lower()
    return "-".join("".join(ch if ch.isalnum() else " " for ch in s).split())


def janela_de(zona):
    l, c = np.where(zona)
    if l.size == 0:
        return None
    return (max(l.min() - 2, 0), l.max() + 3), (max(c.min() - 2, 0), c.max() + 3)


def nivel_de_alagar(hb, canal_m, estrut):
    """Para cada célula, a subida do canal (m) em que ela fica com água; inf = nunca (até o último nível).

    Banheira ligada ao canal, com uma diferença: um buraco (terreno mais baixo que a borda por onde a água entra,
    como o do centro junto do Santa Bárbara, 1 m abaixo do canal) não aparece cheio de uma vez quando a água
    passa a borda. Ele enche de baixo para cima: o ponto mais fundo molha primeiro, e a beira do buraco só
    ENCHE_BURACO m depois. Na banheira pura, 1 cm a mais no canal punha mil casas debaixo d'água de repente."""
    L = np.full(hb.shape, np.inf, "float32")
    for h in NIVEIS_CANAL:
        m = hb <= h
        rot, _ = ndimage.label(m | canal_m, structure=estrut)
        lig = np.unique(rot[canal_m])
        m &= np.isin(rot, lig[lig > 0])
        L[m & np.isinf(L)] = h
        del rot, m
    d = np.where(np.isfinite(L), L - hb, 0).astype("float32")  # quanto a célula fica abaixo da borda
    buraco = d >= 0.1 - 1e-4  # mais fundo que um passo: só molhou porque a água passou uma borda mais alta
    rot, n = ndimage.label(buraco, structure=estrut)
    if n:
        fundo_b = np.zeros(n + 1, "float32")
        fundo_b[1:] = ndimage.maximum(d, rot, np.arange(1, n + 1))
        D = fundo_b[rot]
        ok = buraco & (D >= 0.2)
        L[ok] += ENCHE_BURACO * (1 - d[ok] / D[ok])
    return L


def dono_pela_rede(canal, cl, cc, sc, il, ic, sub_id, nome_sub):
    """Para cada célula de canal: o sensor mais perto SEGUINDO O CANAL (até TRECHO_CANAL m), ou -1.

    O sensor entra na rede pela célula de canal mais próxima dele."""
    idx = np.full(canal.shape, -1, "int64")
    idx[cl, cc] = np.arange(cl.size)
    de, para, peso = [], [], []
    for dl_, dc_ in ((0, 1), (1, 0), (1, 1), (1, -1)):
        l2, c2 = cl + dl_, cc + dc_
        ok = (l2 >= 0) & (l2 < canal.shape[0]) & (c2 >= 0) & (c2 < canal.shape[1])
        j = np.full(cl.size, -1, "int64")
        j[ok] = idx[l2[ok], c2[ok]]
        v = j >= 0
        de.append(np.arange(cl.size)[v]); para.append(j[v]); peso.append(np.full(v.sum(), RES * np.hypot(dl_, dc_)))
    n = cl.size
    g = csr_matrix((np.concatenate(peso), (np.concatenate(de), np.concatenate(para))), shape=(n, n))
    entrada = np.array([idx[il[r.lin, r.col], ic[r.lin, r.col]] for r in sc.itertuples()])
    _, _, origem = dijkstra(g, directed=False, indices=entrada, limit=TRECHO_CANAL, min_only=True, return_predecessors=True)
    dono = np.full(n, -1, "int32")
    alcancado = origem >= 0
    k_de = {e: k for k, e in enumerate(entrada)}
    dono[alcancado] = [k_de[o] for o in origem[alcancado]]
    # não atravessa para outra sub-bacia (o canal pode encostar no vizinho na saída para o São Gonçalo)
    sub_c = sub_id[cl, cc]
    for k, r in sc.iterrows():
        alvo = [i for i, nm in nome_sub.items() if nm == r.subbacia] or [sub_id[r.lin, r.col]]
        dono[(dono == k) & ~np.isin(sub_c, alvo)] = -1
    return dono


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
    log("HAND pronto")

    # Cada sensor fica com o canal até TRECHO_CANAL m DE CANAL (seguindo a rede, não em linha reta), dividindo
    # com o vizinho pelo caminho mais curto. Em linha reta ele pegava afluentes e canais de outra rua a 3–5 km.
    cl, cc = np.where(canal)
    sc = S[S.modelo == "canal"].reset_index(drop=True)
    dono_canal = dono_pela_rede(canal, cl, cc, sc, il, ic, sub_id, nome_sub)
    mapa_dono = np.full(forma, -1, "int32")
    mapa_dono[cl, cc] = dono_canal
    zona_canal = np.where(perto, mapa_dono[il, ic], -1)
    canal_com_sensor = mapa_dono >= 0  # trechos que algum sensor mede (para as manchas por bacia)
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
    nivel_canal = nivel_de_alagar(np.where(zona_canal >= 0, hand, np.inf), canal, estrut)
    for h in NIVEIS_CANAL:
        m = nivel_canal <= h + 1e-4
        for k, r in sc.iterrows():
            if janelas[k]:
                registrar(r.id, h, m & (zona_canal == k), janelas[k])
        log(f"canal {h:.1f} m ok")
    del m

    # ---------- bacia inteira: todos os canais da sub-bacia sobem juntos ----------
    # Para a simulação ("chove na bacia") e para quando o sensor passa do limite do trecho dele. A altura é medida
    # em relação ao canal mais próximo DA BACIA: perto da divisa, se o terreno for baixo, a água passa para o outro
    # lado, sem parede reta onde o "canal mais próximo" muda. Sem divisão entre sensores, a mancha não tem cortes.
    # Só os trechos de canal que algum sensor mede (1,5 km para cada lado): nos outros (galerias do centro, linhas
    # desenhadas sobre a rua) o "fundo" do LIDAR é o asfalto, e 10 cm de subida "alagavam" bairros inteiros.
    # Limite do sensor: o último nível em que a mancha dele ainda cabe no trecho (menos de FRACAO_PAREDE do contorno
    # encostado em água que continua do lado de fora). Acima disso, quem vale é a mancha da bacia.
    limite, estourou = {}, set()
    nivel_cidade = np.full(forma, np.inf, "float32")  # menor nível em que a célula alaga em alguma bacia
    sub_do_sensor = {k: ([i for i, n in nome_sub.items() if n == r.subbacia] or [int(sub_id[r.lin, r.col])])
                     for k, r in sc.iterrows()}
    jan_sensor = {k: expandir(j, 3, forma) for k, j in janelas.items() if j}
    bacia_do_sensor, cenarios = {}, []
    for b, nome in nome_sub.items():
        canal_b = canal_com_sensor & (sub_id == b)
        if canal_b.sum() < 20:
            continue
        d, (jl, jc) = ndimage.distance_transform_edt(~canal_b, sampling=RES, return_indices=True)
        hb = (z - fundo[jl, jc]).astype("float32")
        hb[(d > MAX_DIST_BACIA) | ~valido | agua_m] = np.inf
        del d, jl, jc
        nivel_b = nivel_de_alagar(hb, canal_b, estrut)
        del hb
        np.minimum(nivel_cidade, nivel_b, out=nivel_cidade)
        chave = "bacia/" + slug(nome)
        cenarios.append((chave, "bacia", nome))
        dela = [k for k in jan_sensor if b in sub_do_sensor[k]]
        for k in dela:
            bacia_do_sensor[k] = chave
        for h in NIVEIS_CANAL:
            m = nivel_b <= h + 1e-4
            if m.any():
                registrar(chave, h, m, janela_de(m))
            for k in dela:
                if k in estourou:
                    continue
                (l0, l1), (c0, c1) = jan_sensor[k]
                mk = (zona_canal[l0:l1, c0:c1] == k) & (nivel_canal[l0:l1, c0:c1] <= h + 1e-4)
                borda = mk & ~ndimage.binary_erosion(mk)
                if borda.sum() >= 20:
                    fora = m[l0:l1, c0:c1] & (zona_canal[l0:l1, c0:c1] != k)  # água que segue FORA do trecho
                    parede = borda & ndimage.binary_dilation(fora, structure=estrut)
                    if parede.sum() / borda.sum() > FRACAO_PAREDE:
                        estourou.add(k)
                        continue
                limite[k] = float(h)
        del nivel_b, m
        log(f"bacia {nome} ok")
    del fundo, canal_com_sensor, nivel_canal
    log("limite dos sensores:", {sc.id[k]: limite.get(k) for k in range(len(sc))})

    # cidade inteira: todas as bacias juntas (chuva forte na cidade toda)
    cenarios.append(("cidade/canais", "cidade", "Todos os canais da cidade"))
    for h in NIVEIS_CANAL:
        m = nivel_cidade <= h + 1e-4  # float32 contra float64: sem a folga, 0,6 m "não chegava" em 0,6 m
        if m.any():
            registrar("cidade/canais", h, m, janela_de(m))
    del nivel_cidade
    log("cidade ok")

    # lagoa: banheira ligada à água grande; para a cidade toda, com o dique de pé e sem ele ("e se o dique falhar?")
    janelas = {k: janela_de(zona_lagoa == k) for k in range(len(sl))}
    cenarios += [("lagoa/com_dique", "lagoa", "Lagoa dos Patos e São Gonçalo, com o dique"),
                 ("lagoa/sem_dique", "lagoa", "Lagoa dos Patos e São Gonçalo, se o dique falhar")]
    for h in NIVEIS_LAGOA:
        for chave, tirar in (("lagoa/com_dique", dentro_dique), ("lagoa/sem_dique", None)):
            m = valido & (z <= h)
            if tirar is not None:
                m &= ~tirar
            rot, _ = ndimage.label(m | sementes, structure=estrut)
            ligados = np.unique(rot[sementes])
            m = np.isin(rot, ligados[ligados > 0]) & ~agua_m
            del rot
            if m.any():
                registrar(chave, h, m, janela_de(m))
            if tirar is not None:
                m &= zona_lagoa >= 0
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
                              nivel_max_m REAL, passo_m REAL, gerado_em TEXT, parametros TEXT,
                              nivel_limite_m REAL, bacia TEXT);  -- acima do limite vale a mancha da bacia
        CREATE TABLE cenarios (id TEXT PRIMARY KEY, tipo TEXT, nome TEXT, nivel_min_m REAL, nivel_max_m REAL, passo_m REAL);
    """)
    c.executemany("INSERT INTO manchas VALUES (?,?,?,?,?,?,?)", saida)
    par = json.dumps({"res_m": RES, "nivel_min_cota_m": NIVEL_MIN_COTA, "max_dist_canal_m": MAX_DIST_CANAL, "trecho_canal_m": TRECHO_CANAL,
                      "min_casas_perigo": MIN_CASAS_PERIGO, "mdt": "MDT LIDAR 50 cm, 2015 (kit)"}, ensure_ascii=False)
    for df, niveis, modelo in ((sc, NIVEIS_CANAL, "canal"), (sl, NIVEIS_LAGOA, "lagoa")):
        for k, r in df.iterrows():
            cota = c.execute("SELECT min(nivel_cm) FROM manchas WHERE sensor_id=? AND casas>=? AND nivel_cm>=?",
                             (r.id, MIN_CASAS_PERIGO, round(NIVEL_MIN_COTA[modelo] * 100))).fetchone()[0]
            # canal que encostou na borda: o último nível que coube; que nunca encostou (ou lagoa): até o fim
            lim = limite.get(k) if modelo == "canal" and k in estourou else float(niveis[-1])
            c.execute("INSERT INTO modelos VALUES (?,?,?,?,?,?,?,?,?,?)",
                      (r.id, modelo, None if cota is None else cota / 100, float(niveis[0]), float(niveis[-1]), 0.1,
                       datetime.now().isoformat(timespec="seconds"), par, lim,
                       bacia_do_sensor.get(k) if modelo == "canal" else "lagoa/com_dique"))
    for chave, tipo, nome in cenarios:
        niveis = NIVEIS_LAGOA if tipo == "lagoa" else NIVEIS_CANAL
        c.execute("INSERT INTO cenarios VALUES (?,?,?,?,?,?)", (chave, tipo, nome, float(niveis[0]), float(niveis[-1]), 0.1))
    c.commit()
    for r in c.execute("SELECT m.sensor_id, m.modelo, m.cota_perigo_m, max(x.casas), round(sum(length(x.geojson))/1e6, 2) "
                       "FROM modelos m JOIN manchas x USING (sensor_id) GROUP BY 1"):
        log(f"{r[0]:<18} {r[1]:<6} começa a pegar casas em {r[2]} m · até {r[3]} casas no nível máximo · {r[4]} MB")
    c.close()
    tmp.replace(SAIDA)
    log(f"pronto em {time.time() - t0:.0f} s -> {SAIDA}")


if __name__ == "__main__":
    main()
