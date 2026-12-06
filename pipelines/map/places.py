"""Two points per country/territory, for the globe:

  centre(geom)  geographic centre = area-weighted centre of the largest piece of land; when no piece holds half the
                land (archipelagos like Indonesia, the Philippines), the centre of all pieces. Also returns the east-west
                width (degrees of arc) of the same land, which sizes the coat of arms.
  capitals      the name tag sits on the capital: Wikidata P36 (capital, current statements only) of the entity's item
                (the item matched by ISO numeric code in pipelines/heraldry/manifest.json). Where P36 lists several
                capitals, the seat of government from helper_out/seats.json (each with a quoted source). No capital
                (Antarctica, Hong Kong, Western Sahara, Heard Is., Australian Indian Ocean Territories) -> the centre.

  python places.py          writes site/data/capitals.json: name -> {g: [lng, lat] centre, k: [lng, lat] capital, city, src}
                            (k absent = no capital: the tag uses g)
"""
import json, math, os, sys, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
UA = "ATLAS-capitals/1.0 (static map project; python urllib)"


def _ring(r):
    """signed area and centroid of a lon/lat ring, planar"""
    a = cx = cy = 0.0
    for (x1, y1), (x2, y2) in zip(r, r[1:] + r[:1]):
        k = x1 * y2 - x2 * y1
        a += k
        cx += (x1 + x2) * k
        cy += (y1 + y2) * k
    if a == 0:
        return 0.0, r[0][0], r[0][1]
    return a / 2, cx / (3 * a), cy / (3 * a)


def _unwrap(r, ref):
    """shift a ring's longitudes to within 180° of ref (antimeridian countries)"""
    out, prev = [], None
    for x, y in r:
        x = x + 360 * round((ref - x) / 360) if prev is None else x + 360 * round((prev - x) / 360)
        out.append([x, y])
        prev = x
    return out


def centre(geom):
    """(lng, lat, width_deg) of the main landmass, or of all land for archipelagos"""
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    parts = []
    for p in polys:
        r = _unwrap(p[0], p[0][0][0])
        a, x, y = _ring(r)
        holes = sum(abs(_ring(_unwrap(h, x))[0]) for h in p[1:])
        parts.append([(abs(a) - holes) * math.cos(math.radians(y)), x, y, r])
    total = sum(p[0] for p in parts)
    main = max(parts, key=lambda p: p[0])
    use = [main] if main[0] >= total / 2 else parts
    ref = main[1]
    W = X = Y = 0.0
    lons = []
    for w, x, y, r in use:
        shift = 360 * round((ref - x) / 360)  # keep every piece next to the main one
        W += w
        X += w * (x + shift)
        Y += w * y
        lons += [q[0] + shift for q in r]
    lng, lat = X / W, Y / W
    width = (max(lons) - min(lons)) * math.cos(math.radians(lat))
    lng = (lng + 180) % 360 - 180
    return round(lng, 3), round(lat, 3), round(width, 3)


def wikidata_capitals(qids):
    q = """SELECT ?item ?cap ?capLabel ?coord ?end WHERE { VALUES ?item {%s}
     ?item p:P36 ?st. ?st ps:P36 ?cap. OPTIONAL{?st pq:P582 ?end} OPTIONAL{?cap wdt:P625 ?coord}
     SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } }""" % " ".join("wd:" + x for x in qids)
    req = urllib.request.Request("https://query.wikidata.org/sparql",
                                 data=urllib.parse.urlencode({"query": q, "format": "json"}).encode(),
                                 headers={"User-Agent": UA})
    rows = json.loads(urllib.request.urlopen(req, timeout=150).read())["results"]["bindings"]
    out = {}
    for b in rows:
        if "end" in b or "coord" not in b:
            continue
        lng, lat = map(float, b["coord"]["value"][6:-1].split())  # "Point(lng lat)"
        out.setdefault(b["item"]["value"].rsplit("/", 1)[1], {})[b["capLabel"]["value"]] = {
            "k": [round(lng, 3), round(lat, 3)], "q": b["cap"]["value"].rsplit("/", 1)[1]}
    return out


def build(countries_path, manifest_path, seats_path, out_path, cache_path):
    feats = json.load(open(countries_path, encoding="utf-8"))["features"]
    qid = {r["name"]: r["qid"] for r in json.load(open(manifest_path, encoding="utf-8")) if r["qid"]}
    if os.path.exists(cache_path):
        caps = json.load(open(cache_path, encoding="utf-8"))
    else:
        caps = wikidata_capitals(sorted(set(qid.values())))
        json.dump(caps, open(cache_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    seats = json.load(open(seats_path, encoding="utf-8")) if os.path.exists(seats_path) else {}
    out, problems = {}, []
    for f in feats:
        n = f["properties"]["n"]
        c = caps.get(qid.get(n), {})
        lng, lat, _ = centre(f["geometry"])
        row = {"g": [lng, lat]}
        if len(c) == 1:
            city, v = next(iter(c.items()))
            row.update(k=v["k"], city=city, src="https://www.wikidata.org/wiki/" + qid[n] + "#P36")
        elif len(c) > 1:
            s = seats.get(n)
            if s and s.get("seat") in c:
                row.update(k=c[s["seat"]]["k"], city=s["seat"], src=s["source"])
            else:
                problems.append((n, list(c), s and s.get("seat")))
        out[n] = row
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    return out, problems


if __name__ == "__main__":
    o, probs = build(os.path.join(ROOT, "site/data/countries.json"), os.path.join(ROOT, "pipelines/heraldry/manifest.json"),
                     os.path.join(HERE, "helper_out/seats.json"), os.path.join(ROOT, "site/data/capitals.json"),
                     os.path.join(HERE, "capitals_wikidata.json"))
    print(sum(1 for r in o.values() if "k" in r), "capitals;", sum(1 for r in o.values() if "k" not in r), "use the centre")
    for p in probs:
        print("UNRESOLVED", p)
