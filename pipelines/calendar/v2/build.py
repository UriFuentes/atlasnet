"""Merge the helper files (v2/out/*.json) into site/data/election-calendar.json and the readable copy election-calendar.md.

Usage: python3 pipelines/calendar/v2/build.py [--partial] [--site site]
Stops on any validation problem or missing country; --partial keeps the old entry for countries without a new file (work in progress only).
"""
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate as V  # noqa: E402

NOBODY = 'No permanent population: nobody votes here.'
UNINHABITED = {'Antarctica', 'Australian Indian Ocean Territories', 'British Indian Ocean Territory', 'French Southern Lands',
               'Heard and McDonald Islands', 'South Georgia'}
KEEP = ('type', 'body', 'direct', 'term_years', 'system_note', 'last', 'next', 'cert_lag_days', 'results_url', 'note')


def clean(d):
    els = []
    for x in d['elections']:
        e = {k: x.get(k) for k in KEEP}
        e['next'] = {k: v for k, v in (x.get('next') or {}).items() if v not in (None, [], '')}
        e['last'] = {k: v for k, v in (x.get('last') or {}).items() if v not in (None, [], '')} or None
        els.append({k: v for k, v in e.items() if v is not None})
    out = {'iso3': d['iso3'], 'system': d.get('system'), 'elections': els, 'sources': d['sources'], 'checked': d['checked']}
    if d.get('none_reason'):
        out['none_reason'] = d['none_reason']
    return out


def when(e):
    n = e['next']
    return n.get('date') or n.get('latest') or '9999'


def markdown(cal):
    rows = sorted(((when(e), k, e) for k, c in cal['countries'].items() for e in c['elections'] if 'status' in (e.get('next') or {})), key=lambda r: (r[0], r[1], r[2]['type']))
    md = ['# ATLAS election calendar', '', f'Updated {cal["updated"]}. Built by `pipelines/calendar/v2/build.py` from `v2/out/`; do not edit by hand.', '',
          '| Next | Country | Election | Body | Status | Last held | Source |', '|---|---|---|---|---|---|---|']
    for w, k, e in rows:
        n = e['next']
        d = n.get('date') or ('by ' + n['latest'] if n.get('latest') else '—')
        src = f'[{n["sourceType"]}]({n["source"]})' if n.get('source') and n.get('sourceType') else '—'
        md.append(f'| {d} | {k} | {e["type"]}{"" if e.get("direct", True) else " (indirect)"} | {e["body"]} | {n["status"]} | {(e.get("last") or {}).get("date", "—")} | {src} |')
    none = sorted((k, c.get('none_reason') or '') for k, c in cal['countries'].items() if not c['elections'])
    md += ['', f'## No elections ({len(none)})', ''] + [f'- **{k}**: {r}' for k, r in none]
    return '\n'.join(md) + '\n'


def main(argv):
    partial = '--partial' in argv
    site = Path(argv[argv.index('--site') + 1]) if '--site' in argv else V.ROOT / 'site'
    names = {f['properties']['n'] for f in json.loads((V.ROOT / 'site/data/countries.json').read_text())['features']}
    today = date.today()
    dest = site / 'data/election-calendar.json'
    old = json.loads(dest.read_text())['countries']
    got, bad = {}, []
    for f in sorted((V.V2 / 'out').glob('*.json')):
        d = json.loads(f.read_text())
        errs = V.check(d, names, today)
        bad += [f'{f.stem}: {m}' for m in errs]
        if not errs:
            got[d['country']] = clean(d)
    for n in UNINHABITED:
        got.setdefault(n, {'iso3': old.get(n, {}).get('iso3'), 'system': 'Uninhabited territory', 'elections': [], 'sources': [], 'none_reason': NOBODY, 'checked': today.isoformat()})
    missing = sorted(names - set(got))
    if partial:
        print('\n'.join(['kept the old entry: ' + m for m in bad]))
        got.update({n: old[n] for n in missing if n in old})
    elif bad or missing:
        print('\n'.join(bad))
        print(f'{len(bad)} problems, {len(missing)} countries missing: {", ".join(missing)}')
        return 1
    cal = {'updated': today.isoformat(),
           'purpose': 'When every ATLAS country and territory votes next. Shown in the Politics tab and the calendar panel; '
                      'pipelines/calendar/calendar_status.py uses it to find what a refresh has to update.',
           'fields': {'next.status': 'scheduled (day fixed) | due by (last day the law allows, see rule) | promised (by a transitional government) | unknown',
                      'next.sourceType': 'official | other | wikipedia', 'direct': 'false = chosen by a parliament or electoral college',
                      'last.certified': 'day the results became official'},
           'countries': dict(sorted(got.items()))}
    dest.write_text(json.dumps(cal, ensure_ascii=False, separators=(',', ':')) + '\n')
    if site == V.ROOT / 'site':
        (V.V2.parent / 'election-calendar.md').write_text(markdown(cal))
    print(f'{len(got)} countries, {sum(len(c["elections"]) for c in got.values())} votes, {len(missing)} missing, {len(bad)} problems -> {dest}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
