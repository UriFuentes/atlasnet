import json, sys, os
sys.stdout.reconfigure(encoding='utf-8')
f = sys.argv[1]; errs = []; warn = []
try: d = json.load(open(f, encoding='utf-8'))
except Exception as e: print('INVALID JSON:', e); sys.exit(1)
idx = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'regions_index.json'), encoding='utf-8'))
a3 = d.get('iso3'); ids = {r['id'] for r in idx.get(a3, {}).get('regions', [])}
if a3 not in idx: errs.append('iso3 must be one of the job countries')
if not d.get('legislative') and not d.get('presidential'): warn.append('no elections at all: make sure legislative_reason / presidential_reason explain why')
for k in ('legislative', 'presidential'):
    e = d.get(k)
    if e is None:
        if not d.get(k + '_reason'): errs.append(f'{k} is null: add {k}_reason')
        continue
    for fld in ('name', 'date', 'national', 'sources'):
        if not e.get(fld): errs.append(f'{k}.{fld} missing')
    if 'regions' not in e: errs.append(f'{k}.regions missing (use {{}} when there are no regional results)')
    shorts = [p.get('short') for p in e.get('national') or []]
    if len(set(shorts)) != len(shorts): errs.append(f'{k}: duplicate shorts in national')
    for p in e.get('national') or []:
        if not isinstance(p.get('pct'), (int, float)): errs.append(f'{k}: national entry without numeric pct: {p.get("short")}')
    tot = sum(p.get('pct') or 0 for p in e.get('national') or [] if isinstance(p.get('pct'), (int, float)))
    if e.get('national') and not 95 <= tot <= 101.5: warn.append(f'{k}: national pct sums to {tot:.1f}')
    regs = e.get('regions') or {}
    if not ids and regs: errs.append(f'{k}: this country is national-only: regions must be {{}}')
    bad = [r for r in regs if r not in ids]
    if bad: errs.append(f'{k}: unknown region ids {bad[:8]}')
    miss = [r for r in ids if r not in regs]
    if ids and miss: warn.append(f'{k}: {len(miss)} of {len(ids)} regions missing, e.g. {miss[:6]} (explain in notes)')
    for rid, r in regs.items():
        res = r.get('results') or []
        s = sum(x.get('pct') or 0 for x in res)
        if not res: errs.append(f'{k}.{rid}: no results')
        elif not 90 <= s <= 101.5: warn.append(f'{k}.{rid}: pct sums to {s:.1f}')
        u = [x.get('short') for x in res if x.get('short') not in shorts]
        if u: errs.append(f'{k}.{rid}: shorts not in national {u[:4]}')
print('ERRORS:' if errs else 'OK', *errs, sep='\n  ')
if warn: print('WARNINGS:', *warn, sep='\n  ')
