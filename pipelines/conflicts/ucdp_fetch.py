"""UCDP downloads -> conflict candidates with tiers (spec §4). No LLM, no API token (the downloads page needs none).

Usage: python -m pipelines.conflicts.ucdp_fetch <work dir> [countries.json]
Downloads into <work>/ucdp/ and writes <work>/ucdp/candidates.json; prints counts per tier and unmapped locations.
Sources: UCDP/PRIO Armed Conflict Dataset (conflict list, sides, type, start), UCDP Battle-Related Deaths (conflict level,
latest full year), UCDP Candidate Events (monthly, trailing 12 months). All CC BY 4.0.
"""
import csv
import io
import json
import os
import re
import sys
import urllib.request
import zipfile
from collections import defaultdict

BASE = 'https://ucdp.uu.se/downloads/'
UA = {'User-Agent': 'atlas-pipeline'}
MON = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()
TYPE = {'1': 'intrastate', '2': 'interstate', '3': 'intrastate', '4': 'internationalized'}
# UCDP location names (parentheticals stripped) -> data/countries.json names; extended from the first real run
NAME_FIX = {
    'Bosnia-Herzegovina': 'Bosnia and Herzegovina', 'Ivory Coast': "Côte d'Ivoire", 'United States of America': 'United States',
}


def tier_for(deaths):
    return 'war' if deaths >= 1000 else 'minor' if deaths >= 25 else None


def latest_links(html):
    hrefs = re.findall(r'href="(https://ucdp\.uu\.se/downloads/[^"]+)"', html)
    pick = lambda pat: next((h for h in hrefs if re.search(pat, h)), None)
    months = sorted({h for h in hrefs if re.search(r'candidateged/GEDEvent_v\d+_0_\d+\.csv$', h)},
                    key=lambda h: tuple(map(int, re.search(r'v(\d+)_0_(\d+)\.csv$', h).groups())))
    return {'acd': pick(r'ucdpprio/ucdp-prio-acd-\d+-csv\.zip$'), 'brd': pick(r'brd/ucdp-brd-conf-\d+-csv\.zip$'),
            'cand_ytd': pick(r'candidateged/GEDEvent_v\d+_01_\d+_\d+\.csv$'), 'cand_months': months}


def _month(s):
    return s[:7]


def _months(window):
    (y, m), (y1, m1) = (tuple(map(int, w.split('-'))) for w in window)
    out = []
    while (y, m) <= (y1, m1):
        out.append(f'{y}-{m:02d}')
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


def _period(window):
    a, b = (tuple(map(int, w.split('-'))) for w in window)
    return f'{MON[a[1] - 1]} {a[0]}–{MON[b[1] - 1]} {b[0]}'


def country_name(loc, names=None):
    n = re.sub(r'\s*\(.*?\)', '', loc).strip()
    n = NAME_FIX.get(n, n)
    return n if names is None or n in names else None


def candidates(acd_rows, brd_rows, cand_rows, window, names=None, unmapped=None):
    """Conflicts keyed by UCDP conflict_id: latest ACD year's row, BRD latest-year deaths, trailing candidate deaths."""
    inwin = set(_months(window))
    latest = {}
    for r in acd_rows:
        k = int(r['conflict_id'])
        if k not in latest or int(r['year']) > int(latest[k]['year']):
            latest[k] = r
    if latest:  # only conflicts active in the dataset's latest year (older ones ended)
        top = max(int(r['year']) for r in latest.values())
        latest = {k: r for k, r in latest.items() if int(r['year']) == top}
    brd = {}  # deaths in the dataset's latest year only (an older year is not this year's intensity)
    btop = max((int(r['year']) for r in brd_rows), default=0)
    for r in brd_rows:
        if int(r['year']) == btop:
            brd[int(r['conflict_id'])] = (r['year'], int(r['bd_best']))
    trail, where, evs = defaultdict(int), defaultdict(lambda: defaultdict(int)), {}
    for r in cand_rows:
        if r.get('type_of_violence') != '1' or _month(r['date_start']) not in inwin:
            continue
        k = int(r['conflict_new_id'])
        trail[k] += int(float(r['best'] or 0))
        where[k][r['country']] += 1
        evs.setdefault(k, r)

    def names_of(locs):
        out = []
        for l in locs:
            n = country_name(l, names)
            if n is None:
                if unmapped is not None:
                    unmapped.add(l)
            elif n not in out:
                out.append(n)
        return out

    out = {}
    for k in set(latest) | set(trail):
        a, e = latest.get(k), evs.get(k)
        annual = brd.get(k)
        t = trail.get(k, 0)
        if annual and annual[1] >= t:
            deaths, period = annual[1], annual[0]
        else:
            deaths, period = t, _period(window)
        locs = sorted(where[k], key=lambda c: -where[k][c]) if where.get(k) else [x.strip() for x in re.split(r',\s*(?![^()]*\))', a['location'])]
        if a:
            typ, sa, sb = TYPE.get(a['type_of_conflict'], 'intrastate'), a['side_a'], a['side_b']
            name, start, start2 = a['location'] + ': ' + sb, a.get('start_date') or None, a.get('start_date2') or None
            sa2, sb2 = a.get('side_a_2nd') or '', a.get('side_b_2nd') or ''
        else:
            sa, sb = e['side_a'], e['side_b']
            typ = 'interstate' if sb.startswith('Government of') else 'intrastate'
            name, start, start2, sa2, sb2 = e.get('conflict_name') or sa + ' - ' + sb, None, None, '', ''
        out[k] = {'ucdp': k, 'name': name, 'type': typ, 'countries': names_of(locs), 'side_a': sa, 'side_a_2nd': sa2,
                  'side_b': sb, 'side_b_2nd': sb2, 'ucdpStart': start, 'ucdpStart2': start2, 'deaths': deaths, 'period': period,
                  'annual': annual and {'year': annual[0], 'deaths': annual[1]}, 'trailing': t, 'tier': tier_for(deaths),
                  'src': 'https://ucdp.uu.se/conflict/' + str(k)}
    return out


def _get(url, dest):
    if not os.path.exists(dest):
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r, open(dest, 'wb') as f:
            f.write(r.read())
    return dest


def _csv(path):
    if path.endswith('.zip'):
        Z = zipfile.ZipFile(path)
        n = next(x for x in Z.namelist() if x.endswith('.csv'))
        return list(csv.DictReader(io.StringIO(Z.read(n).decode('utf-8-sig'))))
    return list(csv.DictReader(open(path, encoding='utf-8-sig')))


def main(argv):
    work = argv[1]
    cj = argv[2] if len(argv) > 2 else os.path.join(os.path.dirname(__file__), '..', '..', 'site', 'data', 'countries.json')
    names = {f['properties']['n'] for f in json.load(open(cj, encoding='utf-8'))['features']}
    d = os.path.join(work, 'ucdp')
    os.makedirs(d, exist_ok=True)
    with urllib.request.urlopen(urllib.request.Request(BASE, headers=UA), timeout=60) as r:
        L = latest_links(r.read().decode('utf-8', 'replace'))
    fn = lambda u: os.path.join(d, u.rsplit('/', 1)[1])
    acd = _csv(_get(L['acd'], fn(L['acd'])))
    brd = _csv(_get(L['brd'], fn(L['brd'])))
    yy, mm = map(int, re.search(r'v(\d+)_0_(\d+)\.csv$', L['cand_months'][-1]).groups())
    y, m = 2000 + yy, mm
    last = f'{y}-{m:02d}'
    first = f'{y - 1}-{m + 1:02d}' if m < 12 else f'{y}-01'
    window = (first, last)
    ytd_end = int(re.search(r'_01_\d+_(\d+)\.csv$', L['cand_ytd']).group(1)) if L['cand_ytd'] else 0
    rows = _csv(_get(L['cand_ytd'], fn(L['cand_ytd']))) if L['cand_ytd'] else []
    for mo in _months(window):
        yr, mn = map(int, mo.split('-'))
        if yr == y and mn <= ytd_end:
            continue
        u = f'{BASE}candidateged/GEDEvent_v{yr % 100}_0_{mn}.csv'
        try:
            rows += _csv(_get(u, fn(u)))
        except Exception as ex:  # a missing month narrows the window; say so
            print('missing candidate month', mo, ex)
    um = set()
    C = candidates(acd, brd, rows, window, names, um)
    json.dump({'window': window, 'links': L, 'conflicts': {str(k): v for k, v in sorted(C.items())}},
              open(os.path.join(d, 'candidates.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    from collections import Counter
    print('window', window, dict(Counter(v['tier'] for v in C.values())))
    for u in sorted(um):
        print('unmapped location:', u)


if __name__ == '__main__':
    main(sys.argv)
