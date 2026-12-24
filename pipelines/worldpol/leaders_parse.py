"""raw.json (leaders_fetch.py) -> parsed.json: for each power holder, the current top office's start per the Wikipedia infobox and per
Wikidata, and the start of the unbroken spell as head of state or government (back-to-back top posts, gaps up to 45 days).
Usage: python leaders_parse.py <work dir>"""
import datetime as D, json, pathlib, re, sys
W = pathlib.Path(sys.argv[1])
MON = {m: i + 1 for i, m in enumerate('january february march april may june july august september october november december'.split())}
TOP = re.compile(r"president|prime minister|premier|chancellor|taoiseach|head of (state|government|the government)|king\b|sultan|emir|prince|pope|supreme leader|chief minister|chief executive|governor|council of ministers|sovereignty council|mayor|state affairs|monarch|minister-president|amir|first minister|leader of afghanistan|mpsr|cnsp|junta|bishop of rome|l[øo]gma[ðd]ur|lantr[åa]d", re.I)
NOT = re.compile(r"vice|privy|lieutenant|deputy|assembly|parliament|senate|party|former|council of the european|african union|ecowas|european council|speaker|chamber|crown prince|(?<!prime )(?<!chief )(?<!first )minister (of|for)|region|university|federation of|bank|committee|league|movement|opposition|general secretary|secretary|african union|european union|academy|court |mayor of|association|governor of (?!(guam|puerto|american|the northern|the u|the united|the falk))|pro tempore|elect|commission(?!er)|house|bureau|group|club|city|province|congress|order of|g20|brics|asean|apec|commonwealth|caricom|non-aligned|cooperation|conference|community", re.I)


def date(t):
    t = re.sub(r'<!--.*?-->|<ref.*?(/>|</ref>)', '', t, flags=re.S)
    m = re.search(r'\{\{\s*(?:start date|dts|start date and age)[^|]*\|(?:df=\w+\|)?(\d{4})\|(\d+)\|(\d+)', t, re.I)
    if m: return '%04d-%02d-%02d' % tuple(map(int, m.groups()))
    t = re.sub(r'[\[\]]|\{\{nowrap\||&nbsp;', ' ', t)
    m = re.search(r'(\d{1,2})\s+([A-Z][a-z]+),?\s+(\d{4})', t)
    if m and m[2].lower() in MON: return '%s-%02d-%02d' % (m[3], MON[m[2].lower()], int(m[1]))
    m = re.search(r'([A-Z][a-z]+)\s+(\d{1,2}),?\s+(\d{4})', t)
    if m and m[1].lower() in MON: return '%s-%02d-%02d' % (m[3], MON[m[1].lower()], int(m[2]))
    m = re.search(r'([A-Z][a-z]+)\s+(\d{4})', t)
    if m and m[1].lower() in MON: return '%s-%02d' % (m[2], MON[m[1].lower()])
    m = re.search(r'\b(1[89]\d\d|20\d\d)\b', t)
    return m[1] if m else None


clean = lambda t: re.sub(r"\s+", ' ', re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r'\1', re.sub(r'<[^>]*>|\{\{\w+\||\}\}|\'\'+', '', re.sub(r'<ref.*?(/>|</ref>)', '', t, flags=re.S)))).strip()


def infobox(text):
    """[(office, start, end or None)] and the party field"""
    i = text.lower().find('{{infobox')
    f, party = {}, None
    for m in re.finditer(r'^\s*\|\s*([\w ]+?)\s*=[ \t]*(.*?)(?=^\s*\||^\s*\}\}|\Z)', text[i:] if i >= 0 else '', re.S | re.M):
        k, v = m[1].lower().replace('_', '').replace(' ', ''), m[2]
        if k == 'party' and not party: party = clean(v)[:200]
        f.setdefault(k, v)
    out = []
    for k in list(f):
        m = re.fullmatch(r'(office|jrsr|title|succession)(\d*)', k)
        if not m or not f[k].strip(): continue
        n = m[2]
        if 'termstart' + n in f or 'term' + n in f:
            e, s = f.get('termend' + n, ''), f.get('termstart' + n) or f.get('term' + n, '')
        elif 'reign' + n in f or 'reignstart' + n in f: s = f.get('reignstart' + n) or f['reign' + n]; e = '' if re.search('present', s) else s
        else: continue
        ed = None if re.search(r'present|incumbent', e, re.I) else date(e)
        out.append([clean(f[k])[:110], date(s), ed])
    return out, party


# words that tie an office to its country where the country's name itself does not appear
AKA = {'Czechia': 'czech', 'Cabo Verde': 'cape verde', 'Netherlands': 'netherlands', "Côte d'Ivoire": 'ivory coast|ivoire', 'Turkey': 'turkey|türkiye', 'DR Congo': 'democratic republic of the congo',
       'Congo': 'republic of the congo', 'U.S. Virgin Islands': 'virgin islands', 'St. Kitts and Nevis': 'saint kitts', 'St. Vincent and the Grenadines': 'saint vincent', 'St-Martin': 'saint martin',
       'St. Pierre and Miquelon': 'saint pierre', 'Vatican': 'pope|vatican|rome', 'North Korea': 'state affairs|supreme leader|north korea', 'Pitcairn Is.': 'pitcairn', 'Taiwan': 'republic of china|taiwan',
       'Yemen': 'presidential leadership|yemen', 'Myanmar': 'myanmar|state administration', 'Sudan': 'sovereignty council', 'Guernsey': 'policy', 'Bosnia and Herzegovina': 'council of ministers|bosnia',
       'Ireland': 'taoiseach|ireland', 'Faroe Islands': 'faroe', 'Åland': 'åland|lantråd', 'Palestine': 'palestin', 'China': "people's republic of china|china", 'Timor-Leste': 'timor', 'Eswatini': 'eswatini|swaziland',
       'Burkina Faso': 'burkina', 'Belarus': 'belarus', 'Tajikistan': 'tajikistan|supreme assembly', 'Chad': 'chad|transitional military'}


def full(d): return D.date(*[int(x) for x in (d + '-01-01')[:10].split('-')]) if d else None


def spell(rows, country):
    """rows of top posts -> (start of current post, start of unbroken spell, current post)"""
    rx = re.compile(AKA.get(country) or re.escape(country), re.I)
    rows = [r for r in rows if r[1] and TOP.search(r[0]) and rx.search(r[0]) and not NOT.search(r[0].replace('of the state affairs commission', ''))]
    cur = sorted((r for r in rows if not r[2]), key=lambda r: r[1])
    if not cur: return None
    s = cur[0][1]
    while True:
        p = [r for r in rows if r[1] < s and r[2] and (full(s) - full(r[2])).days <= 45]
        if not p: break
        s = min(r[1] for r in p)
    return [cur[-1][1], s, cur[-1][0]]


if __name__ == '__main__':
    raw, out = json.load(open(W / 'raw.json')), {}
    for n, r in raw.items():
        rows, party = infobox(r.get('text') or '')
        wd = (r.get('wd') or {})
        out[n] = {'name': r['name'], 'title': r['title'], 'art': r.get('art'), 'wp': spell(rows, n), 'wd': spell([[a, b, c or None] for a, b, c in wd.get('pos', [])], n), 'party': party, 'wdParty': wd.get('party', []), 'rows': rows}
    json.dump(out, open(W / 'parsed.json', 'w'), ensure_ascii=False, indent=0)
    ended = [(n, o['name'], r) for n, o in out.items() if not o['wp'] for r in o['rows'] if r[2] and r[2] >= '2026-06' and TOP.search(r[0]) and not NOT.search(r[0])]
    print('ENDED per infobox:', ended)
    ok = [n for n, o in out.items() if o['wp'] and o['wd'] and o['wp'][1] == o['wd'][1]]
    print('both agree on the spell:', len(ok))
    for n, o in out.items():
        if n not in ok: print(n, '|', o['name'], '|', o['title'][:40], '| WP', o['wp'], '| WD', o['wd'], '' if o['wp'] else o['rows'][:3])
