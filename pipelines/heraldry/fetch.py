"""Download every country's coat of arms (or national emblem / seal) from Wikimedia Commons.

For each entity in site/data/countries.json (matched by ISO 3166 numeric code, Wikidata P299):
  1. P94  coat of arms image
  2. P237 coat of arms (item) -> its P18 image
  3. P158 seal image
The first one found is downloaded as a 960 px thumbnail (PNG for SVGs) to raw/<id>.<ext>; licence and author come from the Commons API.
Writes manifest.json (one row per entity, with source URLs) and gaps.md (entities with no file).

Usage: python fetch.py            (re-run skips files already downloaded)
"""
import json, os, sys, time, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
RAW = os.path.join(HERE, "raw")
THUMB = 960  # px wide, a Wikimedia standard thumbnail size (SVGs are rendered to PNG)
UA = "ATLAS-heraldry-fetch/1.0 (static map project; python urllib)"
WDQS = "https://query.wikidata.org/sparql"
API = "https://commons.wikimedia.org/w/api.php"

# Entities without an ISO numeric code in countries.json
EXTRA = {"Kosovo": "Q1246"}


def get(url, tries=6):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception as e:
            if i == tries - 1:
                raise
            wait = 3 * (i + 1)
            if getattr(e, "code", None) == 429:  # Wikimedia rate limit: honour Retry-After
                wait = int(e.headers.get("retry-after") or 60) + 5
                print("  429, waiting %ds" % wait, flush=True)
            time.sleep(wait)


def sparql(q):
    return json.loads(get(WDQS + "?format=json&query=" + urllib.parse.quote(q)))["results"]["bindings"]


def fname(v):
    # Special:FilePath URL -> file name
    return urllib.parse.unquote(v.rsplit("/", 1)[1]).replace("_", " ")


def main():
    feats = json.load(open(os.path.join(ROOT, "site/data/countries.json"), encoding="utf-8"))["features"]
    ents = [f["properties"] for f in feats]

    q = """SELECT ?item ?code ?links ?arms ?armsItemImg ?seal WHERE {
      ?item wdt:P299 ?code; wikibase:sitelinks ?links.
      OPTIONAL { ?item wdt:P94 ?arms. }
      OPTIONAL { ?item wdt:P237 ?ai. ?ai wdt:P18 ?armsItemImg. }
      OPTIONAL { ?item wdt:P158 ?seal. }
    }"""
    rows = sparql(q)
    extra_vals = " ".join("wd:" + v for v in EXTRA.values())
    rows += sparql(q.replace("?item wdt:P299 ?code;", "VALUES ?item {%s} BIND(\"\" AS ?code) ?item" % extra_vals))

    # Per item: candidates in priority order. Several items can share a code: keep the one with most sitelinks.
    items = {}
    for r in rows:
        qid = r["item"]["value"].rsplit("/", 1)[1]
        it = items.setdefault(qid, {"qid": qid, "code": r["code"]["value"], "links": int(r["links"]["value"]),
                                    "arms": set(), "armsItem": set(), "seal": set()})
        for k, key in (("arms", "arms"), ("armsItemImg", "armsItem"), ("seal", "seal")):
            if k in r:
                it[key].add(fname(r[k]["value"]))
    by_code = {}
    for it in items.values():
        c = it["code"]
        if c and (c not in by_code or it["links"] > by_code[c]["links"]):
            by_code[c] = it
    by_qid = {it["qid"]: it for it in items.values()}

    plan = []
    for e in ents:
        it = by_code.get(e["id"]) if e["id"] else by_qid.get(EXTRA.get(e["n"], ""))
        row = {"id": e["id"], "name": e["n"], "qid": it["qid"] if it else None, "kind": None, "file": None}
        if it:
            for kind in ("arms", "armsItem", "seal"):
                # prefer SVG if several
                c = sorted(it[kind], key=lambda s: (not s.lower().endswith(".svg"), s))
                if c:
                    row["kind"], row["file"] = {"arms": "coat of arms (P94)", "armsItem": "coat of arms item (P237/P18)",
                                                "seal": "seal (P158)"}[kind], c[0]
                    break
        plan.append(row)

    # Commons metadata, 50 titles per call
    files = [r["file"] for r in plan if r["file"]]
    meta = {}
    for i in range(0, len(files), 50):
        titles = "|".join("File:" + f for f in files[i:i + 50])
        u = API + "?" + urllib.parse.urlencode({"action": "query", "format": "json", "prop": "imageinfo",
                                                "iiprop": "url|size|mime|extmetadata", "iiurlwidth": THUMB, "titles": titles})
        d = json.loads(get(u))
        norm = {n["to"]: n["from"] for n in d["query"].get("normalized", [])}
        for p in d["query"]["pages"].values():
            t = norm.get(p["title"], p["title"])[5:]
            if "imageinfo" in p:
                ii = p["imageinfo"][0]
                em = ii.get("extmetadata", {})
                val = lambda k: (em.get(k, {}).get("value") or "").strip()
                meta[t] = {"url": ii["url"], "thumb": ii.get("thumburl"), "page": ii["descriptionurl"], "bytes": ii.get("size"), "mime": ii.get("mime"),
                           "license": val("LicenseShortName"), "licenseUrl": val("LicenseUrl"),
                           "artist": val("Artist"), "restrictions": val("Restrictions")}
        time.sleep(1)

    os.makedirs(RAW, exist_ok=True)
    for r in plan:
        if not r["file"]:
            continue
        m = meta.get(r["file"])
        if not m:
            r["error"] = "file not found on Commons"
            continue
        r.update(m)
        # Wikimedia rate-limits bulk downloads of originals; standard-size thumbnails are what it asks scripts to use
        src = (m["thumb"] or m["url"]).split("?")[0]
        ext = os.path.splitext(src)[1].lower()
        key = r["id"] or r["name"].replace(" ", "_")
        out = os.path.join(RAW, key + ext)
        r["local"] = os.path.relpath(out, HERE).replace("\\", "/")
        if not os.path.exists(out):
            try:
                data = get(src)
                open(out, "wb").write(data)
                print("ok  ", r["name"], len(data), flush=True)
                time.sleep(2)
            except Exception as ex:
                r["error"] = str(ex)
                r.pop("local")
                print("FAIL", r["name"], ex)

    json.dump(plan, open(os.path.join(HERE, "manifest.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    missing = [r for r in plan if not r.get("local")]
    seals = [r for r in plan if r.get("local") and r["kind"].startswith("seal")]
    with open(os.path.join(HERE, "gaps.md"), "w", encoding="utf-8") as g:
        g.write("# Coat of arms gaps\n\nNo coat of arms, emblem or seal file found on Wikidata/Commons:\n\n")
        for r in missing:
            g.write("- %s (%s, %s)%s\n" % (r["name"], r["id"], r["qid"] or "no Wikidata match",
                                           " - " + r["error"] if r.get("error") else ""))
        g.write("\nSeal used instead of a coat of arms:\n\n")
        for r in seals:
            g.write("- %s: %s\n" % (r["name"], r["page"]))
    print("\n%d entities, %d downloaded, %d missing, %d seals" % (len(plan), len(plan) - len(missing), len(missing), len(seals)))


if __name__ == "__main__":
    main()
