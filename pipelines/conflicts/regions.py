"""State/province shapes for conflict countries, in the same format as site/data/regions/<ISO3>.json (election overlay)."""
import json

from shapely.geometry import Polygon, mapping, shape
from shapely.ops import unary_union

from pipelines.map.geo import fix_dateline

# Natural Earth adm0_a3 codes whose admin-1 units belong to one site country (merged in data/countries.json)
NE_CODES = {'SSD': ['SDS'], 'XKX': ['KOS'], 'PSE': ['PSX'], 'SOM': ['SOM', 'SOL'], 'CYP': ['CYP', 'CYN']}


def ne_codes(iso3):
    return NE_CODES.get(iso3, [iso3])


def region_file(features, iso3, name):
    """features: Natural Earth admin-1 features of one country -> {'type','country','features':[{properties:{id,n,c}}]}"""
    geoms = [shape(f['geometry']).buffer(0) for f in features]
    area = sum(g.area for g in geoms)
    tol = 0.03 if area > 150 else 0.02 if area > 20 else 0.01 if area > 2 else 0.004
    out, seen = [], set()
    for i, (f, g) in enumerate(zip(features, geoms)):
        p = f['properties']
        rid = p.get('iso_3166_2') or ''
        if not rid or '-99' in rid or '~' in rid or rid in seen:
            rid = f'{iso3}-{i + 1}'
        seen.add(rid)
        g = unary_union([g]).simplify(tol, preserve_topology=True)
        if g.is_empty:
            continue
        g = fix_dateline(g)
        c0 = g.representative_point()
        gj = json.loads(json.dumps(mapping(g)), parse_float=lambda s: round(float(s), 3))
        if gj['type'] == 'MultiPolygon':  # drop slivers that rounding turned inside-out
            gj['coordinates'] = [q for q in gj['coordinates'] if len(q[0]) >= 4 and not Polygon(q[0]).exterior.is_ccw] or gj['coordinates']
        out.append({'type': 'Feature', 'properties': {'id': rid, 'n': p.get('name') or rid, 'c': [round(c0.x, 3), round(c0.y, 3)]}, 'geometry': gj})
    return {'type': 'FeatureCollection', 'country': name, 'features': out}
