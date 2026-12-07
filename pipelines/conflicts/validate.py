"""Checks conflicts.json (and optionally control.json and news.json) against the Conflict mode rules (spec §4-§7).

Usage: python -m pipelines.conflicts.validate <site dir> [prev conflicts.json]
Prints every error and the count per tier; exits 1 on any error.
"""
import datetime
import json
import re
import os
import sys

TIERS = ('war', 'minor', 'frozen')
TYPES = ('interstate', 'intrastate', 'internationalized', 'occupation')
ROLES = ('blue', 'red', 'grey1', 'grey2')
CAS_TYPES = ('battle_deaths', 'civilians_killed', 'killed_total', 'military_killed', 'displaced_internal', 'refugees')
METHODS = ('polygon', 'admin1', 'none')
BACKER_KINDS = ('troops', 'strikes')
KINDS = ('held', 'contested')


def date_ok(s):
    """YYYY, YYYY-MM or YYYY-MM-DD, and a real date."""
    if not isinstance(s, str):
        return False
    p = s.split('-')
    if len(p) not in (1, 2, 3) or not all(x.isdigit() for x in p) or len(p[0]) != 4:
        return False
    try:
        datetime.date(int(p[0]), int(p[1]) if len(p) > 1 else 1, int(p[2]) if len(p) > 2 else 1)
        return True
    except ValueError:
        return False


def _src(row):
    s = row.get('src') if isinstance(row, dict) else None
    return isinstance(s, str) and s.startswith('http')


def validate(data, country_names, region_ids=None, prev_ids=None, news=None, control=None):
    E = []
    conflicts = data.get('conflicts') or []
    ids = set()
    for c in conflicts:
        cid = c.get('id') or '?'
        w = lambda m: E.append(f'{cid}: {m}')
        if cid in ids:
            w('duplicate id')
        ids.add(cid)
        if c.get('tier') not in TIERS:
            w(f"tier {c.get('tier')!r}")
        if c.get('type') not in TYPES:
            w(f"type {c.get('type')!r}")
        tb = c.get('tierBasis')
        if tb:
            if not _src(tb):
                w('tierBasis without src')
        elif not c.get('tierNote'):
            w('no tierBasis and no tierNote')
        for n in c.get('countries') or []:
            if n not in country_names:
                w(f'unknown country {n!r}')
        if not c.get('countries'):
            w('no countries')
        st = c.get('start') or {}
        if st.get('date') is not None:  # an unknown start shows "No information"
            if not date_ok(st['date']):
                w(f"bad start date {st.get('date')!r}")
            if not _src(st):
                w('start without src')
        for k in ('roots', 'phase'):
            r = c.get(k)
            if r and (not date_ok(r.get('date')) or not _src(r)):
                w(f'bad {k}')
        sides = c.get('sides') or []
        sid = {s.get('id') for s in sides}
        if len(sides) < 2:
            w('fewer than 2 sides')
        for s in sides:
            if s.get('role') not in ROLES:
                w(f"side {s.get('id')} role {s.get('role')!r}")
            if s.get('role') in ('red', 'blue') and not (s.get('basis') and isinstance(s.get('basisSrc'), str) and s['basisSrc'].startswith('http')):
                w(f"side {s.get('id')} is {s.get('role')} without basis/basisSrc")
            for p in s.get('parties') or []:
                if not _src(p):
                    w(f"party {p.get('name')!r} without src")
                if p.get('n') and p['n'] not in country_names:
                    w(f"unknown country {p['n']!r}")
        for b in c.get('backers') or []:
            if b.get('n') not in country_names:
                w(f"unknown country {b.get('n')!r}")
            if b.get('side') not in sid:
                w(f"backer {b.get('n')} side {b.get('side')!r}")
            if b.get('kind') not in BACKER_KINDS:
                w(f"backer kind {b.get('kind')!r}")
            for k in ('from', 'to'):
                if b.get(k) is not None and not date_ok(b[k]):
                    w(f"backer {b.get('n')} bad {k}")
            if not _src(b):
                w(f"backer {b.get('n')} without src")
        for s in c.get('support') or []:
            if s.get('n') not in country_names:
                w(f"unknown country {s.get('n')!r}")
            if s.get('side') not in sid:
                w(f"support {s.get('n')} side {s.get('side')!r}")
            if not _src(s):
                w(f"support {s.get('n')} without src")
        for r in c.get('casualties') or []:
            if r.get('type') not in CAS_TYPES:
                w(f"casualty type {r.get('type')!r}")
            if r.get('value') is None and r.get('low') is None:  # low alone = "at least"
                w(f"casualty {r.get('type')} without value or range")
            if not _src(r):
                w(f"casualty {r.get('type')} without src")
        ct = c.get('control') or {}
        if ct.get('method') not in METHODS:
            w(f"control method {ct.get('method')!r}")
        if ct.get('rest') is not None and ct['rest'] not in sid:
            w(f"control rest side {ct['rest']!r} not a side")
        if ct.get('method') in ('polygon', 'admin1') and not _src(ct):
            w('control without src')
        if control is not None and ct.get('method') in ('polygon', 'admin1') and cid not in control:
            w('control areas missing from control.json')
        if not c.get('sources'):
            w('no sources')
        for f in ('sources', 'summarySrc'):  # these go into href=: only web links (no javascript: etc.)
            if any(not (isinstance(u, str) and re.match(r'https?://', u)) for u in c.get(f) or []):
                w(f'{f}: every link must start with http:// or https://')
    if control is not None:
        allreg = set().union(*region_ids.values()) if region_ids else None
        byid = {c.get('id'): c for c in conflicts}
        for cid, ent in control.items():
            if cid == 'q':
                continue
            w = lambda m, cid=cid: E.append(f'control {cid}: {m}')
            c = byid.get(cid)
            if not c:
                w('not a conflict')
                continue
            sid = {s.get('id') for s in c.get('sides') or []}
            for a in ent.get('areas') or []:
                if a.get('kind') not in KINDS:
                    w(f"kind {a.get('kind')!r}")
                if a.get('kind') == 'held' and a.get('side') not in sid:
                    w(f"held by unknown side {a.get('side')!r}")
                if a.get('kind') == 'contested' and not (a.get('sides') and set(a['sides']) <= sid and len(a['sides']) >= 2):
                    w('contested area needs sides (2+ known side ids)')
                if not a.get('rings') and not a.get('regions'):
                    w('area with no rings or regions')
                if a.get('regions') and allreg is not None:
                    for r in a['regions']:
                        if r not in allreg:
                            w(f'unknown region id {r!r}')
    for e in data.get('ended') or []:
        ids.add(e.get('id'))
    for p in prev_ids or ():
        if p not in ids:
            E.append(f'{p}: published id missing (neither active nor ended)')
    if news:
        active = {c.get('id') for c in conflicts}
        for d in news.get('days') or []:
            for s in d.get('stories') or []:
                for t in s.get('conflict') or []:
                    if t not in active:
                        E.append(f"news {s.get('id')}: unknown conflict id {t!r}")
    return E


def main(argv):
    site = argv[1]
    rd = lambda p: json.load(open(p, encoding='utf-8'))
    data = rd(f'{site}/data/conflicts.json')
    names = {f['properties']['n'] for f in rd(f'{site}/data/countries.json')['features']}
    regions = {}
    rdir = f'{site}/data/regions'
    for fn in os.listdir(rdir):
        if fn.endswith('.json'):
            regions[fn[:-5]] = {f['properties']['id'] for f in rd(f'{rdir}/{fn}')['features']}
    prev = {c['id'] for c in rd(argv[2])['conflicts']} | {e['id'] for e in rd(argv[2]).get('ended', [])} if len(argv) > 2 else None
    cp = f'{site}/data/conflicts/control.json'
    control = rd(cp) if os.path.exists(cp) else None
    np = f'{site}/data/news.json'  # news lives in the artifact database since 2026-12-05; the file may be absent
    news = rd(np) if os.path.exists(np) else None
    E = validate(data, names, regions, prev, news, control)
    for e in E:
        print(e)
    from collections import Counter
    print(dict(Counter(c['tier'] for c in data['conflicts'])), f'{len(E)} errors')
    return 1 if E else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
