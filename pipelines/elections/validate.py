import json, sys
f = sys.argv[1]; errs = []; warn = []
try: d = json.load(open(f))
except Exception as e: print('INVALID JSON:', e); sys.exit(1)
idx = json.load(open('/home/claude/elec/regions_index.json'))
a3 = d.get('iso3'); ids = {r['id'] for r in idx.get(a3, {}).get('regions', [])}
if a3 not in idx: errs.append('iso3 must be one of the job countries')
for k in ('legislative', 'presidential'):
    e = d.get(k)
    if e is None:
        if k == 'presidential' and not d.get('presidential_reason'): warn.append('presidential is null: add presidential_reason')
        if k == 'legislative': errs.append('legislative missing')
        continue
    for fld in ('name', 'date', 'national', 'regions', 'sources'):
        if not e.get(fld): errs.append(f'{k}.{fld} missing')
    shorts = {p.get('short') for p in e.get('national') or []}
    tot = sum(p.get('pct') or 0 for p in e.get('national') or [])
    if e.get('national') and not 95 <= tot <= 101.5: warn.append(f'{k}: national pct sums to {tot:.1f}')
    regs = e.get('regions') or {}
    bad = [r for r in regs if r not in ids]
    if bad: errs.append(f'{k}: unknown region ids {bad[:8]}')
    miss = [r for r in ids if r not in regs]
    if miss: warn.append(f'{k}: {len(miss)} regions missing, e.g. {miss[:6]}')
    for rid, r in regs.items():
        res = r.get('results') or []
        s = sum(x.get('pct') or 0 for x in res)
        if not res: errs.append(f'{k}.{rid}: no results')
        elif not 90 <= s <= 101.5: warn.append(f'{k}.{rid}: pct sums to {s:.1f}')
        u = [x.get('short') for x in res if x.get('short') not in shorts]
        if u: errs.append(f'{k}.{rid}: shorts not in national {u[:4]}')
print('ERRORS:' if errs else 'OK', *errs, sep='\n  ')
if warn: print('WARNINGS:', *warn, sep='\n  ')
