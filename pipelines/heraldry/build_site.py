"""Turn the greyscale coats of arms into the files the site serves.

  python build_site.py "<folder of grey PNGs named by country>"

Reads manifest.json (from fetch.py: licence, author, Commons page) and site/data/countries.json (names, label points,
shapes). Each emblem is trimmed to its content and scaled to 512 px on the long side; neighbouring countries share a
WebP sheet, site/img/arms/<b>.webp (8 to a sheet), because the artifact allows 512 files per version. site/data/arms.json:
  name -> {b (sheet), x, y, iw, ih (cell in the sheet, px), ar (w/h), w (east-west width of the land the centre uses, degrees of arc),
           c [lng, lat] (geographic centre, pipelines/map/places.py), lic, by, page}
The page loads a sheet once and crops the country's cell into a canvas for its texture.
Niue's image is a JPG on a white box: near-white pixels connected to the corners become transparent.
"""
import html, json, math, os, re, sys
from collections import deque
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "map"))
from places import centre  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SIDE = 512


def key_of(row):
    return row["id"] or row["name"].replace(" ", "_")


def clear_white_box(im):
    """near-white pixels reachable from the corners -> transparent"""
    im = im.convert("LA")
    w, h = im.size
    px = im.load()
    seen = bytearray(w * h)
    q = deque([(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)])
    while q:
        x, y = q.popleft()
        if x < 0 or y < 0 or x >= w or y >= h or seen[y * w + x]:
            continue
        seen[y * w + x] = 1
        if px[x, y][0] < 235:
            continue
        px[x, y] = (px[x, y][0], 0)
        q.extend(((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))
    return im


def plain(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub("<[^>]+>", "", s or ""))).strip()


PER_SHEET, COLS, PAD = 8, 4, 8


def sheets(arms, ims, out_dir):
    """lay neighbours (30° latitude bands, then longitude) out 8 to a WebP sheet, 4 x 2 cells of 512 px + 8 px padding.
    The artifact allows 512 files per version and serves only web types, so 232 separate images or a .bin bundle won't do."""
    os.makedirs(out_dir, exist_ok=True)
    for f in os.listdir(out_dir):
        if f.endswith((".bin", ".webp")):
            os.remove(os.path.join(out_dir, f))
    names = sorted(arms, key=lambda k: (-(arms[k]["c"][1] // 30), arms[k]["c"][0]))
    cell = SIDE + PAD
    for g in range(math.ceil(len(names) / PER_SHEET)):
        group = names[g * PER_SHEET:(g + 1) * PER_SHEET]
        rows = math.ceil(len(group) / COLS)
        sheet = Image.new("RGBA", (min(len(group), COLS) * cell, rows * cell), (0, 0, 0, 0))
        for i, k in enumerate(group):
            im = ims[k]
            x, y = (i % COLS) * cell, (i // COLS) * cell
            sheet.paste(im.convert("RGBA"), (x, y))
            arms[k].update(b=g, x=x, y=y, iw=im.width, ih=im.height)
        sheet.save(os.path.join(out_dir, "%d.webp" % g), "WEBP", quality=80, method=4)
    return arms


def build(src_dir, manifest_path, countries_path, out_img, out_json):
    rows = {r["name"]: r for r in json.load(open(manifest_path, encoding="utf-8"))}
    feats = {f["properties"]["n"]: f for f in json.load(open(countries_path, encoding="utf-8"))["features"]}
    files = {os.path.splitext(f)[0]: f for f in os.listdir(src_dir) if f.lower().endswith((".png", ".jpg"))}
    out, ims = {}, {}
    for name, f in feats.items():
        safe = re.sub(r'[<>:"/\\|?*]', "", name)
        if safe not in files or name not in rows:
            continue
        r = rows[name]
        im = Image.open(os.path.join(src_dir, files[safe]))
        im = clear_white_box(im) if files[safe].lower().endswith(".jpg") else im.convert("LA")
        bbox = im.getchannel("A").getbbox()  # trim empty margins so the emblem fills its box
        if bbox:
            im = im.crop(bbox)
        im.thumbnail((SIDE, SIDE), Image.LANCZOS)
        ims[name] = im
        lng, lat, width = centre(f["geometry"])  # geographic centre of the main landmass (all islands for archipelagos)
        out[name] = {"ar": round(im.width / im.height, 4), "w": width, "c": [lng, lat],
                     "lic": r.get("license") or "", "by": plain(r.get("artist"))[:120], "page": r.get("page") or ""}
    sheets(out, ims, out_img)
    json.dump(out, open(out_json, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    return out


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "grey")
    o = build(src, os.path.join(HERE, "manifest.json"), os.path.join(ROOT, "site/data/countries.json"),
              os.path.join(ROOT, "site/img/arms"), os.path.join(ROOT, "site/data/arms.json"))
    print(len(o), "emblems")
