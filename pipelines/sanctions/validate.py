"""Checks a merged sanctions dict (or site/data/sanctions.json) before it ships."""
import datetime, json, pathlib, re, sys

MEASURES = {'arms', 'assets', 'travel', 'trade', 'finance', 'embargo'}
SENDERS = {'un', 'eu', 'us'}
DATE = re.compile(r'^\d{4}(-(0[1-9]|1[0-2])(-(0[1-9]|[12]\d|3[01]))?)?$')
FIRST_YEAR = 1990


def http(u):
    return str(u or '').startswith('http')


def validate(data, names, today=None):
    today = today or datetime.date.today().isoformat()
    errs, ids, spans = [], set(), {}
    if {s.get('id') for s in data.get('senders', [])} != SENDERS:
        errs.append('senders: need exactly un, eu, us')
    for s in data.get('senders', []):
        if not s.get('purpose') or not http(s.get('purposeSrc')):
            errs.append(f"{s.get('id')}: missing purpose or purposeSrc")
    for r in data.get('regimes', []):
        w = r.get('id', '?')
        if w in ids:
            errs.append(f'{w}: duplicate id')
        ids.add(w)
        if r.get('by') not in SENDERS:
            errs.append(f"{w}: bad sender {r.get('by')!r}")
        if r.get('n') not in names:
            errs.append(f"{w}: unknown country name {r.get('n')!r}")
        if not r.get('title'):
            errs.append(f'{w}: missing title')
        if set(r.get('measures') or []) - MEASURES:
            errs.append(f"{w}: bad measures {r['measures']}")
        if not http(r.get('src')):
            errs.append(f'{w}: missing src')
        f, t = r.get('from'), r.get('to')
        if not DATE.match(str(f)) or (t is not None and not DATE.match(str(t))):
            errs.append(f'{w}: bad dates {f!r}..{t!r}')
            continue
        if f > today or (t and t > today):
            errs.append(f'{w}: date in the future')
        if t is not None:
            if t <= f:
                errs.append(f'{w}: from {f} is not before to {t}')
            if int(t[:4]) < FIRST_YEAR:
                errs.append(f'{w}: ended before {FIRST_YEAR}')
            if not http(r.get('endSrc')):
                errs.append(f'{w}: ended without endSrc')
        spans.setdefault((r.get('by'), r.get('n'), r.get('title')), []).append((f, t or '9999'))
    for k, ps in spans.items():
        ps.sort()
        for (a0, a1), (b0, b1) in zip(ps, ps[1:]):
            if b0 < a1:
                errs.append(f'{k}: overlapping periods {a0}..{a1} and {b0}..{b1}')
    for t in data.get('themes', []):
        if t.get('by') not in SENDERS or not t.get('name') or not http(t.get('src')):
            errs.append(f'theme without sender, name or src: {t}')
    return errs


if __name__ == '__main__':
    root = pathlib.Path(__file__).resolve().parents[2]
    names = {f['properties']['n'] for f in json.loads((root / 'site/data/countries.json').read_text(encoding='utf-8'))['features']}
    e = validate(json.loads(pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else root / 'site/data/sanctions.json').read_text(encoding='utf-8')), names)
    print('\n'.join(e) or 'OK')
    sys.exit(1 if e else 0)
