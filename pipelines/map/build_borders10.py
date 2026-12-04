"""Country border lines at Natural Earth 1:10m for the globe (drawn as one vector line mesh).

Usage: python build_borders10.py <ne_10m_admin_0_countries.geojson> <ne_10m_admin_0_disputed_areas.geojson> <site dir>
Every 1:10m country is assigned to an entity of <site>/data/countries.json (by name, else by location),
with the same disputed-area choices as build_countries.py (Crimea with Ukraine, Golan Heights with Syria,
Somaliland/N. Cyprus/Siachen merged). Writes <site>/data/borders10.json: {"q":1000,"lines":[[x0,y0,dx,dy,...],...]}
with coordinates in thousandths of a degree, delta-encoded, and <site>/data/borders-coarse.json, the same at 0.04° for distant views.
"""
import json, sys
from shapely.geometry import shape, Point
from shapely.ops import unary_union, linemerge
from shapely import set_precision

NE, DIS, SITE = sys.argv[1:4]
TOL = 0.006  # degrees (~600 m), shown when zoomed in
COARSE = 0.04  # shown from further out
REN = {'United States of America': 'United States', 'Dem. Rep. Congo': 'DR Congo', 'Central African Rep.': 'Central African Republic', 'Bosnia and Herz.': 'Bosnia and Herzegovina', 'Dominican Rep.': 'Dominican Republic', 'Eq. Guinea': 'Equatorial Guinea', 'S. Sudan': 'South Sudan', 'Solomon Is.': 'Solomon Islands', 'Marshall Is.': 'Marshall Islands', 'N. Mariana Is.': 'Northern Mariana Islands', 'Cayman Is.': 'Cayman Islands', 'Falkland Is.': 'Falkland Islands', 'Faeroe Is.': 'Faroe Islands', 'Cook Is.': 'Cook Islands', 'U.S. Virgin Is.': 'U.S. Virgin Islands', 'British Virgin Is.': 'British Virgin Islands', 'Turks and Caicos Is.': 'Turks and Caicos Islands', 'W. Sahara': 'Western Sahara', 'Fr. Polynesia': 'French Polynesia', 'Fr. S. Antarctic Lands': 'French Southern Lands', 'Heard I. and McDonald Is.': 'Heard and McDonald Islands', 'S. Geo. and the Is.': 'South Georgia', 'St. Vin. and Gren.': 'St. Vincent and the Grenadines', 'Antigua and Barb.': 'Antigua and Barbuda', 'São Tomé and Principe': 'São Tomé and Príncipe', 'Wallis and Futuna Is.': 'Wallis and Futuna', 'Br. Indian Ocean Ter.': 'British Indian Ocean Territory', 'Indian Ocean Ter.': 'Australian Indian Ocean Territories', 'Ashmore and Cartier Is.': 'Ashmore and Cartier Islands', 'eSwatini': 'Eswatini', 'Macedonia': 'North Macedonia',
       'Somaliland': 'Somalia', 'N. Cyprus': 'Cyprus', 'Siachen Glacier': 'India'}
# small 1:10m pieces that the 1:50m map folds into a neighbour
HOSTED = {'Dhekelia', 'Akrotiri', 'Cyprus U.N. Buffer Zone', 'Baikonur', 'USNB Guantanamo Bay', 'Brazilian I.', 'Southern Patagonian Ice Field', 'Bir Tawil'}
cur = {f['properties']['n']: shape(f['geometry']).buffer(0) for f in json.load(open(f'{SITE}/data/countries.json', encoding='utf-8'))['features']}
C, report = {}, []
for f in json.load(open(NE, encoding='utf-8'))['features']:
    n = f['properties']['NAME']; g = shape(f['geometry']).buffer(0)
    t = REN.get(n, n)
    if n in HOSTED:
        p = g.representative_point(); hit = [k for k, v in cur.items() if v.distance(p) < 0.05]
        t = hit[0] if hit else n
        report.append(f'{n} -> {t}')
    C[t] = unary_union([C[t], g]) if t in C else g
D = {f['properties']['BRK_NAME'].lstrip('\ufeff'): shape(f['geometry']).buffer(0) for f in json.load(open(DIS, encoding='utf-8'))['features']}
for piece, frm, to in (('Crimea', 'Russia', 'Ukraine'), ('Golan Heights', 'Israel', 'Syria')):
    C[frm] = C[frm].difference(D[piece]); C[to] = unary_union([C[to], D[piece]]).buffer(0)
lines = unary_union([set_precision(g.boundary, 1e-6) for g in C.values()])
lines = linemerge(lines) if lines.geom_type == 'MultiLineString' else lines
def encode(tol):
    out = []
    for l in getattr(lines, 'geoms', [lines]):
        l = l.simplify(tol)
        q = [(round(x * 1000), round(y * 1000)) for x, y in l.coords]
        q = [p for i, p in enumerate(q) if i == 0 or p != q[i - 1]]
        if len(q) < 2: continue
        flat = list(q[0])
        for (x0, y0), (x1, y1) in zip(q, q[1:]): flat += [x1 - x0, y1 - y0]
        out.append(flat)
    return out
out, coarse = encode(TOL), encode(COARSE)
# two files: the page loads the coarse lines at boot and the 1:10m lines only when the view zooms in
s = json.dumps({'q': 1000, 'lines': out}, separators=(',', ':'))
c = json.dumps({'q': 1000, 'lines': coarse}, separators=(',', ':'))
open(f'{SITE}/data/borders10.json', 'w', encoding='utf-8').write(s)
open(f'{SITE}/data/borders-coarse.json', 'w', encoding='utf-8').write(c)
print('\n'.join(report)); print(len(out), 'lines', sum(len(o) // 2 for o in out), 'points,', len(s) // 1024, 'KB; coarse', sum(len(o) // 2 for o in coarse), 'points,', len(c) // 1024, 'KB')
