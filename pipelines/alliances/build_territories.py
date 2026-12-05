"""Territory -> sovereign-state map for the Alliances mode.

ATLAS draws territories as separate entities; in Alliances mode a territory with no
row of its own takes its sovereign state's status. The sovereign comes from Natural
Earth's SOVEREIGNT field (the same data countries.json is cut from).
Writes pipelines/alliances/territories.json.
"""
import ast, json, pathlib, re, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]
NE_URL = 'https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson'
# entities whose status is disputed never inherit another state's memberships (neutrality)
NEVER = {'Palestine', 'Western Sahara', 'Taiwan', 'Kosovo', 'Antarctica'}
EXTRA = {'Hong Kong': 'China', 'Macao': 'China'}


def territory_map(ne, names, ren):
    out = {}
    for f in ne['features']:
        p = f['properties']
        n = ren.get(p.get('NAME') or p.get('name'), p.get('NAME') or p.get('name'))
        s = ren.get(p.get('SOVEREIGNT'), p.get('SOVEREIGNT'))
        if n in NEVER or n == s or n not in names or s not in names:
            continue
        out[n] = s
    return out


def ren_from_build_countries():
    src = (ROOT / 'pipelines/map/build_countries.py').read_text(encoding='utf-8')
    return ast.literal_eval(re.search(r'^REN=(\{.*\})$', src, re.M).group(1))


if __name__ == '__main__':
    names = {f['properties']['n'] for f in json.loads((ROOT / 'site/data/countries.json').read_text(encoding='utf-8'))['features']}
    ne = json.loads(urllib.request.urlopen(NE_URL, timeout=60).read())
    t = territory_map(ne, names, ren_from_build_countries())
    for k, v in EXTRA.items():
        if k in names and k not in t:
            t[k] = v
    t = dict(sorted(t.items()))
    (ROOT / 'pipelines/alliances/territories.json').write_text(json.dumps(t, ensure_ascii=False, indent=1), encoding='utf-8')
    print(len(t), 'territories'); print(json.dumps(t, ensure_ascii=False))
