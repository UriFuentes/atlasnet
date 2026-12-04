"""Merge helper outputs into /home/claude/atlas/data/election-calendar.json and a readable markdown copy."""
import json, glob, datetime, re
jobs = {r['country']: r for f in glob.glob('/home/claude/cal/jobs/*.json') for r in json.load(open(f))}
C, problems = {}, []
for f in sorted(glob.glob('/home/claude/cal/out/*.json')):
    try: d = json.load(open(f))
    except Exception as e: problems.append(f'{f}: invalid JSON {e}'); continue
    for k, v in d.items():
        if k not in jobs: problems.append(f'unknown country key {k!r} in {f}'); continue
        C[k] = v
missing = sorted(set(jobs) - set(C))
ok = re.compile(r'^\d{4}-\d{2}-\d{2}$')
for k, v in C.items():
    for e in v.get('elections') or []:
        for part in ('last', 'next'):
            for fld in ('date', 'certified', 'earliest', 'latest'):
                x = (e.get(part) or {}).get(fld)
                if x and not ok.match(str(x)): problems.append(f'{k} {e.get("type")} {part}.{fld} not YYYY-MM-DD: {x}')
cal = {'updated': datetime.date.today().isoformat(),
       'purpose': 'Election cycles for every ATLAS country/territory. The monthly refresh runs tools/calendar_status.py on this file '
                  '(plus data/elections/index.json) to find countries whose politics data or results map need updating, then updates '
                  'this file too: move a held election from next to last, add its certification date, and fill the new next date.',
       'fields': {'type': 'legislative | upper house | presidential | governor', 'last.certified': 'date results became official/final (null = not yet)',
                  'next.status': 'scheduled | expected | due by | unscheduled', 'cert_lag_days': 'typical days from vote to certified results'},
       'countries': dict(sorted(C.items()))}
json.dump(cal, open('/home/claude/atlas/data/election-calendar.json', 'w'), ensure_ascii=False, indent=1)
# readable copy, ordered by next election date
rows = []
for k, v in C.items():
    for e in v.get('elections') or []:
        n = e.get('next') or {}; l = e.get('last') or {}
        rows.append((n.get('date') or n.get('latest') or '9999', k, e.get('type'), e.get('body') or '', l.get('date') or '—', l.get('certified') or '—', (n.get('date') or (('by ' + n['latest']) if n.get('latest') else '—')), n.get('status') or '', e.get('term_years') or ''))
rows.sort()
md = ['# ATLAS election calendar', '', f'Updated {cal["updated"]}. Machine-readable copy: `data/election-calendar.json` in the ATLAS artifact; '
      'status checker: `tools/calendar_status.py`.', '', '| Next | Country | Election | Body | Last held | Certified | Status | Term |', '|---|---|---|---|---|---|---|---|']
for nx, k, t, b, l, c, nd, st, term in rows: md.append(f'| {nd} | {k} | {t} | {b} | {l} | {c} | {st} | {term} |')
nolist = sorted(k for k, v in C.items() if not v.get('elections'))
md += ['', f'## No national elections ({len(nolist)})', '', ', '.join(nolist)]
open('/home/claude/cal/election-calendar.md', 'w').write('\n'.join(md))
print('countries', len(C), 'missing', missing[:20], len(missing)); print('problems', len(problems)); print('\n'.join(problems[:30]))
