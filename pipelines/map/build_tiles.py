"""High-resolution globe imagery as Web Mercator image packs (the artifact can't load images from other sites).

Usage: python build_tiles.py <GRAY_HR_SR_W.tif> <site dir>
Source: Natural Earth II/Gray Earth "GRAY_HR_SR_W" (21600x10800, public domain, naturalearthdata.com).
Water (flat value) becomes near-black and land is toned to match img/earth-gray.jpg.
Writes <site>/img/tiles/base.jpg (whole world, 2048x2048 = zoom levels 0-2 at 512 px tiles), base3.jpg
(whole world, 4096x4096 = zoom 3, so the app never decodes every pack just to draw zoom 3) and
<site>/img/tiles/<x>-<y>.jpg for each zoom-3 tile that has land (2048x2048 = its zoom 3-5 tiles), plus index.json.
"""
import sys, os, json, math
import numpy as np
from PIL import Image, ImageFilter
Image.MAX_IMAGE_PIXELS = None
SRC, SITE = sys.argv[1:3]
OUT = f'{SITE}/img/tiles'; os.makedirs(OUT, exist_ok=True)
N = 16384  # world size in px at zoom 5 with 512 px tiles
WATER, WATER_OUT = 106, 11
src = Image.open(SRC).convert('L')
a = np.asarray(src)
water = Image.fromarray(((a == WATER) * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
lut = np.clip((np.arange(256, dtype=np.float32) - 168) * 1.2 + 125, 30, 235).astype(np.uint8)
t = lut[a]; t[np.asarray(water) > 0] = WATER_OUT
del a, water
eq = Image.fromarray(t).resize((N, src.height), Image.LANCZOS); del t
E = np.asarray(eq); H = E.shape[0]

def rows(y0, y1):
    """Mercator rows y0..y1 (of N) resampled from the equirectangular image."""
    y = np.arange(y0, y1) + 0.5
    lat = np.degrees(np.arctan(np.sinh(math.pi * (1 - 2 * y / N))))
    sy = (90 - lat) / 180 * H - 0.5
    i = np.clip(np.floor(sy).astype(int), 0, H - 2); f = (sy - i)[:, None]
    return (E[i] * (1 - f) + E[i + 1] * f).round().astype(np.uint8)

idx, base, base3 = {}, Image.new('L', (2048, 2048)), Image.new('L', (4096, 4096))
for ty in range(8):
    band = rows(ty * 2048, (ty + 1) * 2048)
    base.paste(Image.fromarray(band).resize((2048, 256), Image.LANCZOS), (0, ty * 256))
    for tx in range(8):
        tile = band[:, tx * 2048:(tx + 1) * 2048]
        base3.paste(Image.fromarray(tile).resize((512, 512), Image.LANCZOS), (tx * 512, ty * 512))
        if (tile > 40).mean() < 0.0005: continue  # open ocean only: the app paints it flat
        Image.fromarray(tile).save(f'{OUT}/{tx}-{ty}.jpg', quality=80, optimize=True, progressive=True)
        idx[f'{tx}-{ty}'] = os.path.getsize(f'{OUT}/{tx}-{ty}.jpg')
    print('row', ty, 'done', flush=True)
base.save(f'{OUT}/base.jpg', quality=82, optimize=True, progressive=True)
base3.save(f'{OUT}/base3.jpg', quality=82, optimize=True, progressive=True)
json.dump({'tile': 512, 'maxLevel': 5, 'packLevel': 3, 'water': WATER_OUT, 'packs': sorted(idx), 'base3': 1}, open(f'{OUT}/index.json', 'w'), separators=(',', ':'))
print(len(idx), 'packs', sum(idx.values()) // 1024, 'KB; base', os.path.getsize(f'{OUT}/base.jpg') // 1024, 'KB')
