"""Checks site/data/resources.json. python3 pipelines/resources/validate.py [file] ; exit 1 on errors."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]


def check(d, names, year):
    E = []
    ids = [c['id'] for c in d['commodities']]
    if len(set(ids)) != len(ids):
        E.append('duplicate commodity id')
    for c in d['commodities']:
        i = c['id']
        for k in ('p', 'r', 'f', 'use', 't'):
            E += [f'{i}.{k}: {n} is not on the map' for n in c.get(k, {}) if n not in names]
        if not c['p']:
            E.append(f'{i}: no producers')
        if not year - 2 <= c['y'] <= year:
            E.append(f"{i}: reference year {c['y']}")
        E += [f'{i}: {n} output from {v[2]}' for n, v in c['p'].items() if v[2] not in (c['y'], c['y'] - 1) or v[0] <= 0]
        s = sum(v[1] or 0 for v in c['p'].values()) + c.get('other', 0)
        if not 90 <= s <= 106:
            E.append(f'{i}: producer shares add up to {s:.1f}%')
        n = len(c['h']['w'])
        E += [f'{i}: history of {k} has {len(v)} years, world {n}' for k, v in c['h']['c'].items() if len(v) != n]
        t = c.get('t')
        if t:
            a = sum(v[1] for v in t.values())
            if not 98 <= a <= 102:
                E.append(f'{i}: import shares add up to {a:.1f}%')
            for n, v in t.items():
                if sum(x[1] for x in v[3]) > 100.6 or [x[1] for x in v[3]] != sorted((x[1] for x in v[3]), reverse=True):
                    E.append(f'{i}: suppliers of {n} wrong ({v[3]})')
                E += [f'{i}: supplier {x[0]} of {n} is not on the map' for x in v[3] if x[0] not in names]
    return E


if __name__ == '__main__':
    p = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'site/data/resources.json'
    d = json.loads(p.read_text())
    names = {f['properties']['n'] for f in json.loads((ROOT / 'site/data/countries.json').read_text())['features']}
    E = check(d, names, int(d['updated'][:4]))
    print('\n'.join(E) or f"OK: {len(d['commodities'])} commodities, trade for {sum('t' in c for c in d['commodities'])}")
    sys.exit(bool(E))
