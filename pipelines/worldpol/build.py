"""World politics mode data: politics.json + vdem.json + overrides.json + leaders.json -> site/data/worldpol.json.
leaders.json (sourced research, may be missing or partial): {country: {name, since, sinceSrc, party, pos, posText, posSrc, note}}.
A row is used only when its name still matches the power holder in politics.json; anything without a source is dropped."""
import json, pathlib, re
HERE = pathlib.Path(__file__).resolve().parent
SITE = HERE.parent.parent / 'site' / 'data'
load = lambda p: json.load(open(p, encoding='utf-8'))
POS = ['far-left', 'left', 'centre-left', 'centre', 'centre-right', 'right', 'far-right', 'big-tent', 'none']
TERR = re.compile(r'territory|dependency|collectivity|special administrative|commonwealth of the united states|kingdom of the netherlands|kingdom of denmark|region of finland', re.I)
RULES = [  # first match wins
    ('territory', TERR),
    ('transitional', re.compile(r'junta|military transitional|military-led|provisional unitary|transitional (government|constitutional)', re.I)),
    ('theocratic', re.compile(r'theocra', re.I)),
    ('one_party', re.compile(r'(?<!de facto )one-party', re.I)),
    ('ruling_mon', re.compile(r'absolute monarchy|semi-constitutional', re.I)),
    ('const_mon', re.compile(r'monarchy', re.I)),
    ('semi', re.compile(r'semi-presidential', re.I)),
    ('parl_rep', re.compile(r'parliamentary', re.I)),
    ('presidential', re.compile(r'presidential', re.I)),
]


def form_of(name, system, ov):
    if name in ov: return ov[name][0], ov[name][1]
    for k, rx in RULES:
        if rx.search(system or ''): return k, None
    return None, None


def power_of(name, d, form, vd, ov):
    """-> (office, basis, note). V-Dem's relative power of the two offices decides; otherwise the constitutional form."""
    if name in ov: return ov[name][0], 'manual', ov[name][1]
    has_hog = bool((d['leaders'].get('headOfGovernment') or {}).get('name'))
    if not has_hog: return 'hos', 'single', None
    v = vd.get(name)
    if v and v['hos'] is not None and v['hog'] is not None and v['hos'] != v['hog'] and form != 'territory':
        return ('hos' if v['hos'] > v['hog'] else 'hog'), 'vdem', None
    return ('hos' if form in ('presidential', 'ruling_mon', 'one_party', 'theocratic') else 'hog'), 'form', None


def build():
    pol, vdem, ov = load(SITE / 'politics.json'), load(HERE / 'vdem.json'), load(HERE / 'overrides.json')
    lp = HERE / 'leaders.json'
    leaders = load(lp) if lp.exists() else {}
    out, stale = {}, []
    for n, d in sorted(pol['countries'].items()):
        form, fnote = form_of(n, d.get('system'), ov['form'])
        who, basis, pnote = power_of(n, d, form, vdem['countries'], ov['power'])
        r = {'form': form, 'rating': (vdem['countries'].get(n) or {}).get('rating'), 'who': who, 'basis': basis}
        if fnote: r['formNote'] = fnote
        if pnote: r['whoNote'] = pnote
        if who != 'none':
            p = d['leaders']['headOfState' if who == 'hos' else 'headOfGovernment'] or {}
            r['name'], r['title'] = p.get('name'), p.get('title')
            l = leaders.get(n)
            if l and l.get('name') != r['name']: stale.append(n); l = None
            if l:
                if l.get('since') and l.get('sinceSrc'): r['since'], r['sinceSrc'] = l['since'], l['sinceSrc']
                if l.get('pos') and l.get('posSrc'):
                    assert l['pos'] in POS, (n, l['pos'])
                    r['pos'], r['posSrc'] = l['pos'], l['posSrc']
                    if l.get('posText'): r['posText'] = l['posText']
                if l.get('party'): r['party'] = l['party']
                if l.get('note'): r['note'] = l['note']
        out[n] = r
    return {'updated': pol['updated'], 'rating': {k: vdem[k] for k in ('version', 'year', 'source', 'doi')}, 'countries': out}, stale


if __name__ == '__main__':
    import collections
    o, stale = build()
    json.dump(o, open(SITE / 'worldpol.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    C = o['countries'].values()
    print(len(o['countries']), 'countries; since', sum('since' in r for r in C), '; pos', sum('pos' in r for r in C), '; stale', stale)
    for f in ('form', 'rating', 'basis', 'who'): print(f, dict(collections.Counter(r[f] for r in C)))
