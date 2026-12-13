"""Gera o fundo de relevo do mapa como imagens prontas (o mapa carrega uma vez e só muda a escala).

- relevo_regiao.webp: região toda, do DEM Copernicus GLO-30 (30 m, aberto, na AWS), reamostrado a ~60 m.
- relevo_cidade.webp: zona urbana, do MDT de 50 cm do kit, reamostrado a ~8 m (transparente fora do MDT).

As duas já saem em Web Mercator (EPSG:3857), o mesmo do mapa, para casar com as camadas.
Grava em plataforma/app/static/relevo/ junto com limites.json (cantos de cada imagem em lat/lon).

Uso: .venv/bin/python plataforma/scripts/gerar_relevo.py
"""
import json
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image, ImageFilter
from rasterio.enums import Resampling
from rasterio.merge import merge
from rasterio.warp import calculate_default_transform, reproject, transform_bounds

RAIZ = Path(__file__).resolve().parents[2]
SAIDA = RAIZ / "plataforma" / "app" / "static" / "relevo"
MDT = RAIZ / "HackaPel 2026 - Material de Apoio" / "MDT - Modelo Digital de Terreno" / "mdt_50cm_2015_mosaico32bts.tif"
CAIXA = (-53.0, -32.25, -51.6, -31.2)  # oeste, sul, leste, norte (um pouco maior que o limite do mapa)
COPERNICUS = "/vsicurl/https://copernicus-dem-30m.s3.amazonaws.com/{t}/{t}.tif"
TILES = [f"Copernicus_DSM_COG_10_{la}_00_{lo}_00_DEM" for la in ("S32", "S33") for lo in ("W053", "W052")]

# cor por altitude (m): cinza neutro, um pouco mais escuro na serra; o sombreado faz o resto
RAMPA = [(-5, (236, 236, 234)), (5, (234, 234, 232)), (40, (228, 228, 226)), (150, (220, 220, 218)), (400, (210, 210, 208))]


def para_3857(dado, transf, crs, res_m, nodata=None):
    """Reprojeta uma matriz para Web Mercator com resolução res_m."""
    h, w = dado.shape
    b = rasterio.transform.array_bounds(h, w, transf)
    t2, w2, h2 = calculate_default_transform(crs, "EPSG:3857", w, h, *b, resolution=res_m)  # b = oeste, sul, leste, norte
    out = np.full((h2, w2), np.nan, dtype="float32")
    reproject(dado.astype("float32"), out, src_transform=transf, src_crs=crs, src_nodata=nodata,
              dst_transform=t2, dst_crs="EPSG:3857", dst_nodata=np.nan, resampling=Resampling.bilinear)
    return out, t2


def sombra(z, res_m, exagero, azimute=315, altura=45):
    """Sombreamento clássico (luz do noroeste), 0 a 1."""
    zz = np.where(np.isnan(z), np.nanmedian(z), z) * exagero
    dy, dx = np.gradient(zz, res_m)
    declive = np.pi / 2 - np.arctan(np.hypot(dx, dy))
    aspecto = np.arctan2(-dx, dy)
    az, alt = np.radians(azimute), np.radians(altura)
    hs = np.sin(alt) * np.sin(declive) + np.cos(alt) * np.cos(declive) * np.cos(az - aspecto)
    return np.clip(hs, 0, 1)


def colorir(z, hs, forca):
    alt = [a for a, _ in RAMPA]
    cor = np.stack([np.interp(np.nan_to_num(z, nan=0), alt, [c[i] for _, c in RAMPA]) for i in range(3)], -1)
    luz = 1 - forca + forca * (hs / np.sin(np.radians(45)))  # plano = 1, encosta ao sol clareia, à sombra escurece
    rgb = np.clip(cor * luz[..., None], 0, 255).astype("uint8")
    a = np.where(np.isnan(z), 0, 255).astype("uint8")
    return np.dstack([rgb, a])


def cantos(transf, h, w):
    b = rasterio.transform.array_bounds(h, w, transf)  # (oeste, sul, leste, norte) em 3857
    o, s, l, n = transform_bounds("EPSG:3857", "EPSG:4326", b[0], b[1], b[2], b[3])
    return [[s, o], [n, l]]


def regiao():
    fontes = [rasterio.open(COPERNICUS.format(t=t)) for t in TILES]
    o, s, l, n = CAIXA
    dado, transf = merge(fontes, bounds=(o, s, l, n), res=(1 / 1800, 1 / 1800), resampling=Resampling.average)
    z = dado[0].astype("float32")
    z[z < -50] = np.nan
    z3857, t2 = para_3857(z, transf, "EPSG:4326", 60)
    img = colorir(z3857, sombra(z3857, 60, exagero=4), forca=.55)
    Image.fromarray(img, "RGBA").save(SAIDA / "relevo_regiao.webp", quality=82, method=6)
    return cantos(t2, *z3857.shape)


def cidade():
    with rasterio.open(MDT) as r:
        fator = 16  # 0,5 m x 16 = 8 m (usa a pirâmide do próprio arquivo)
        z = r.read(1, out_shape=(r.height // fator, r.width // fator), resampling=Resampling.average).astype("float32")
        transf = r.transform * r.transform.scale(r.width / z.shape[1], r.height / z.shape[0])
        z[(z > 1e30) | (z < -50)] = np.nan
        z3857, t2 = para_3857(z, transf, r.crs, 8)
    img = Image.fromarray(colorir(z3857, sombra(z3857, 8, exagero=3), forca=.5), "RGBA")
    # borda do MDT: encolhe ~120 m e esfuma, para sumir o degrau falso e emendar com o relevo da região
    a = img.getchannel("A").filter(ImageFilter.MinFilter(15)).filter(ImageFilter.MinFilter(15))
    img.putalpha(a.filter(ImageFilter.GaussianBlur(12)))
    img.save(SAIDA / "relevo_cidade.webp", quality=82, method=6)
    return cantos(t2, *z3857.shape)


def main():
    SAIDA.mkdir(parents=True, exist_ok=True)
    lim = {"regiao": regiao(), "cidade": cidade()}
    (SAIDA / "limites.json").write_text(json.dumps(lim, indent=1))
    for f in sorted(SAIDA.iterdir()):
        print(f"{f.name:<22} {f.stat().st_size / 1e6:.2f} MB")
    print(json.dumps(lim))


if __name__ == "__main__":
    main()
