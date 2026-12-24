"""Split every country into helper jobs: S* (votes due by 2028, unknown or suspended; Sonnet) and H* (later votes; Haiku)."""
import json
from datetime import date
from pathlib import Path

V2 = Path(__file__).resolve().parent
D = V2.parents[2] / 'site/data'
UNINHABITED = {'Antarctica', 'Australian Indian Ocean Territories', 'British Indian Ocean Territory', 'French Southern Lands',
               'Heard and McDonald Islands', 'South Georgia'}
old = json.loads((D / 'election-calendar.json').read_text())['countries']
pol = json.loads((D / 'politics.json').read_text())['countries']
pol = pol if isinstance(pol, dict) else {x['country']: x for x in pol}
held = json.loads((D / 'elections/index.json').read_text())
names = sorted(f['properties']['n'] for f in json.loads((D / 'countries.json').read_text())['features'])
near, later = [], []
for n in names:
    if n in UNINHABITED:
        continue
    o, h = old.get(n, {}), held.get(n, {})
    soon = not o.get('elections')
    for e in o.get('elections', []):
        x, l, t = e.get('next') or {}, (e.get('last') or {}).get('date'), e.get('term_years')
        y = x.get('date') or x.get('latest')
        y = int(y[:4]) if y else int(l[:4]) + int(t) if l and t else 0
        soon |= y <= 2028
    pn = ((pol.get(n, {}).get('elections') or {}).get('next') or {}).get('date') or ''
    soon |= bool(pn) and pn[:4] <= '2028'
    row = {'country': n, 'iso3': o.get('iso3') or h.get('iso3') or {'Tuvalu': 'TUV'}.get(n), 'held': {k: v for k, v in h.items() if k != 'iso3'},
           'politics': {'system': pol.get(n, {}).get('system'), 'chambers': [[c.get('name'), c.get('type'), c.get('total')] for c in pol.get(n, {}).get('chambers', [])],
                        'elections': pol.get(n, {}).get('elections')},
           'old': [{k: e.get(k) for k in ('type', 'body', 'direct', 'term_years', 'last', 'next', 'system_note')} for e in o.get('elections', [])],
           'old_notes': o.get('notes')}
    (near if soon else later).append(row)
(V2 / 'jobs').mkdir(exist_ok=True)
for f in (V2 / 'jobs').glob('*.json'):
    f.unlink()
for tag, rows, size in (('S', near, 7), ('H', later, 8)):
    k = -(-len(rows) // size)
    for i in range(k):  # spread neighbours in the alphabet over jobs so hard cases are shared out
        part = rows[i::k]
        (V2 / 'jobs' / f'{tag}{i + 1:02d}.json').write_text(json.dumps({'today': date.today().isoformat(), 'countries': part}, ensure_ascii=False, indent=1))
    print(tag, len(rows), 'countries', k, 'jobs')
isos = [r['iso3'] for r in near + later]
print('missing iso3', [r['country'] for r in near + later if not r['iso3']], 'duplicates', {i for i in isos if isos.count(i) > 1})
