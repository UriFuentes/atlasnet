"""Builds site/data/resources.json from raw/resources/owid (fetch_owid.py) and, once it exists, trade.json (trade_build.py).
   python3 pipelines/resources/build.py [--raw dir] [--out file]

Per commodity: y = reference year (the newest year with a world total); p = producers {name: [value, share % of world, year]};
r = reserves {name: [value, share %]}, ry; f = refined output, same shape as p; use = fuels only {name: [consumption, year, own output as % of it]}; h = history from Y0 {w: world, c: {name: values}}; t = imports (see trade_build.py).
A producer missing in the reference year keeps its figure from the year before, marked with that year and compared with that
year's world total; anything older is dropped. Nothing is estimated here."""
import argparse, csv, json
from datetime import date
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
Y0 = 2000
AGG = {'World'}


def share(a, b, nd=2):
    """a as % of b; a share too small for nd decimals keeps two digits, so a small producer never reads as zero."""
    x = 100 * a / b
    return round(x, nd) or float(f'{x:.2g}')


def sig(v, n=4):
    if v is None or v == 0:
        return v
    r = float(f'{v:.{n}g}')
    return int(r) if r == int(r) else r


def load(path, names, dropped=None):
    """CSV -> ({name: {year: value}}, {year: world}, {year: 'Other'})"""
    C, W, O = {}, {}, {}
    if not path.exists():
        return C, W, O
    for r in csv.reader(open(path, encoding='utf-8')):
        if r[0] == 'Entity' or r[3] == '':
            continue
        e, iso, y, v = r[0], {'OWID_KOS': 'XKX'}.get(r[1], r[1]), int(r[2]), float(r[3])
        if e == 'World':
            W[y] = v
        elif e == 'Other':
            O[y] = v
        elif iso in names:
            C.setdefault(names[iso], {})[y] = v
        elif len(iso) == 3 and v and dropped is not None and y >= Y0:
            dropped.add(f'{e} ({iso})')
    return C, W, O


def shares(C, W, y):
    """{name: [value, share, year]} for the reference year, falling back one year; zero output is left out"""
    out = {}
    for n, s in C.items():
        for k in (y, y - 1):
            if k in s:
                if s[k] > 0:
                    out[n] = [sig(s[k]), share(s[k], W[k]) if W.get(k) else None, k]
                break
    return dict(sorted(out.items(), key=lambda t: -(t[1][1] or 0)))


def fuel_use(P, U):
    """{name: [consumption, year, own output as % of consumption]}: latest year with both figures. Not a trade balance: the gap
    can also be stocks (China's coal output is above its use while it is the largest importer)"""
    out = {}
    last = max((y for s in U.values() for y in s), default=None)
    for n, s in U.items():
        y = next((k for k in (last, last - 1) if k in s and k in P.get(n, {})), None)
        if y and s[y] > 0:
            out[n] = [sig(s[y]), y, share(P[n][y], s[y], 1)]
    return dict(sorted(out.items(), key=lambda t: -t[1][0]))


def commodity(c, raw, names, dropped):
    P, W, O = load(raw / f"{c['id']}-prod.csv", names, dropped)
    y = max(W)
    d = {'id': c['id'], 'n': c['n'], 'g': c['g'], 'unit': c['unit'], 'stage': c['stage'], 'y': y, 'world': sig(W[y]), 'p': shares(P, W, y)}
    if O.get(y):
        d['other'] = round(100 * O[y] / W[y], 2)
    last = max([y] + [v[2] for v in d['p'].values()])
    yrs = range(Y0, last + 1)
    d['h'] = {'w': [sig(W.get(k)) for k in yrs], 'c': {n: [sig(P[n].get(k)) for k in yrs] for n in d['p']}}
    R, RW, _ = load(raw / f"{c['id']}-res.csv", names)
    if RW:
        ry = max(RW)
        d['ry'] = ry
        d['r'] = {n: v[:2] for n, v in shares({n: {k: v for k, v in s.items() if k == ry} for n, s in R.items()}, RW, ry).items()}
    F, FW, _ = load(raw / f"{c['id']}-refined.csv", names)
    if F:
        # some refined series have no world total: then the sum of the listed countries stands in for it, and fsum says so
        fy = max(k for s in F.values() for k in s)
        if not FW.get(fy):
            for k in (fy, fy - 1):
                if not FW.get(k):
                    FW[k] = sum(s.get(k, 0) for s in F.values())
            d['fsum'] = True
        d['fy'], d['f'] = fy, shares(F, FW, fy)
    if 'use' in c:
        U, _, _ = load(raw / f"{c['id']}-use.csv", names)
        d['use'] = fuel_use(P, U)
    wh = [n for n in c.get('withheld', []) if n not in d['p']]
    if wh:
        d['wh'] = wh
    d['hsn'] = c['hsn']
    return d


def add_trade(d, T, names):
    """imports: {importer: [US$ million, share % of all reported imports, year, [[supplier, share %], ...], share % without a stated origin (only when 1% or more)]}"""
    if not T:
        return
    tot = sum(r['usd'] for r in T.values())
    d['t'] = {names[i]: [sig(r['usd'] / 1e6), share(r['usd'], tot), r['y'], [[names.get(s, s), v] for s, v in r['s']], *([r['u']] if r.get('u') else [])]
              for i, r in sorted(T.items(), key=lambda t: -t[1]['usd']) if i in names}


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--raw', default=ROOT / 'raw/resources/owid', type=Path)
    a.add_argument('--trade', default=HERE / 'trade.json', type=Path)
    a.add_argument('--out', default=ROOT / 'site/data/resources.json', type=Path)
    a = a.parse_args()
    reg = json.loads((HERE / 'commodities.json').read_text())
    names = {x['iso3']: x['name'] for x in json.loads((ROOT / 'pipelines/economy/countries_iso.json').read_text())}
    trade = json.loads(a.trade.read_text()) if a.trade.exists() else {}
    dropped, out = set(), []
    for c in reg['commodities']:
        d = commodity(c, a.raw, names, dropped)
        add_trade(d, trade.get('c', {}).get(c['id']), names)
        out.append(d)
    doc = {'updated': date.today().isoformat(), 'y0': Y0, 'groups': reg['groups'], 'tradeUpdated': trade.get('updated'), 'commodities': out}
    a.out.write_text(json.dumps(doc, ensure_ascii=False, separators=(',', ':')))
    print(f"{len(out)} commodities, {a.out.stat().st_size // 1024} KB, trade for {sum('t' in d for d in out)}; not on the map: {sorted(dropped) or 'none'}")


if __name__ == '__main__':
    main()
