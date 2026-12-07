"""Helper jobs for the Conflict pipeline (spec §10); writes missing region files for conflict countries first.

Usage: python -m pipelines.conflicts.make_jobs <work dir> <site dir> <ne_10m_admin_1.geojson> [only ucdp ids, comma-separated | changed]
       python -m pipelines.conflicts.make_jobs control <site dir>   (control-pass jobs for the wars, from conflicts.json)
Reads <work>/ucdp/candidates.json and pipelines/conflicts/frozen_seed.json; writes <site>/data/regions/<ISO3>.json (missing only)
and pipelines/conflicts/jobs/<n>.json.
"""
import datetime
import json
import os
import sys

from pipelines.conflicts.regions import ne_codes, region_file

HERE = os.path.dirname(os.path.abspath(__file__))


def make_jobs(cands, extra, region_index, size=8, prefix=''):
    # UCDP Candidate data names not-yet-identified actors 'XXX<n>'; with no side to name, such a conflict can't be shown
    unknown = lambda c: any(str(c.get(k) or '').startswith('XXX') for k in ('side_a', 'side_b'))
    rows = [c for c in sorted(cands.values(), key=lambda c: -(c.get('deaths') or 0)) if c.get('tier') and not unknown(c)]
    rows += [dict({'ucdp': None, 'side_a': None, 'side_b': None, 'deaths': None, 'period': None}, **e) for e in extra]
    out = []
    for c in rows:
        e = {k: c.get(k) for k in ('ucdp', 'name', 'type', 'countries', 'side_a', 'side_a_2nd', 'side_b', 'side_b_2nd', 'tier', 'deaths', 'period', 'ucdpStart', 'src')}
        e['regions'] = {region_index[n]['iso3']: region_index[n]['regions'] for n in c.get('countries') or [] if n in region_index}
        out.append(e)
    # `out`: the helper_out file name to write; a monthly run prefixes the month so last month's files stay
    return [{'job': i // size + 1, 'out': f'{prefix}{i // size + 1}.json', 'conflicts': out[i:i + size]} for i in range(0, len(out), size)]


def refresh_ids(cands, prev_cands):
    """UCDP ids a monthly run re-researches: every war, new conflicts, and those whose tier, deaths or UCDP start changed."""
    keys = ('tier', 'deaths', 'ucdpStart', 'ucdpStart2')
    out = []
    for u, c in cands.items():
        if not c.get('tier'):
            continue
        p = prev_cands.get(u)
        if c['tier'] == 'war' or p is None or any(c.get(k) != p.get(k) for k in keys):
            out.append(u)
    return sorted(out)


def control_jobs(conflicts, region_index, size=2, prefix=''):
    """Control-pass jobs (CONTROL.md) for the wars in conflicts.json, two per job."""
    rows = [{'ucdp': c.get('ucdp'), 'id': c['id'], 'name': c['name'], 'countries': c['countries'],
             'sides': [{'id': s['id'], 'parties': [p['name'] for p in s.get('parties') or []]} for s in c.get('sides') or []],
             'summary': c.get('summary'),
             'regions': {n: region_index[n]['regions'] for n in c['countries'] if n in region_index}}
            for c in conflicts if c.get('tier') == 'war']
    return [{'job': i // size + 1, 'out': f'{prefix}{i // size + 1}.json', 'conflicts': rows[i:i + size]} for i in range(0, len(rows), size)]


def main(argv):
    work, site, ne = argv[1:4]
    rd = lambda p: json.load(open(p, encoding='utf-8'))
    cands = {int(k): v for k, v in rd(f'{work}/ucdp/candidates.json')['conflicts'].items()}
    only = None
    if len(argv) > 4 and argv[4] == 'changed':  # monthly run: compare with last month's candidates (bundle state)
        prev = {int(k): v for k, v in rd(f'{HERE}/prev_candidates.json')['conflicts'].items()}
        only = set(refresh_ids(cands, prev))
        print('refresh', sorted(only))
    elif len(argv) > 4:
        only = {int(x) for x in argv[4].split(',')}
    if only is not None:
        cands = {k: v for k, v in cands.items() if k in only}
    seed = f'{HERE}/frozen_seed.json'
    extra = rd(seed) if os.path.exists(seed) and only is None else []
    iso = {n: v['iso3'] for n, v in rd(f'{site}/data/economy.json')['countries'].items() if v.get('iso3')}
    needed = sorted({n for c in list(cands.values()) + extra if c.get('tier') for n in c.get('countries') or []})
    feats = None
    index = {}
    for n in needed:
        a3 = iso.get(n)
        if not a3:
            print('no ISO3 for', n)
            continue
        path = f'{site}/data/regions/{a3}.json'
        if not os.path.exists(path):
            if feats is None:
                feats = rd(ne)['features']
            mine = [f for f in feats if f['properties'].get('adm0_a3') in ne_codes(a3)]
            if len(mine) < 2:
                print('no admin-1 regions for', n)
                continue
            json.dump(region_file(mine, a3, n), open(path, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
            print('wrote', path)
            gp = f'{HERE}/generated_regions.json'  # build.py may prune only these
            g = set(rd(gp)) if os.path.exists(gp) else set()
            json.dump(sorted(g | {a3}), open(gp, 'w', encoding='utf-8'), indent=0)
        R = rd(path)
        index[n] = {'iso3': a3, 'regions': [[f['properties']['id'], f['properties']['n']] for f in R['features']]}
    os.makedirs(f'{HERE}/jobs', exist_ok=True)
    for old in os.listdir(f'{HERE}/jobs'):
        os.remove(f'{HERE}/jobs/{old}')
    J = make_jobs(cands, extra, index, size=4, prefix=f'{datetime.date.today():%Y-%m}-' if only is not None else '')
    for j in J:
        json.dump(j, open(f"{HERE}/jobs/{j['job']}.json", 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(len(J), 'jobs,', sum(len(j['conflicts']) for j in J), 'conflicts')


def write_control_jobs(site):
    rd = lambda p: json.load(open(p, encoding='utf-8'))
    D = rd(f'{site}/data/conflicts.json')
    iso = {n: v['iso3'] for n, v in rd(f'{site}/data/economy.json')['countries'].items() if v.get('iso3')}
    RI = {}
    for n in {n for c in D['conflicts'] if c.get('tier') == 'war' for n in c['countries']}:
        p = f"{site}/data/regions/{iso.get(n)}.json"
        if iso.get(n) and os.path.exists(p):
            RI[n] = {'iso3': iso[n], 'regions': [[f['properties']['id'], f['properties'].get('n')] for f in rd(p)['features']]}
    d = f'{HERE}/control_jobs'
    os.makedirs(d, exist_ok=True)
    for old in os.listdir(d):
        os.remove(f'{d}/{old}')
    for j in control_jobs(D['conflicts'], RI, prefix=f'{datetime.date.today():%Y-%m}-'):
        json.dump(j, open(f"{d}/{j['job']}.json", 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('wrote', f"{d}/{j['job']}.json")


if __name__ == '__main__':
    write_control_jobs(sys.argv[2]) if sys.argv[1] == 'control' else main(sys.argv)
