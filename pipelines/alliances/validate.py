"""Checks site/data/alliances.json (or a merged dict) before it ships."""
import json, pathlib, re, sys

STATUSES = {'member', 'observer', 'partner', 'suspended'}
DATE = re.compile(r'^\d{4}(-\d{2}(-\d{2})?)?$')


def year(s):
    return int(str(s)[:4])


def validate(data, names):
    errs = []
    for g in data.get('groups', []):
        gid = g.get('id', '?')
        for k in ('purpose', 'purposeSrc', 'founded'):
            if not g.get(k):
                errs.append(f'{gid}: missing {k}')
        periods = {}
        for i, r in enumerate(g.get('members', [])):
            w = f"{gid}[{i}] {r.get('n')}"
            if r.get('n') not in names:
                errs.append(f'{w}: unknown country name {r.get("n")!r}')
            if r.get('status') not in STATUSES:
                errs.append(f'{w}: bad status {r.get("status")!r}')
            if not str(r.get('src') or '').startswith('http'):
                errs.append(f'{w}: missing src')
            f, t = r.get('from'), r.get('to')
            if not f or not DATE.match(str(f)) or (t is not None and not DATE.match(str(t))):
                errs.append(f'{w}: bad dates {f!r}..{t!r}'); continue
            if t is not None and str(t) <= str(f):
                errs.append(f'{w}: from {f} is not before to {t}')
            periods.setdefault((r.get('n'), r.get('status')), []).append((str(f), str(t) if t else '9999'))
        for (n, s), ps in periods.items():
            ps.sort()
            for (a0, a1), (b0, b1) in zip(ps, ps[1:]):
                if b0 < a1:
                    errs.append(f'{gid}: {n} has overlapping {s} periods {a0}..{a1} and {b0}..{b1}')
        hub = g.get('hub')
        if hub and not any(r.get('n') == hub and r.get('status') == 'member' for r in g.get('members', [])):
            errs.append(f'{gid}: hub {hub} is not a member')
        for k in ('psc', 'treaties'):
            for r in g.get(k) or []:
                if not str(r.get('src') or '').startswith('http'):
                    errs.append(f'{gid}: {k} entry without src: {r}')
        for s, d in (g.get('statusDefs') or {}).items():
            if s not in STATUSES or not d.get('text') or not str(d.get('src') or '').startswith('http'):
                errs.append(f'{gid}: bad statusDefs[{s}]')
    for t, p in (data.get('territories') or {}).items():
        if t not in names or p not in names:
            errs.append(f'territories: {t} -> {p} not both in countries.json')
    return errs


if __name__ == '__main__':
    root = pathlib.Path(__file__).resolve().parents[2]
    names = {f['properties']['n'] for f in json.loads((root / 'site/data/countries.json').read_text(encoding='utf-8'))['features']}
    e = validate(json.loads(pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else root / 'site/data/alliances.json').read_text(encoding='utf-8')), names)
    print('\n'.join(e) or 'OK'); sys.exit(1 if e else 0)
