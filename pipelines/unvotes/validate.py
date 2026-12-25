"""Checks site/data/unvotes (or the folder given) before it ships: python3 pipelines/unvotes/validate.py [folder]. Prints sizes, exits 1 on errors."""
import gzip
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
P5 = {'China', 'Republic of China', 'France', 'Russia', 'United Kingdom', 'United States'}
DATE = re.compile(r'^(19|20)\d\d-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$')


def validate(folder, names):
    errs, load = [], lambda n: json.loads((folder / n).read_text(encoding='utf-8'))
    meta, rows = load('meta.json'), load('index.json')
    M, votes, where = meta['members'], {}, {}
    if len(list(folder.iterdir())) > 20:
        errs.append('more than 20 files')
    lines = (folder / 'index.json').read_text(encoding='utf-8').strip().split('\n')
    if lines[0] != '[' or lines[-1] != ']' or len(lines) != len(rows) + 2:
        errs.append('index.json: not one vote per line')
    for n, lab in M:
        if n is not None and n not in names:
            errs.append(f'member {n!r} is not on the map')
    end = ''
    for f, a, b, k in meta['chunks']:
        c = load(f)
        if len(c) != k or a <= end:
            errs.append(f'{f}: count or dates overlap')
        end = b
        for i, s in c.items():
            votes[i], where[i] = s, (a, b)
    ix = {lab: i for i, (n, lab) in enumerate(M)}
    prev, ids = '9999', set()
    for r in rows:
        i, body, d, no, dr, mtg, ses, t, ag, tally, sub, veto, tot, link = r
        w = f'{"SC" if body else "GA"} {no or dr} {d}'
        if i in ids:
            errs.append(f'{w}: duplicate id {i}')
        ids.add(i)
        if not DATE.match(d) or d > prev:
            errs.append(f'{w}: date or order')
        prev = d
        if not t:
            errs.append(f'{w}: no title')
        if not no and not veto:
            errs.append(f'{w}: no resolution number')
        s = votes.get(i)
        if s is None or len(s) != len(M) or set(s) - set('YNAX-?'):
            errs.append(f'{w}: bad vote string')
            continue
        if not where[i][0] <= d <= where[i][1]:
            errs.append(f'{w}: in the wrong file')
        if [s.count(k) for k in 'YNAX'] != tally:
            errs.append(f'{w}: tally {tally} differs from the vote string')
        if body and sum(k != '-' for k in s) > (11 if d < '1966-01-01' else 15):
            errs.append(f'{w}: too many Council members')
        if '?' in s and not veto:
            errs.append(f'{w}: unknown votes outside a veto')
        for v in veto or []:
            if M[v][1] not in P5 or s[v] != 'N':
                errs.append(f'{w}: {M[v][1]} cannot have cast this veto')
        if max([*sub, -1]) >= len(meta['subjects']) or ag >= len(meta['agendas']):
            errs.append(f'{w}: bad subject or agenda index')
        # seats: see SEATS in build.py
        for lab, bad in (('China', d < '1971-10-25'), ('Republic of China', d >= '1971-10-25'), ('Yemen', d < '1990-05-22'), ('Democratic Yemen', d >= '1990-05-22'),
                         ('German Democratic Republic', d >= '1990-10-03'), ('Czechoslovakia', d >= '1993-01-01'), ('Czechia', d < '1993-01-01'), ('Slovakia', d < '1993-01-01'),
                         ('Serbia', d < '2000-11-01'), ('Yugoslavia', d >= '2000-11-01'), ('South Sudan', d < '2011-07-09')):
            if bad and lab in ix and s[ix[lab]] != '-':
                errs.append(f'{w}: {lab} cannot have voted then')
        if not body and d >= '2011-07-14' and sum(k != '-' for k in s) > 193:
            errs.append(f'{w}: {sum(k != "-" for k in s)} members, more than 193')
    if ids != set(votes):
        errs.append('index.json and the vote files hold different votes')
    if meta['n'] != [sum(r[1] == b for r in rows) for b in (0, 1)]:
        errs.append('meta.n is wrong')
    return errs


def main():
    folder = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'site/data/unvotes'
    names = {f['properties']['n'] for f in json.loads((ROOT / 'site/data/countries.json').read_text())['features']}
    errs = validate(folder, names)
    raw = gz = 0
    for p in sorted(folder.iterdir()):
        b = p.read_bytes()
        z = len(gzip.compress(b))
        raw, gz = raw + len(b), gz + z
        print(f'{p.name:12} {len(b) / 1024:8.0f} KB {z / 1024:8.0f} KB gzipped')
    print(f'{"total":12} {raw / 1024:8.0f} KB {gz / 1024:8.0f} KB gzipped')
    print('\n'.join(errs[:60]) or 'OK')
    sys.exit(bool(errs))


if __name__ == '__main__':
    main()
