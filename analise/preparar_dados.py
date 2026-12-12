"""Consolida o kit de dados do HackaPel 2026 num GeoPackage limpo.

Saída: dados_processados/pelotas.gpkg com camadas prontas para o protótipo e
dados_processados/enderecos.parquet (CNEFE 2022 com altitude do MDT e flags).

Uso: .venv/bin/python analise/preparar_dados.py
"""
import re
import zipfile
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from lxml import etree

RAIZ = Path(__file__).resolve().parent.parent
KIT = RAIZ / "HackaPel 2026 - Material de Apoio"
OUT = RAIZ / "dados_processados"
OUT.mkdir(exist_ok=True)
GPKG = OUT / "pelotas.gpkg"
UTM = 31982
K = "{http://www.opengis.net/kml/2.2}"


def kmz_path(kmz: Path) -> str:
    return f"/vsizip/{kmz}/doc.kml"


def limpa(s):
    if not isinstance(s, str):
        return None
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s or None


# ---------------------------------------------------------------- áreas alagadas
def areas_alagadas():
    src = kmz_path(KIT / "Dados Enchente 2024.kmz")
    g = gpd.read_file(src, layer="Areas_alagadas_uniao_2024")
    # nomes e descrições estão espalhados em colunas Name_N / description_N
    with zipfile.ZipFile(KIT / "Dados Enchente 2024.kmz") as z:
        tree = etree.fromstring(z.read("doc.kml"))
    folder = next(f for f in tree.iter(K + "Folder") if (f.findtext(K + "name") or "").startswith("Areas_alagadas"))
    nomes, descs = [], []
    for pm in folder.iter(K + "Placemark"):
        dados = {d.get("name"): (d.text or "").strip() for d in pm.iter(K + "SimpleData")}
        dados.update({d.get("name"): (d.findtext(K + "value") or "").strip() for d in pm.iter(K + "Data")})
        nome = pm.findtext(K + "name") or ""
        desc = ""
        for k, v in dados.items():
            if k.startswith("Name") and v and not nome.strip():
                nome = v
            if (k.startswith("descri____o") or k.startswith("description_") or k == "descriptio") and v:
                t = limpa(v.replace("descrição:", "").replace("fid:", ""))
                if t and t not in ("1",) and len(t) > len(desc):
                    desc = t
        nomes.append(nome.strip() or None)
        descs.append(desc or None)
    g = g[["geometry"]].copy()
    g["geometry"] = g.geometry.force_2d().make_valid()
    g["id_area"] = range(len(g))
    g["nome"] = nomes
    g["relato"] = descs
    # remove dados pessoais de cidadãos citados nos relatos (nomes/telefones)
    g["relato"] = g["relato"].str.replace(r"\(\d{10,11}\)", "", regex=True)
    g["relato"] = g["relato"].str.replace(r"(cidadã|cidadão|Sr\.|Sra\.)\s+[A-ZÁ-Ú][\wÁ-ú]+(\s+[A-ZÁ-Ú][\wÁ-ú]+)*", r"\1 [nome omitido]", regex=True)

    def causa(row):
        t = f"{row['nome'] or ''} {row['relato'] or ''}".lower()
        if "tubula" in t or "esgoto" in t:
            return "retorno pela tubulação/esgoto"
        if "alagadiça" in t or "pântano" in t or "pantano" in t or "canal atrás" in t:
            return "banhado/canal atrás das casas"
        if "saneamento" in t or "mais baixa" in t:
            return "chuva e drenagem local"
        return "avanço da lagoa/canal"

    g["causa"] = g.apply(causa, axis=1)
    g = g[g.geometry.notna()].to_crs(UTM)
    g["area_km2"] = g.area / 1e6
    return g.to_crs(4326)


def mapa_risco():
    g = gpd.read_file(kmz_path(KIT / "Dados Enchente 2024.kmz"), layer="Mapa de risco Pelotas - 07/05")
    g = g[["Name", "geometry"]].rename(columns={"Name": "nivel"})
    return g


def cotas():
    out = []
    for f, faixa in [("ARE-COTA 2M.shp", "0-2m"), ("ARE-COTA 4M.shp", "2-4m")]:
        g = gpd.read_file(KIT / "Dados SHP/AREAS BAIXA-Decreto25" / f).to_crs(4326)
        g["faixa"] = faixa
        g = g.rename(columns={"Local": "local_dique", "Elevacao": "elevacao"})
        out.append(g[["faixa", "elevacao", "local_dique", "geometry"]])
    g = pd.concat(out, ignore_index=True)
    g["geometry"] = g.geometry.make_valid()
    return gpd.GeoDataFrame(g, crs=4326)


def microrregioes():
    g = gpd.read_file(KIT / "Dados KML/Bairros.kml")
    rows = []
    for d in g["description"]:
        t = re.sub(r"<br\s*/?>", "\n", d or "")
        t = limpa(t.replace("\n", " | ")) or ""
        def pega(campo):
            m = re.search(rf"{campo}\s+([^|]+?)\s*\|", t + " |")
            return m.group(1).strip() if m else None
        rows.append({k.lower(): pega(k) for k in ["CODMICRO", "CODMESO", "CODMACRO", "NOMEMACRO", "NOMEMICRO"]})
    meta = pd.DataFrame(rows)
    g = gpd.GeoDataFrame(meta, geometry=g.geometry.values, crs=4326)
    g["geometry"] = g.geometry.make_valid()
    return g


def pontos(arquivo, campos, tipo):
    g = gpd.read_file(KIT / "Dados KML" / arquivo)
    g = g[[c for c in campos if c in g.columns] + ["geometry"]].copy()
    g.columns = [c.lower() for c in g.columns]
    g["tipo"] = tipo
    return g


def equipamentos():
    partes = [
        pontos("UBS.kml", ["NOME", "LOGRA", "NUMERO"], "UBS"),
        pontos("HOSPITAIS.kml", ["NOME", "ATIVIDADE", "NOME_LOGRA", "N§"], "Hospital"),
        pontos("ESCOLAS_MUNICIPAIS.kml", ["NOME", "ENDERECO1"], "Escola municipal"),
        pontos("ESCOLAS_ESTADUAIS.kml", ["NOME", "ENDERECO", "TELEFONE", "TOTAL_VAGA"], "Escola estadual"),
        pontos("ESCOLAS_PARTICULARES.kml", ["NOME", "ENDERECO", "TELEFONE", "TOTAL_VAGA"], "Escola particular"),
    ]
    g = pd.concat(partes, ignore_index=True)
    g = gpd.GeoDataFrame(g, crs=4326)
    g["geometry"] = g.geometry.force_2d()
    return g


# ---------------------------------------------------------------- endereços
def enderecos():
    df = pd.read_excel(KIT / "Dados planilhas/residenciais_totais_Pelotas_IBGE_2022.xlsx")
    alag = pd.read_excel(KIT / "Dados planilhas/residencias_areas_alagadas.xlsx", usecols=["COD_UNICO_", "COD_ESPECI"])
    risco = pd.read_excel(KIT / "Dados planilhas/residencias_areas_risco_v07052024.xlsx", usecols=["COD_UNICO_", "COD_ESPECI"])
    chave = lambda d: d["COD_UNICO_"].astype(str) + "|" + d["COD_ESPECI"].astype(str)
    df["alagado_2024_planilha"] = chave(df).isin(set(chave(alag)))
    df["risco_2024_planilha"] = chave(df).isin(set(chave(risco)))
    g = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df.LONGITUDE, df.LATITUDE), crs=4326)
    return g


def amostra_mdt(g):
    p = KIT / "MDT - Modelo Digital de Terreno/mdt_50cm_2015_mosaico32bts.tif"
    with rasterio.open(p) as r:
        pts = g.to_crs(r.crs)
        coords = list(zip(pts.geometry.x, pts.geometry.y))
        # mediana de uma janela 5x5 (2,5 m) para reduzir ruído do ponto exato
        vals = np.full(len(coords), np.nan, dtype="float32")
        inv = ~r.transform
        arr_cols, arr_rows = [], []
        for x, y in coords:
            c, rr = inv * (x, y)
            arr_cols.append(int(c)); arr_rows.append(int(rr))
        arr_cols = np.array(arr_cols); arr_rows = np.array(arr_rows)
        ok = (arr_cols >= 2) & (arr_rows >= 2) & (arr_cols < r.width - 2) & (arr_rows < r.height - 2)
        # lê em blocos de linhas para não carregar o raster inteiro
        ordem = np.argsort(arr_rows)
        bloco = 2048
        for ini in range(0, r.height, bloco):
            sel = ordem[(arr_rows[ordem] >= ini) & (arr_rows[ordem] < ini + bloco) & ok[ordem]]
            if len(sel) == 0:
                continue
            c0, c1 = arr_cols[sel].min() - 2, arr_cols[sel].max() + 3
            win = rasterio.windows.Window(c0, ini - 2, c1 - c0, bloco + 4)
            a = r.read(1, window=win, boundless=True, fill_value=np.nan).astype("float32")
            a[(a > 1e30) | (a < -100)] = np.nan
            for i in sel:
                rr = arr_rows[i] - (ini - 2); cc = arr_cols[i] - c0
                w = a[rr - 2: rr + 3, cc - 2: cc + 3]
                if np.isfinite(w).any():
                    vals[i] = np.nanmedian(w)
    return vals


def main():
    print("lendo camadas…")
    alag = areas_alagadas(); risco = mapa_risco(); cot = cotas(); micro = microrregioes(); eq = equipamentos()
    print("lendo endereços (pode levar ~1 min)…")
    end = enderecos()
    print("amostrando altitude no MDT…")
    end["altitude_m"] = amostra_mdt(end)

    print("cruzando camadas…")
    def flag(pts, poly, nome, cols=None):
        j = gpd.sjoin(pts[["geometry"]], poly[[*(cols or []), "geometry"]], predicate="within", how="left")
        j = j[~j.index.duplicated(keep="first")]
        pts[nome] = j["index_right"].notna().values
        for c in cols or []:
            pts[c] = j[c].values
        return pts

    end = flag(end, alag, "alagado_2024", ["id_area"])
    # área alagada em terreno alto (mediana > 6 m) não foi a lagoa: foi chuva/drenagem
    alt_area = end[end.alagado_2024].groupby("id_area")["altitude_m"].median()
    alag["altitude_mediana_m"] = alag["id_area"].map(alt_area)
    alag.loc[alag["altitude_mediana_m"] > 6, "causa"] = "chuva e drenagem local"
    end["causa"] = end["id_area"].map(alag.set_index("id_area")["causa"])
    end = flag(end, risco, "risco_2024", ["nivel"])
    end = end.rename(columns={"nivel": "nivel_risco"})
    c2 = cot[cot.faixa == "0-2m"]; c4 = cot[cot.faixa == "2-4m"]
    end = flag(end, c2, "cota_0_2m", ["local_dique"]); end = end.rename(columns={"local_dique": "dique_0_2"})
    end = flag(end, c4, "cota_2_4m", ["local_dique"]); end = end.rename(columns={"local_dique": "dique_2_4"})
    end["local_dique"] = end["dique_0_2"].fillna(end["dique_2_4"])
    end = end.drop(columns=["dique_0_2", "dique_2_4"])
    end = flag(end, micro, "tem_micro", ["codmicro", "nomemicro", "nomemacro"])

    eq["altitude_m"] = amostra_mdt(eq)
    eq = flag(eq, alag, "alagado_2024"); eq = flag(eq, c2, "cota_0_2m"); eq = flag(eq, c4, "cota_2_4m")
    eq = flag(eq, micro, "tem_micro", ["nomemicro", "nomemacro"])

    print("gravando…")
    for nome, g in [("areas_alagadas_2024", alag), ("mapa_risco_2024", risco), ("cotas_decreto_7072", cot),
                    ("microrregioes", micro), ("equipamentos", eq)]:
        g.to_file(GPKG, layer=nome, driver="GPKG")
    end.to_file(GPKG, layer="enderecos_cnefe", driver="GPKG")
    end.drop(columns="geometry").to_parquet(OUT / "enderecos.parquet")
    print("ok:", GPKG)


if __name__ == "__main__":
    main()
