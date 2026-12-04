"""Region shapes + job lists for every remaining country with direct national elections (wave 2+).

Usage: python build_regions_world.py <admin1.geojson> <work dir> <site dir>
Writes <site>/data/regions/<ISO3>.json for countries with 2+ regions, and <work>/regions_index.json
(merged with the pilot countries' index if <work>/regions_index_pilot.json exists) plus <work>/countries.json
(wave order by population, national-only flags).
"""
import json, sys, collections, os
from shapely.geometry import shape, mapping, Polygon, MultiPolygon, box
from shapely.geometry.polygon import orient
from shapely.ops import unary_union
from shapely import affinity

NE, WORK, SITE = sys.argv[1:4]
cal = json.load(open(f'{SITE}/data/election-calendar.json', encoding='utf-8'))['countries']
_pilot = f'{WORK}/regions_index_pilot.json'  # countries done in the pilot keep their own regions
done = set(json.load(open(_pilot, encoding='utf-8'))) if os.path.exists(_pilot) else {v['iso3'] for v in json.load(open(f'{SITE}/data/elections/index.json', encoding='utf-8')).values()}
eco = json.load(open(f'{SITE}/data/economy.json', encoding='utf-8'))['countries']
NE_CODE = {'XKX': 'KOS', 'PSE': 'PSX', 'SSD': 'SDS', 'ALA': 'ALD'}
BY_REGION_FIELD = {'SVN', 'LVA', 'MKD', 'AZE', 'UGA', 'LKA', 'GIN', 'MWI', 'HKG', 'KNA', 'BIH'}
# results are not published by admin-1 unit, or a one-party vote: show national results only
NATIONAL_ONLY = {'MLT', 'NPL', 'BHS', 'AIA', 'VNM', 'LAO'}
RENAME = {'Næ̆gĕnahira paḷāta': 'Eastern', 'Uturu paḷāta': 'Northern', 'Vayamba paḷāta': 'North Western', 'Basnāhira paḷāta': 'Western',
          'Dakuṇu paḷāta': 'Southern', 'Sabaragamuva paḷāta': 'Sabaragamuwa', 'Ūva paḷāta': 'Uva', 'Madhyama paḷāta': 'Central',
          'Uturumæ̆da paḷāta': 'North Central', 'Repuplika Srpska': 'Republika Srpska'}
IRL_PROV = {'Connacht': ['Galway', 'Leitrim', 'Mayo', 'Roscommon', 'Sligo'], 'Ulster': ['Cavan', 'Donegal', 'Monaghan']}

def pop(name):
    try: v = [x for x in eco[name]['s']['pop']['v'] if x is not None]; return v[-1] if v else 0
    except Exception: return 0

feats = collections.defaultdict(list)
for f in json.load(open(NE, encoding='utf-8'))['features']: feats[f['properties']['adm0_a3']].append(f)

def fix_dateline(geom):
    parts = list(geom.geoms) if geom.geom_type == 'MultiPolygon' else [geom]
    out = []
    for p in parts:
        xs = [x for x, _ in p.exterior.coords]
        if max(xs) - min(xs) <= 180: out.append(p); continue
        sh = Polygon([(x + 360 if x < 0 else x, y) for x, y in p.exterior.coords]).buffer(0)
        for b, dx in ((box(0, -90, 180, 90), 0), (box(180, -90, 360, 90), -360)):
            c = sh.intersection(b)
            if not c.is_empty:
                c = affinity.translate(c, dx, 0); out.extend(list(c.geoms) if hasattr(c, 'geoms') else [c])
    out = [orient(g, sign=-1.0) for g in out if g.geom_type == 'Polygon' and not g.is_empty]
    return MultiPolygon(out) if len(out) > 1 else out[0]

def group_key(a3, p, counties):
    if a3 in BY_REGION_FIELD and p.get('region'): return RENAME.get(p['region'].strip(), p['region'].strip())
    if a3 == 'HUN' and p.get('type_en') == 'Urban county':
        pt = shape(p['_g']).representative_point()
        return min(counties, key=lambda ng: ng[1].distance(pt))[0]  # cities are holes in their county
    if a3 == 'IRL':
        n = p['name'].replace(' City', '').replace('Dún Laoghaire–Rathdown', 'Dublin').replace('Fingal', 'Dublin').replace('South Dublin', 'Dublin')
        for prov, cs in IRL_PROV.items():
            if any(c in n for c in cs): return prov
        return 'Munster' if any(c in n for c in ('Clare', 'Cork', 'Kerry', 'Limerick', 'Tipperary', 'Waterford')) else 'Leinster'
    return p['name']

index, meta = {}, {}
for name, c in cal.items():
    a3 = c['iso3']
    if a3 in done or not any(e.get('direct') and e.get('type') in ('legislative', 'presidential', 'governor') for e in c['elections']): continue
    fs = feats.get(NE_CODE.get(a3, a3), [])
    if a3 == 'HRV':  # Natural Earth labels Pozega-Slavonia as a second Brod-Posavina; the northern one is Pozega
        dup = sorted([f for f in fs if f['properties']['iso_3166_2'] == 'HR-12'], key=lambda f: -shape(f['geometry']).centroid.y)
        if len(dup) == 2:
            dup[0]['properties'] = {**dup[0]['properties'], 'iso_3166_2': 'HR-11', 'name': 'Požeško-Slavonska', 'name_alt': 'Požega-Slavonia', 'name_en': 'Požega-Slavonia County', 'gn_name': '', 'name_local': ''}
    for f in fs: f['properties']['_g'] = f['geometry']
    counties = [(f['properties']['name'], shape(f['geometry'])) for f in fs if a3 == 'HUN' and f['properties'].get('type_en') != 'Urban county']
    groups = collections.OrderedDict()
    for f in fs:
        p = f['properties']; g = group_key(a3, p, counties)
        e = groups.setdefault(g, {'geoms': [], 'alt': set(), 'ids': []})
        e['geoms'].append(shape(f['geometry'])); e['ids'].append(p.get('iso_3166_2') or '')
        for k in ('name', 'name_en', 'gn_name', 'name_local', 'name_alt'):
            if p.get(k) and len(e['ids']) == 1: e['alt'].update(x.strip() for x in str(p[k]).split('|') if x.strip())
    natonly = a3 in NATIONAL_ONLY or len(groups) < 2
    meta[a3] = {'country': name, 'pop': pop(name), 'national_only': natonly}
    if natonly:
        index[a3] = {'country': name, 'iso3': a3, 'regions': []}; continue
    feats_out, reglist, seen = [], [], set()
    area = sum(unary_union(e['geoms']).area for e in groups.values())
    tol = 0.03 if area > 150 else 0.02 if area > 20 else 0.01 if area > 2 else 0.004
    for i, (gname, e) in enumerate(groups.items()):
        rid = e['ids'][0] if len(e['ids']) == 1 and e['ids'][0] and '~' not in e['ids'][0] and '-99' not in e['ids'][0] else f'{a3}-{i + 1}'
        if rid in seen: rid = f'{a3}-{i + 1}'
        seen.add(rid)
        geom = unary_union(e['geoms']).buffer(0).simplify(tol, preserve_topology=True)
        if geom.is_empty: continue
        geom = fix_dateline(geom)
        c0 = geom.representative_point()
        gj = json.loads(json.dumps(mapping(geom)), parse_float=lambda s: round(float(s), 3))
        if gj['type'] == 'MultiPolygon':  # drop slivers that rounding turned inside-out
            gj['coordinates'] = [q for q in gj['coordinates'] if len(q[0]) >= 4 and not Polygon(q[0]).exterior.is_ccw] or gj['coordinates']
        feats_out.append({'type': 'Feature', 'properties': {'id': rid, 'n': gname, 'c': [round(c0.x, 3), round(c0.y, 3)]}, 'geometry': gj})
        reglist.append({'id': rid, 'name': gname, 'also': sorted(e['alt'] - {gname})[:6]})
    json.dump({'type': 'FeatureCollection', 'country': name, 'features': feats_out}, open(f'{SITE}/data/regions/{a3}.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    index[a3] = {'country': name, 'iso3': a3, 'regions': reglist}

pilot = f'{WORK}/regions_index_pilot.json'
full = {**(json.load(open(pilot, encoding='utf-8')) if os.path.exists(pilot) else {}), **index}
json.dump(full, open(f'{WORK}/regions_index.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
json.dump(dict(sorted(meta.items(), key=lambda kv: -kv[1]['pop'])), open(f'{WORK}/countries.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(len(index), 'countries;', sum(1 for m in meta.values() if m['national_only']), 'national-only')
