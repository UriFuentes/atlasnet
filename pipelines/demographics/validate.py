"""Checks site/data/demographics.json; with the raw downloads present also compares it with the source.
   python3 -m pipelines.demographics.validate [file] [raw dir] ; exit 1 on errors."""
import json, sys
from pathlib import Path
from pipelines.demographics.build import ALIAS, DIV, KEY, REGIONS, REGIONS_URB, Y0, read
from pipelines.demographics.fetch import RAW, ROOT, SLUGS
RANGE = {'age': (10, 75), 'fert': (.4, 9.5), 'urb': (0, 100), 'pop': (100, 1.2e10)}


def unpack(r, k):
    """[value per year from Y0], or None"""
    v = r.get(KEY[k])
    if not v:
        return None
    m = None
    if k == 'pop':
        m, v = v[0], v[1:]
    out, t = [], 0
    for x in v:
        t += x
        out.append(t * m if m else t / DIV[k])
    return out


def check(d, names):
    E = [f'{n} is not on the map' for n in d['countries'] if n not in names]
    M = d['series']
    for k, m in M.items():
        if not Y0 < m['est'] < m['end']:
            E.append(f'{k}: estimates end {m["est"]}, series ends {m["end"]}')
    for n, r in [*d['countries'].items(), *d['regions'].items()]:
        for k in KEY:
            v = unpack(r, k)
            if v is None:
                continue
            if len(v) != M[k]['end'] - Y0 + 1:
                E.append(f'{n} {k}: {len(v)} years')
            lo, hi = RANGE[k]
            if min(v) < lo or max(v) > hi:
                E.append(f'{n} {k}: {min(v)} to {max(v)}')
            if any(x != int(x) for x in r[KEY[k]]):
                E.append(f'{n} {k}: not whole steps')
        if 'p' in r:
            y, p = r['pk']
            if abs(unpack(r, 'pop')[y - Y0] - p) > r['p'][0]:
                E.append(f'{n}: peak {p} in {y} is not in the series')
    W = {k: unpack(d['regions']['World'], k) for k in KEY}
    reg = [r for n, r in d['regions'].items() if n != 'World']
    RP, RU, CP = [unpack(r, 'pop') for r in reg], [unpack(r, 'urb') for r in reg], [unpack(r, 'pop') for r in d['countries'].values() if 'p' in r]
    for i in range(len(W['pop'])):
        y = Y0 + i
        if abs(sum(p[i] for p in RP) / W['pop'][i] - 1) > .0005:
            E.append(f'{y}: the regions do not add up to the world population')
        s = sum(p[i] for p in CP) / W['pop'][i]
        if not .997 < s <= 1.0005:  # a few areas with rows of their own (Reunion, Gibraltar ...) are not on the map
            E.append(f'{y}: countries add up to {s:.2%} of the world population')
        if i < len(W['urb']) and abs(sum(u[i] * p[i] for u, p in zip(RU, RP)) / W['pop'][i] - W['urb'][i]) > .1:
            E.append(f'{y}: the regions do not give the world urban share')
    return E


def compare(d, raw):
    """every stored value against the CSV: off by at most half a step"""
    E, n = [], 0
    for k, slug in SLUGS.items():
        S, est, end = read(raw, slug)
        if (est, end) != (d['series'][k]['est'], d['series'][k]['end']):
            E.append(f'{k}: the source now runs to {est} / {end}')
        for name, r in [*((ALIAS.get(c, c), r) for c, r in d['countries'].items()), *(((REGIONS_URB if k == 'urb' else REGIONS)[c], r) for c, r in d['regions'].items())]:
            v = unpack(r, k)
            if (v is None) != (name not in S):
                E.append(f'{name} {k}: in one of source and file only')
            if v is None:
                continue
            tol = (r['p'][0] if k == 'pop' else 1 / DIV[k]) * .5001
            for i, x in enumerate(v):
                n += 1
                if abs(x - S[name][Y0 + i]) > tol:
                    E.append(f'{name} {k} {Y0 + i}: {x} here, {S[name][Y0 + i]} in the source')
    return E, n


if __name__ == '__main__':
    p = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'site/data/demographics.json'
    raw = Path(sys.argv[2]) if len(sys.argv) > 2 else RAW
    d = json.loads(p.read_text())
    E = check(d, set(json.loads((ROOT / 'site/data/country-names.json').read_text())))
    if all((raw / f'{s}.zip').exists() for s in SLUGS.values()):
        e, n = compare(d, raw)
        E += e
        print(f'{n} values compared with the source')
    print('\n'.join(E[:40]) or f"OK: {len(d['countries'])} countries and territories")
    sys.exit(1 if E else 0)
