"""Build per-country region (state/province) boundary files for the election overlay."""
import json, collections
from shapely.geometry import shape, mapping
from shapely.ops import unary_union
R = '/home/claude/elec/raw/'
PILOT = ['USA','PRI','CAN','MEX','BRA','ARG','COL','CHL','PER','GBR','FRA','DEU','ITA','ESP','PRT','NLD','POL','SWE','TUR','RUS','ZAF','NGA','KEN','IND','IDN','PHL','JPN','KOR','TWN','AUS']
iso = {r['iso3']: r['name'] for r in json.load(open('/home/claude/econ/countries_iso.json')) if r['iso3']}
feats = json.load(open(R + 'admin1.geojson'))['features']
def group_key(p):
    a3 = p['adm0_a3']
    if a3 == 'GBR': return p['geonunit'] if p.get('geonunit') in ('Scotland', 'Wales', 'Northern Ireland') else (p.get('region') or p['name'])
    if a3 in ('ITA', 'PHL'): return p.get('region') or p['name']
    return None
from shapely.geometry import Polygon, MultiPolygon, box
from shapely import affinity
def fix_dateline(geom):
    parts = list(geom.geoms) if geom.geom_type == 'MultiPolygon' else [geom]
    out = []
    for p in parts:
        xs = [x for x, _ in p.exterior.coords]
        if max(xs) - min(xs) <= 180: out.append(p); continue
        sh = Polygon([(x + 360 if x < 0 else x, y) for x, y in p.exterior.coords], [[(x + 360 if x < 0 else x, y) for x, y in r.coords] for r in p.interiors]).buffer(0)
        for b, dx in ((box(0, -90, 180, 90), 0), (box(180, -90, 360, 90), -360)):
            c = sh.intersection(b)
            if not c.is_empty:
                c = affinity.translate(c, dx, 0)
                out.extend(list(c.geoms) if hasattr(c, 'geoms') else [c])
    from shapely.geometry.polygon import orient
    out = [orient(g, sign=-1.0) for g in out if g.geom_type == 'Polygon' and not g.is_empty]
    return MultiPolygon(out) if len(out) > 1 else out[0]
out_jobs = {}
for a3 in PILOT:
    groups = collections.OrderedDict()
    if a3 == 'PRI':
        for f in json.load(open(R + 'pr_counties.json'))['features']:
            if f['id'].startswith('72'):
                groups.setdefault(f['properties']['NAME'], {'geoms': [], 'alt': set(), 'id': 'PR-' + f['id'][2:]})['geoms'].append(shape(f['geometry']))
    else:
        for f in feats:
            p = f['properties']
            if p['adm0_a3'] != a3: continue
            g = group_key(p) or p['name']
            e = groups.setdefault(g, {'geoms': [], 'alt': set(), 'id': (p.get('iso_3166_2') or p['adm1_code']) if not group_key(p) else a3 + '-' + str(len(groups) + 1)})
            e['geoms'].append(shape(f['geometry']))
            for k in ('name', 'name_en', 'gn_name', 'name_local', 'name_alt'):
                if p.get(k): e['alt'].update(x.strip() for x in str(p[k]).split('|') if x.strip())
    seen = {}
    FIX = {'Bogota': 'CO-DC', 'Bogotá': 'CO-DC', 'Lima Province': 'PE-LMA', 'Lima': None}
    for name, e in groups.items():
        if name in ('Bogota', 'Bogotá'): e['id'] = 'CO-DC'
        if e['id'] in seen:
            e['id'] = FIX.get(name) or e['id'] + '-2'
        seen[e['id']] = name
    feats_out, reglist = [], []
    tol = 0.01 if a3 in ('PRI', 'TWN', 'NLD', 'KOR') else 0.03 if a3 in ('USA', 'RUS', 'CAN', 'AUS', 'BRA', 'IND', 'IDN', 'ARG') else 0.02
    for name, e in groups.items():
        geom = unary_union(e['geoms']).buffer(0).simplify(tol, preserve_topology=True)
        geom = fix_dateline(geom)
        if geom.is_empty: continue
        c = geom.representative_point()
        feats_out.append({'type': 'Feature', 'properties': {'id': e['id'], 'n': name, 'c': [round(c.x, 3), round(c.y, 3)]},
                          'geometry': json.loads(json.dumps(mapping(geom), default=lambda o: o), parse_float=lambda s: round(float(s), 3))})
        reglist.append({'id': e['id'], 'name': name, 'also': sorted(e['alt'] - {name})[:6]})
    json.dump({'type': 'FeatureCollection', 'country': iso.get(a3, a3), 'features': feats_out}, open(f'/home/claude/atlas/data/regions/{a3}.json', 'w'), separators=(',', ':'))
    out_jobs[a3] = {'country': iso.get(a3, a3), 'iso3': a3, 'regions': reglist}
json.dump(out_jobs, open('/home/claude/elec/regions_index.json', 'w'), ensure_ascii=False, indent=1)
import os
print({a3: (len(v['regions']), os.path.getsize(f'/home/claude/atlas/data/regions/{a3}.json') // 1024) for a3, v in out_jobs.items()})
# drop slivers that coordinate rounding turned inside-out
from shapely.geometry import shape as _shape
for a3 in PILOT:
    fn = f'/home/claude/atlas/data/regions/{a3}.json'; d = json.load(open(fn)); ch = 0
    for f in d['features']:
        g = f['geometry']
        if g['type'] == 'MultiPolygon':
            keep = [p for p in g['coordinates'] if not Polygon(p[0]).exterior.is_ccw]
            if len(keep) != len(g['coordinates']): ch += 1; g['coordinates'] = keep
    if ch: json.dump(d, open(fn, 'w'), separators=(',', ':')); print('fixed', a3, ch)
