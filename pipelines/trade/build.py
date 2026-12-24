"""Chokepoint facts -> site/data/chokepoints.json (Trade routes mode; the traffic figures are in traffic.py, the lanes in lanes.mjs).

  python3 pipelines/trade/build.py        (from the repo root; sources are cached in raw/trade/, delete to fetch again)

Sources
- Dependence and share of world sea trade: Verschuur, Lumma and Hall (2025), Nature Communications, data on Zenodo (CC BY 4.0). Modelled from
  2022 trade data. Shares are computed as in the paper's notebook: value through the chokepoint / value of sea trade, imports + exports.
- Oil and LNG: US EIA, World Oil Transit Chokepoints, March 2026 edition (public domain), read from github.com/datasets/oil-chokepoints.
- Location and main cargo groups: IMF PortWatch, read from github.com/datasets/shipping-chokepoints.
Standard library only."""
import csv, json, os, urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
RAW = os.path.join(ROOT, 'raw/trade')
DOI = 'https://doi.org/10.5281/zenodo.19663059'
EIA = 'https://www.eia.gov/international/analysis/special-topics/World_Oil_Transit_Chokepoints'
PW = 'https://portwatch.imf.org/datasets/fa9a5800b0ee4855af8b2944ab1e07af'
URLS = {
    'import.csv': 'https://zenodo.org/api/records/19663059/files/country_import_dependency.csv/content',
    'export.csv': 'https://zenodo.org/api/records/19663059/files/country_export_dependency.csv/content',
    'flows.csv': 'https://raw.githubusercontent.com/datasets/oil-chokepoints/main/data/chokepoint-flows.csv',
    'chokepoints.csv': 'https://raw.githubusercontent.com/datasets/shipping-chokepoints/main/data/chokepoints.csv'}
PERIOD = {'2025-H1': 'first half of 2025', 'FY2025': 'fiscal year 2025'}


def rows(name):
    path = os.path.join(RAW, name)
    if not os.path.exists(path):
        os.makedirs(RAW, exist_ok=True)
        with urllib.request.urlopen(URLS[name], timeout=90) as r, open(path, 'wb') as f:
            f.write(r.read())
    with open(path, encoding='utf-8') as f:
        return list(csv.DictReader(f))


def dependence(imp, exp, names):
    """-> ({canal: {country: [total, imports, exports] %}}, {canal: world share %}); a flow above 100% is an error in the source: left empty."""
    sea, via = {}, {}
    for i, R in enumerate((imp, exp)):
        for r in R:
            sea.setdefault(r['iso3'], [0, 0])[i] = float(r['v_sea_predict'])
            via.setdefault(r['canal'], {}).setdefault(r['iso3'], [0, 0])[i] = float(r['v_canal'])
    world = sum(map(sum, sea.values()))
    pc = lambda a, b: round(100 * a / b, 1) if b and a <= b else None
    dep = {c: {names[k]: [pc(sum(v), sum(sea[k])), pc(v[0], sea[k][0]), pc(v[1], sea[k][1])]
               for k, v in ((k, D.get(k, [0, 0])) for k in sea) if k in names} for c, D in via.items()}
    ws = {c: 100 * sum(map(sum, D.values())) / world for c, D in via.items()}
    return dep, {c: round(v, 1 if v >= .1 else 2) for c, v in ws.items()}


def main():
    gates = json.load(open(os.path.join(ROOT, 'pipelines/trade/gates.json'), encoding='utf-8'))['gates']
    eco = json.load(open(os.path.join(ROOT, 'site/data/economy.json'), encoding='utf-8'))['countries']
    shapes = {f['properties']['n'] for f in json.load(open(os.path.join(ROOT, 'site/data/countries.json'), encoding='utf-8'))['features']}
    names = {v['iso3']: n for n, v in eco.items() if v.get('iso3') and n in shapes}
    dep, world = dependence(rows('import.csv'), rows('export.csv'), names)
    flow = {(r['route'], r['period'], r['product']): r['value'] for r in rows('flows.csv')}
    cargo = {int(r['chokepoint_id']): [r[f'top_industry_{i}'] for i in (1, 2, 3) if r[f'top_industry_{i}']] for r in rows('chokepoints.csv')}
    pts = []
    for g in gates:
        k = g.get('dep', g['name'])
        p = {x: g[x] for x in ('id', 'name', 'where', 'lat', 'lng', 'alias')}
        p['share'] = {'v': world[k], 'year': 2022, 'src': DOI}
        p['dep'] = dep[k]
        if g.get('eia'):
            t = 'FY2025' if g['id'] == 'panama' else '2025-H1'
            v = float(flow[g['eia'], t, 'total_oil'])
            p['oil'] = {'v': v, 'period': PERIOD[t], 'src': EIA}
            if t == '2025-H1':
                p['oil']['pct'] = round(100 * v / float(flow['World maritime oil trade', t, 'total_oil']))
            if g.get('eiaNote'):
                p['oil']['note'] = g['eiaNote']
            gas = flow.get(('Suez Canal' if g['id'] == 'suez' else g['eia'], t, 'lng'))
            if gas:
                p['gas'] = {'v': float(gas), 'period': PERIOD[t], 'src': EIA}
        p['cargo'] = cargo[g['pw']]
        pts.append(p)
    pts.sort(key=lambda p: -p['share']['v'])
    d = {'updated': '2026-12-24', 'depYear': 2022, 'depSrc': DOI,
         'depNote': 'Model estimates from 2022 trade data, by value, as a share of each country’s sea trade. A shipment can pass several chokepoints.',
         'sources': [{'name': 'Dependence: Verschuur, Lumma and Hall 2025', 'url': 'https://www.nature.com/articles/s41467-025-65403-w'},
                     {'name': 'Dependence data (Zenodo, CC BY 4.0)', 'url': DOI},
                     {'name': 'Ship traffic: IMF PortWatch', 'url': 'https://portwatch.imf.org/'},
                     {'name': 'Cargo groups: IMF PortWatch', 'url': PW},
                     {'name': 'Oil and gas: US EIA, March 2026', 'url': EIA},
                     {'name': 'Lanes: Eurostat searoute (EUPL-1.2)', 'url': 'https://github.com/eurostat/searoute'}],
         'points': pts}
    out = os.path.join(ROOT, 'site/data/chokepoints.json')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, separators=(',', ':'))
    for p in pts:
        top = sorted((r for r in p['dep'].items() if r[1][0] is not None), key=lambda r: -r[1][0])[:4]
        print(f"{p['id']:10s} {p['share']['v']:5.1f}%  oil {p.get('oil', {}).get('v', '-')}  " + ', '.join(f'{n} {v[0]:.0f}' for n, v in top))
    print(os.path.getsize(out), 'bytes,', len(pts[0]['dep']), 'countries')


if __name__ == '__main__':
    main()
