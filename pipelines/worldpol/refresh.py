"""Monthly step after politics.json changed: bring leaders.json and site/data/worldpol.json up to date.
Usage: python refresh.py <work dir> [--no-fetch] [--accept "Country A,Country B"]

1. build.py takes the new names from politics.json (a leader who left loses date, party and position at once).
2. leaders_fetch.py + leaders_parse.py read every power holder's Wikipedia article and Wikidata item (skipped with --no-fetch).
3. A new leader's row is taken from them; decisions about the predecessor are removed from fixes.json. What the sources don't give is
   written to jobs/gaps-<month>.json for a Haiku helper (LEADERS.md, job A -> helper_out/gaps-<month>.json, then rerun with --no-fetch).
4. For leaders who stayed, a changed date, party or position is only listed (CHECK): pages get edited for all sorts of reasons. After
   confirming it, rerun with --no-fetch --accept."""
import datetime, json, pathlib, subprocess, sys
HERE = pathlib.Path(__file__).resolve().parent
KEYS = ('since', 'party', 'pos')


def merge(old, new, holders, accept=()):
    """-> (rows, new leaders, [(country, key, old, new)])"""
    rows, fresh, check = {}, [], []
    for n, name in holders.items():
        o, r = old.get(n), new.get(n)
        if r and r['name'] != name: r = None  # fetched before the leader changed
        if not o or o['name'] != name:
            if r: rows[n] = r; fresh.append(n)
        elif r and n in accept: rows[n] = r
        else:
            rows[n] = o
            got = {k: r[k] for k in KEYS if k in r and r[k] != o.get(k)} if r else {}
            fill = r and all(k not in o for k in got)  # only fills gaps (a helper's answer): nothing is replaced
            if got and fill: rows[n] = {**o, **{k: v for k, v in r.items() if k not in o}}
            else: check += [(n, k, o.get(k), v) for k, v in got.items()]
            if r and 'party' in o and 'party' not in r: check.append((n, 'party', o['party'], None))
    return rows, fresh, check


def main(a):
    W = pathlib.Path(a[0]); W.mkdir(parents=True, exist_ok=True)
    accept = {x.strip() for x in a[a.index('--accept') + 1].split(',')} if '--accept' in a else set()
    run = lambda s, *x: subprocess.run([sys.executable, str(HERE / s), *x], check=True, stdout=subprocess.PIPE, text=True).stdout
    run('build.py')
    if '--no-fetch' not in a:
        (W / 'articles.json').unlink(missing_ok=True)  # last month's pages
        run('leaders_fetch.py', str(W)); run('leaders_parse.py', str(W))
    sys.argv = ['leaders_merge.py', str(W)]; sys.path.insert(0, str(HERE))
    import leaders_merge
    wp = json.load(open(HERE.parent.parent / 'site/data/worldpol.json', encoding='utf-8'))['countries']
    holders = {n: r['name'] for n, r in wp.items() if r.get('name')}
    old = json.load(open(HERE / 'leaders.json', encoding='utf-8'))
    unknown = accept - set(holders)
    if unknown: sys.exit(f'--accept: no such country {sorted(unknown)}')
    rows, fresh, check = merge(old, leaders_merge.rows()[0], holders, accept)
    json.dump(rows, open(HERE / 'leaders.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    fx = json.load(open(HERE / 'fixes.json', encoding='utf-8'))
    for n, name in holders.items():
        if fx['for'].get(n) != name:
            for k in ('tenure', 'skip', 'party', 'partyNote'): fx[k].pop(n, None)
            fx['for'][n] = name
    json.dump(fx, open(HERE / 'fixes.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(run('build.py').split('\n')[0])
    for n in fresh: print('NEW LEADER', n, '|', (old.get(n) or {}).get('name'), '->', json.dumps(rows[n], ensure_ascii=False))
    for n in holders:
        if n not in rows: print('NO ROW', n, holders[n], '(skip entry in fixes.json, or the leader was not fetched)')
    for c in check: print('CHECK', *c, sep=' | ')
    need = {n: {'leader': holders[n], 'office': wp[n]['title'], 'party': rows[n].get('party'), 'need': [k for k in ('pos', 'since') if k not in rows[n]]}
            for n in fresh if any(k not in rows[n] for k in ('pos', 'since'))}
    if need:
        p = HERE / 'jobs' / f'gaps-{datetime.date.today():%Y-%m}.json'; p.parent.mkdir(exist_ok=True)
        json.dump(need, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('NEEDS HELPER', p, sorted(need))


if __name__ == '__main__': main(sys.argv[1:])
