"""Merge UCDP candidates, helper research and control adapters into the site's conflict files (spec §7, §10).

Usage: python -m pipelines.conflicts.build <work dir> <site dir> [month YYYY-MM]
Reads <work>/ucdp/candidates.json, pipelines/conflicts/helper_out/*.json, the adapters listed in ADAPTERS, and the previous
<site>/data/conflicts.json + archive. Writes <site>/data/conflicts.json, <site>/data/conflicts/control.json and
<site>/data/conflicts/archive-<YYYY>.json only when validate() finds no errors. Removes generated region files that no control
area references and no election uses.
"""
import copy
import datetime
import glob
import json
import os
import re
import sys
import unicodedata

from shapely.ops import unary_union

from pipelines.conflicts.control import encode, share
from pipelines.conflicts.ucdp_fetch import country_name
from pipelines.conflicts.unhcr_fetch import attach_displacement, fetch as unhcr_fetch
from pipelines.conflicts.validate import validate

HERE = os.path.dirname(os.path.abspath(__file__))
Q = 100
HELPER_ONLY = ('drop', 'dropReason', 'notes', 'frozenBasis', 'hint')
TIER_DEFS = {
    'war': {'text': 'At least 1,000 battle-related deaths in the latest full year or the trailing 12 months (UCDP definition).',
            'src': 'https://www.uu.se/en/department/peace-and-conflict-research/research/ucdp/ucdp-definitions'},
    'minor': {'text': '25 to 999 battle-related deaths in the latest full year or the trailing 12 months (UCDP definition).',
              'src': 'https://www.uu.se/en/department/peace-and-conflict-research/research/ucdp/ucdp-definitions'},
    'frozen': {'text': 'Fewer than 25 battle-related deaths, but a UN peacekeeping or observer mission monitors a ceasefire line, or the latest UN General Assembly or Security Council resolution on the situation addresses a continuing occupation or unresolved armed conflict.',
               'src': 'https://peacekeeping.un.org/en/where-we-operate'},
}
# UCDP conflict id -> adapter module in pipelines/conflicts/adapters (only sources whose terms allow republishing)
ADAPTERS = {}


def slug(s):
    s = re.sub(r'[‐-―−]', '-', s)
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')


def apply_overrides(helpers, overrides):
    """Orchestrator corrections (overrides.json), keyed by UCDP id or "name:<slug>". A key replaces the helper's field,
    except `sides` (a dict by side id, merged into that side) and `+<field>` (rows appended). `_`-keys are notes."""
    out, seen = [], set()
    for h in helpers:
        key = str(h['ucdp']) if h.get('ucdp') is not None else 'name:' + slug(h['name'])
        ov = overrides.get(key)
        h = copy.deepcopy(h)
        if ov:
            seen.add(key)
            for k, v in ov.items():
                if k.startswith('_'):
                    continue
                if k == 'sides' and isinstance(v, dict):
                    for s in h.get('sides') or []:
                        s.update(copy.deepcopy(v.get(s['id'], {})))
                    known = {s['id'] for s in h.get('sides') or []}
                    h.setdefault('sides', []).extend(copy.deepcopy(x) for i, x in v.items() if i not in known and 'parties' in x)
                elif k.startswith('+'):
                    h[k[1:]] = (h.get(k[1:]) or []) + copy.deepcopy(v)
                else:
                    h[k] = copy.deepcopy(v)
        out.append(h)
    missing = set(overrides) - seen - {k for k in overrides if k.startswith('_')}
    if missing:
        raise KeyError(f'overrides for conflicts not in the helper outputs: {sorted(missing)}')
    return out


def control_layer(overrides, outs):
    """The control pass (control_out/*.json, CONTROL.md) replaces a helper's control; an orchestrator override wins."""
    ov = copy.deepcopy(overrides)
    latest = {}
    for e in outs:  # outs come in file order: a later control pass replaces an earlier one
        latest[str(e['ucdp']) if e.get('ucdp') is not None else 'name:' + slug(e.get('name') or '')] = e['control']
    for k, ctl in latest.items():
        if 'control' not in ov.get(k, {}):
            ov.setdefault(k, {})['control'] = copy.deepcopy(ctl)
    return ov


def un_seat_roles(c, side_a, seats):
    """Spec §6 rule 2 for helper entries left grey: in a civil war (main theatre = the government's own country) the
    government whose credentials the General Assembly accepted is blue, the armed groups fighting it are red. Deferred
    seats (Myanmar, Afghanistan), rival governments, foreign theatres and any state on the other side stay grey."""
    from pipelines.conflicts.ucdp_fetch import country_name
    sides = c.get('sides') or []
    if c.get('type') not in ('intrastate', 'internationalized') or len(sides) < 2 or not side_a.startswith('Government of '):
        return c
    if any(s.get('role') in ('blue', 'red') for s in sides):
        return c
    gov = country_name(side_a[len('Government of '):])
    if gov not in seats['accepted'] or gov in seats.get('deferred', []) or gov in seats.get('rival', []):
        return c
    if (c.get('countries') or [None])[0] != gov:
        return c
    a = next((s for s in sides if s['id'] == 'a'), None)
    others = [s for s in sides if s is not a]
    if a is None or any(p.get('kind') == 'state' for s in others for p in s.get('parties') or []):
        return c
    a.update(role='blue', basisSrc=seats['src'],
             basis=f"The General Assembly accepted the credentials of {gov}'s government for its 80th session ({seats['doc']})")
    for s in others:
        s.update(role='red', basisSrc=seats['src'], basis=f"Armed group fighting the government that holds {gov}'s UN seat ({seats['doc']})")
    return c


def merge(cands, helpers, control, prev, month, country_geoms=None, region_index=None):
    prev = prev or {'conflicts': [], 'ended': []}
    by_ucdp = {p['ucdp']: p['id'] for p in prev['conflicts'] + prev.get('ended', []) if p.get('ucdp') is not None}
    by_name = {slug(p['name']): p['id'] for p in prev['conflicts'] + prev.get('ended', []) if p.get('name')}
    used, out, ctl = set(), [], {'q': Q}
    dropped = set()
    for h in helpers:
        if h.get('drop'):
            dropped.add(h['ucdp'] if h.get('ucdp') is not None else slug(h.get('name') or ''))
            continue
        u = h.get('ucdp')
        cand = cands.get(u) if u is not None else None
        cid = by_ucdp.get(u) if u is not None else None
        cid = cid or by_name.get(slug(h['name'])) or slug(h['name'])
        base, n = cid, 2
        while cid in used:
            cid, n = f'{base}-{n}', n + 1
        used.add(cid)
        c = copy.deepcopy(h)
        fb = c.get('frozenBasis')
        for k in HELPER_ONLY:
            c.pop(k, None)
        c['id'], c['ucdp'] = cid, u
        if not (c.get('start') or {}).get('date') and cand and (cand.get('ucdpStart2') or cand.get('ucdpStart')):
            s2, s1 = cand.get('ucdpStart2') or cand['ucdpStart'], cand.get('ucdpStart')
            c['start'] = {'date': s2, 'label': 'start of the current episode as recorded by UCDP', 'src': cand['src']}
            if s1 and s1 != s2 and not (c.get('roots') or {}).get('date'):
                c['roots'] = {'date': s1, 'label': 'first recorded onset of this armed conflict (UCDP)', 'src': cand['src']}
        if not (c.get('start') or {}).get('date'):
            c['start'] = None
        for b in c.get('backers') or []:  # helper slip: a country name in a date field
            for k in ('from', 'to'):
                if b.get(k) is not None and not re.fullmatch(r'\d{4}(-\d{2}){0,2}', str(b[k])):
                    b[k] = None
        c['casualties'] = [r for r in c.get('casualties') or [] if r.get('value') is not None or r.get('low') is not None]
        for x in [*(c.get('backers') or []), *(c.get('support') or []), *(p for s in c.get('sides') or [] for p in s.get('parties') or [])]:
            if x.get('n'):
                x['n'] = country_name(x['n'])  # UCDP spellings (e.g. United States of America)
        if cand and cand.get('tier'):
            c['tier'] = cand['tier']
            c['type'] = c.get('type') or cand.get('type')
            c['tierBasis'] = {'deaths': cand['deaths'], 'period': cand['period'], 'src': cand['src']}
            c['casualties'] = [{'type': 'battle_deaths', 'value': cand['deaths'], 'low': None, 'high': None, 'period': cand['period'],
                                'asOf': None, 'srcName': 'UCDP', 'src': cand['src']}] + [r for r in c.get('casualties') or [] if r.get('type') != 'battle_deaths']
        elif fb and fb.get('src'):
            c['tier'] = 'frozen'
            c['tierBasis'] = {'deaths': None, 'period': None, 'text': fb.get('text'), 'src': fb['src']}
        else:
            continue  # not active under the scope rule
        ct = c.get('control') or {'method': 'none'}
        areas = ct.pop('areas', []) or []
        ct.pop('polygonSource', None)
        ct['shares'] = []
        ad = control.get(u) if u is not None else None
        if ad:
            ct.update({'method': 'polygon', 'asOf': ad['asOf'], 'src': ad['src'], 'srcName': ad['srcName'], 'licence': ad['licence']})
            areas = []
            for a in ad['areas']:
                r = {k: v for k, v in a.items() if k != 'geom'}
                r['rings'] = encode(a['geom'], Q)
                areas.append(r)
            for side in sorted({a['side'] for a in ad['areas'] if a['kind'] == 'held'}):
                held = [a['geom'] for a in ad['areas'] if a['kind'] == 'held' and a['side'] == side]
                for n_ in c.get('countries') or []:
                    g = (country_geoms or {}).get(n_)
                    if g is not None and g.intersects(unary_union(held)):
                        p = share(held, g)
                        if p > 0:
                            ct['shares'].append({'side': side, 'of': n_, 'pct': p, 'computed': True})
        elif ct.get('method') == 'polygon':
            ct['method'] = 'admin1' if areas else 'none'
        if ct.get('method') == 'none':
            areas, ct['rest'] = [], None
        c['control'] = ct
        if areas:
            ctl[cid] = {'asOf': ct.get('asOf'), 'src': ct.get('src'), 'areas': areas}
            ids = {r for a in areas for r in a.get('regions') or []}
            if ids and region_index:
                left, files = set(ids), []
                while left:  # fewest files: e.g. Crimea is in both RUS.json and UKR.json; fetch only UKR for Ukraine
                    k = max(sorted(region_index), key=lambda k: len(left & set(region_index[k])))
                    if not left & set(region_index[k]):
                        break
                    files.append(k)
                    left -= set(region_index[k])
                ctl[cid]['regionFiles'] = sorted(files)
        out.append(c)
    order = {'war': 0, 'minor': 1, 'frozen': 2}
    out.sort(key=lambda c: (order[c['tier']], -(c['tierBasis'].get('deaths') or 0), c['name']))
    ended = list(prev.get('ended', []))
    missing = []
    for p in prev['conflicts']:
        if p['id'] in used or any(e['id'] == p['id'] for e in ended):
            continue
        u = p.get('ucdp')
        cand = cands.get(u) if u is not None else None
        # only a checked reason may be published: UCDP no longer lists it in scope, or a helper dropped the seed
        if (u is not None and cand and cand.get('tier') and u not in dropped) or (u is None and slug(p.get('name') or '') not in dropped):
            missing.append(p['id'])
            continue
        ended.append({'id': p['id'], 'name': p.get('name'), 'ucdp': p.get('ucdp'), 'endedMonth': month,
                      'reason': 'No longer meets the scope rule (below 25 battle-related deaths, no occupation or UN-monitored ceasefire basis).',
                      'src': (p.get('tierBasis') or {}).get('src') or 'https://ucdp.uu.se/'})
    if missing:
        raise ValueError('still in scope but no helper entry (a job failed or its output is missing): ' + ', '.join(missing))
    seen = {h.get('ucdp') for h in helpers}
    for u, cand in cands.items():
        if cand.get('tier') and u not in seen and not any(str(cand.get(k) or '').startswith('XXX') for k in ('side_a', 'side_b')):
            print(f'warning: UCDP {u} is in scope but has no helper entry (not shown)')
    ended = [e for e in ended if e['id'] not in used]
    D = {'updated': datetime.date.today().isoformat(), 'month': month, 'tierDefs': TIER_DEFS, 'conflicts': out, 'ended': ended}
    return D, ctl


def helper_order(paths):
    """Helper files in the order they were made: the first run's 1..N, then monthly <YYYY-MM>-<n> files (later wins)."""
    key = lambda p: [int(x) if x.isdigit() else x for x in re.split(r'(\d+)', os.path.basename(p))]
    return sorted(paths, key=key)


def latest_helpers(helpers):
    """One entry per conflict (UCDP id, or name slug for seeds): a later helper file replaces an earlier one, in place."""
    out, at = [], {}
    for h in helpers:
        k = h['ucdp'] if h.get('ucdp') is not None else 'name:' + slug(h.get('name') or '')
        if k in at:
            out[at[k]] = h
        else:
            at[k] = len(out)
            out.append(h)
    return out


def election_region_files(site):
    """ISO3s whose election results use region files, or None when the elections data isn't here (then nothing is pruned)."""
    ip = f'{site}/data/elections/index.json'
    if not os.path.exists(ip):
        return None
    out = set()
    for v in json.load(open(ip, encoding='utf-8')).values():
        ep = f"{site}/data/elections/{v['iso3']}.json"
        E = json.load(open(ep, encoding='utf-8')) if os.path.exists(ep) else {}
        if any(isinstance(e, dict) and e.get('regions') for e in E.values()):
            out.add(v['iso3'])
    return out


def keep_region_file(iso3, conflict_files, election_files, generated):
    """Only files this pipeline generated (generated_regions.json) are pruned, once no conflict's control areas and
    no election results map with regions uses them."""
    return iso3 not in generated or iso3 in conflict_files or iso3 in election_files


def archive_append(archive, month, conflicts, control):
    A = dict(archive)
    cs = copy.deepcopy(conflicts)
    for c in cs['conflicts']:
        c.pop('summary', None)
        c.pop('summarySrc', None)
    A[month] = {'conflicts': cs, 'control': control}
    return dict(sorted(A.items()))


def main(argv):
    from shapely.geometry import shape
    work, site = argv[1], argv[2]
    month = argv[3] if len(argv) > 3 else datetime.date.today().strftime('%Y-%m')
    rd = lambda p: json.load(open(p, encoding='utf-8'))
    cands = {int(k): v for k, v in rd(f'{work}/ucdp/candidates.json')['conflicts'].items()}
    helpers = []
    for p in helper_order(glob.glob(f'{HERE}/helper_out/*.json')):
        helpers += rd(p)['conflicts']
    helpers = latest_helpers(helpers)
    seats = rd(f'{HERE}/un_seats.json')
    helpers = [un_seat_roles(h, (cands.get(h.get('ucdp')) or {}).get('side_a', ''), seats) for h in helpers]
    op = f'{HERE}/overrides.json'
    outs = [e for p in helper_order(glob.glob(f'{HERE}/control_out/*.json')) for e in rd(p)['conflicts']]
    helpers = apply_overrides(helpers, control_layer(rd(op) if os.path.exists(op) else {}, outs))
    control = {}
    for u, mod in ADAPTERS.items():
        try:
            control[u] = __import__(f'pipelines.conflicts.adapters.{mod}', fromlist=['fetch']).fetch(work)
        except Exception as e:  # keep last month's areas rather than blank them (spec §11)
            print(f'adapter {mod} failed: {e}')
    cpath, kpath = f'{site}/data/conflicts.json', f'{site}/data/conflicts/control.json'
    prev = rd(cpath) if os.path.exists(cpath) else None
    prev_ctl = rd(kpath) if os.path.exists(kpath) else {}
    feats = rd(f'{site}/data/countries.json')['features']
    geoms = {f['properties']['n']: shape(f['geometry']).buffer(0) for f in feats}
    regions = {}
    for fn in glob.glob(f'{site}/data/regions/*.json'):
        regions[os.path.basename(fn)[:-5]] = {f['properties']['id'] for f in rd(fn)['features']}
    D, C = merge(cands, helpers, control, prev, month, geoms, regions)
    year = int(month[:4]) - 1  # UNHCR publishes the previous year's end-year figures by mid-year
    iso3_of = {n: v['iso3'] for n, v in rd(f'{site}/data/economy.json')['countries'].items() if v.get('iso3')}
    try:
        attach_displacement(D['conflicts'], unhcr_fetch(year), iso3_of, year)
    except Exception as e:  # displacement is optional; the card shows the other rows
        print(f'UNHCR fetch failed: {e}')
    for u in ADAPTERS:  # a failed adapter keeps last month's polygons
        if u not in control:
            c = next((c for c in D['conflicts'] if c['ucdp'] == u), None)
            p = prev and next((x for x in prev['conflicts'] if x.get('ucdp') == u), None)
            if c and p and p['id'] in prev_ctl:
                C[c['id']] = prev_ctl[p['id']]
                c['control'] = p['control']
    names = {f['properties']['n'] for f in feats}
    np = f'{site}/data/news.json'  # news lives in the artifact database since 2026-12-05; the file may be absent
    news = rd(np) if os.path.exists(np) else {}
    for d in news.get('days', []):  # stale tags are the news task's to fix; don't block the build on them
        for s in d.get('stories', []):
            s['conflict'] = [t for t in s.get('conflict') or [] if any(c['id'] == t for c in D['conflicts'])]
    prev_ids = {c['id'] for c in prev['conflicts']} | {e['id'] for e in prev.get('ended', [])} if prev else None
    E = validate(D, names, regions, prev_ids, news, C)
    for e in E:
        print(e)
    if E:
        print(f'{len(E)} errors: nothing written')
        return 1
    os.makedirs(f'{site}/data/conflicts', exist_ok=True)
    w = lambda p, o: json.dump(o, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    w(cpath, D)
    w(kpath, C)
    ap = f'{site}/data/conflicts/archive-{month[:4]}.json'
    w(ap, archive_append(rd(ap) if os.path.exists(ap) else {}, month, D, C))
    used_regions = {f for k, v in C.items() if k != 'q' for f in v.get('regionFiles') or []}
    elx = election_region_files(site)
    gp = f'{HERE}/generated_regions.json'
    generated = set(rd(gp)) if os.path.exists(gp) else set()
    for fn in glob.glob(f'{site}/data/regions/*.json') if elx is not None else []:
        iso3 = os.path.basename(fn)[:-5]
        if not keep_region_file(iso3, used_regions, elx, generated):
            os.remove(fn)
            generated.discard(iso3)
            print('removed unused', fn)
    json.dump(sorted(generated), open(gp, 'w', encoding='utf-8'), indent=0)
    from collections import Counter
    print('0 errors', dict(Counter(c['tier'] for c in D['conflicts'])), 'methods', dict(Counter(c['control']['method'] for c in D['conflicts'])),
          'ended', len(D['ended']))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
