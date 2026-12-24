"""Check calendar helper outputs (rules in CALENDAR_V2.md). Usage: python3 pipelines/calendar/v2/validate.py [ISO3 ...]"""
import json
import re
import sys
from datetime import date
from pathlib import Path

V2 = Path(__file__).resolve().parent
ROOT = V2.parents[2]
TYPES = {'legislative', 'upper house', 'presidential', 'governor', 'referendum', 'transition', 'other body'}
STATUS = {'scheduled', 'due by', 'promised', 'unknown'}
SRC = {'official', 'other', 'wikipedia'}


def day(s):
    try:
        return date.fromisoformat(s) if isinstance(s, str) and len(s) == 10 else None
    except ValueError:
        return None


def url(u):
    return isinstance(u, str) and re.match(r'^https?://[^\s/]+\.[^\s]+$', u) is not None


def check(d, names, today):
    e = []
    if d.get('country') not in names:
        e.append(f'unknown country {d.get("country")!r}')
    if not day(d.get('checked')):
        e.append('checked must be a date')
    if not d.get('sources') or not all(url(u) for u in d['sources']):
        e.append('sources needs http(s) urls')
    els = d.get('elections')
    if not isinstance(els, list):
        return e + ['elections must be a list']
    if not els and not d.get('none_reason'):
        e.append('no elections: none_reason needed')
    if els and d.get('none_reason'):
        e.append('none_reason only without elections')
    seen = set()
    for x in els:
        w = f'{x.get("type")} ({x.get("body")})'
        if x.get('type') not in TYPES:
            e.append(f'{w}: unknown type')
        if (x.get('type'), x.get('body')) in seen:
            e.append(f'{w}: listed twice')
        seen.add((x.get('type'), x.get('body')))
        if not x.get('body'):
            e.append(f'{w}: body missing')
        if not isinstance(x.get('direct'), bool):
            e.append(f'{w}: direct must be true or false')
        elif not x['direct'] and not x.get('system_note'):
            e.append(f'{w}: indirect vote needs system_note (who votes)')
        n, l = x.get('next') or {}, x.get('last') or {}
        st, nd, nl = n.get('status'), day(n.get('date')), day(n.get('latest'))
        for k, v in (('next.date', n.get('date')), ('next.latest', n.get('latest')), ('last.date', l.get('date')), ('last.certified', l.get('certified'))):
            if v is not None and not day(v):
                e.append(f'{w}: {k} is not YYYY-MM-DD: {v!r}')
        if st not in STATUS:
            e.append(f'{w}: next.status {st!r}')
        if st == 'scheduled' and not nd:
            e.append(f'{w}: scheduled needs next.date')
        if st == 'due by' and (not nl or nd or not n.get('rule')):
            e.append(f'{w}: due by needs next.latest and next.rule, and no next.date')
        if st == 'promised' and not (nd or nl):
            e.append(f'{w}: promised needs a date or latest')
        if st == 'unknown' and (nd or nl or not x.get('note')):
            e.append(f'{w}: unknown has no dates and needs a note')
        if st == 'unknown' and not any(r.startswith('DECIDED') for r in d.get('review') or []) and len(re.findall(r'https?://|\w\.(?:org|gov|com|int|net)\b', ' '.join(d.get('review') or []))) < 4:
            e.append(f'{w}: unknown needs the pages tried in review (at least 4 addresses); a rule stated by Wikipedia or IPU can be used')
        if st != 'unknown' and (not url(n.get('source')) or n.get('sourceType') not in SRC):
            e.append(f'{w}: next needs source and sourceType')
        if url(n.get('source')) and ('wikipedia.org' in n['source']) != (n.get('sourceType') == 'wikipedia'):
            e.append(f'{w}: sourceType does not match the source')
        when = nd or nl
        if when and when < today and st != 'promised':
            e.append(f'{w}: next is in the past ({when}); was it held, postponed or overdue?')
        ld = day(l.get('date'))
        if ld and ld > today:
            e.append(f'{w}: last is in the future')
        if ld and day(l.get('certified')) and day(l['certified']) < ld:
            e.append(f'{w}: certified before the vote')
        t = x.get('term_years')
        if t is not None and not isinstance(t, (int, float)):
            e.append(f'{w}: term_years must be a number or null')
        if when and ld and t and x.get('type') != 'transition' and (when - ld).days > t * 365.25 + 400 and not x.get('note'):
            e.append(f'{w}: next is over a year later than the term allows; explain in note')
        if x.get('results_url') and not url(x['results_url']):
            e.append(f'{w}: results_url')
        if x.get('note') and len(x['note']) > 320:
            e.append(f'{w}: note too long for the page ({len(x["note"])} characters, max 320)')
        for p in n.get('postponed') or []:
            if not p.get('from') or not url(p.get('source')):
                e.append(f'{w}: postponed entries need from and source')
    return e


def main(isos):
    names = {f['properties']['n'] for f in json.loads((ROOT / 'site/data/countries.json').read_text())['features']}
    files = [V2 / 'out' / f'{i}.json' for i in isos] or sorted((V2 / 'out').glob('*.json'))
    bad = 0
    for f in files:
        try:
            errs = check(json.loads(f.read_text()), names, date.today())
        except Exception as x:
            errs = [f'unreadable: {x!r}']
        bad += bool(errs)
        for m in errs:
            print(f'{f.stem}: {m}')
    print(f'{len(files)} files, {bad} with problems')
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
