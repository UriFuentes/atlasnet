"""raw.json + parsed.json + fixes.json + helper_out/*.json -> rows for leaders.json (every start date and position with its source).
Only used by refresh.py, which keeps the rows of leaders who stayed."""
import datetime as D, json, pathlib, re, sys, urllib.parse
HERE = pathlib.Path(__file__).resolve().parent
W = pathlib.Path(sys.argv[1])
load = lambda p: json.load(open(p, encoding='utf-8'))
wiki = lambda t: 'https://en.wikipedia.org/wiki/' + urllib.parse.quote(t.replace(' ', '_'), safe="(),'–-_:")
full = lambda d: D.date(*[int(x) for x in (d + '-01-01')[:10].split('-')])
WORDS = [('far-left', r'far-left'), ('centre-left', r'cent(?:re|er)-left'), ('centre-right', r'cent(?:re|er)-right'), ('far-right', r'far-right'),
         ('left', r'left-wing'), ('right', r'right-wing'), ('big-tent', r'big[- ]tent|catch-?all|syncretic'), ('centre', r'cent(?:re|er)\b(?!-)|centrism|centrist')]


def position(text):
    """first-listed current position of an infobox's position field -> (key, wording)"""
    m = re.search(r'^\s*\|\s*(?:political_)?position\s*=\s*(.*?)(?=^\s*\|\s*[a-z]\w*\s*=|^\s*\}\}\s*$)', text, re.S | re.M)
    if not m: return None
    t = re.sub(r'<!--.*?-->|<ref[^>]*/>|<ref.*?</ref>', '', m[1], flags=re.S)
    if re.search(r'\{\{\s*(cn|citation needed|fact)\b', t, re.I): return None
    for _ in range(4): t = re.sub(r'\{\{\s*(?:refn|efn|cref|efn-ua|sfn)[^{}]*\}\}', '', t, flags=re.I)
    t = re.sub(r"'''\s*(?:\[\[)?(?:Historical|Until|Faction|Fiscal|Social|Before|\d{4}(?:s)?\s*[–-]\s*\d{4}).*", '', t, flags=re.S)
    t = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', t)
    t = re.sub(r'\{\{\s*Collapsible.*', '', t, flags=re.S)
    hits = sorted((x.start(), k, x[0]) for k, rx in WORDS for x in [re.search(rx, t, re.I)] if x)
    if not hits: return None
    r = re.search(r'([a-z]+(?:[- ][a-z]+)?)\s+to\s+([a-z]+(?:-[a-z]+)?)', t[hits[0][0]:], re.I)
    w = hits[0][2] + (' to ' + r[2] if r and t[hits[0][0]:].lower().startswith(r[1].lower()) else '')
    ORD = ['far-left', 'left', 'centre-left', 'centre', 'centre-right', 'right', 'far-right']
    end = [k for k, rx in WORDS if r and re.fullmatch(rx, r[2], re.I)]
    wide = ' to ' in w and end and hits[0][1] in ORD and abs(ORD.index(end[0]) - ORD.index(hits[0][1])) > 1  # e.g. centre to right-wing: no single place
    return 'big-tent' if wide else hits[0][1], (w[0].upper() + w[1:].lower()).replace('Center', 'Centre').replace('center', 'centre')


def rows():
    """-> ({country: row}, gaps). A decision in fixes.json or helper_out/ is about one person: it is used only while that leader is still the
    power holder (fixes.json `for`, or the entry's own `leader`)."""
    raw, par, fx = load(W / 'raw.json'), load(W / 'parsed.json'), load(HERE / 'fixes.json')
    arts = {v['title']: v['text'] for v in load(W / 'articles.json').values()}
    wp = load(HERE.parent.parent / 'site/data/worldpol.json')['countries']
    helper = {}
    for f in sorted((HERE / 'helper_out').glob('*.json')): helper.update(load(f))
    out, gap = {}, {'since': [], 'pos': []}
    same = lambda n, who: who == raw[n]['name']
    helper = {n: h for n, h in helper.items() if n in raw and same(n, h.get('leader'))}
    for k in ('tenure', 'skip', 'party', 'partyNote'): fx[k] = {n: v for n, v in fx[k].items() if n in raw and same(n, fx['for'].get(n))}
    for n, r in raw.items():
        if n in fx['skip']: continue
        p, o = par[n], {'name': r['name']}
        if n not in fx['tenure'] and not (p['wp'] or p['wd']):  # the article doesn't show this office: maybe a namesake, so nothing is taken from it
            r = {**r, 'art': None, 'qid': None, 'parties': [], 'text': ''}
        lsrc, wsrc = wiki(r['art']) if r.get('art') else None, 'https://www.wikidata.org/wiki/' + r['qid'] if r.get('qid') else None
        # start of the unbroken spell
        if n in fx['tenure']:
            s, w, note = fx['tenure'][n]
            o['since'], o['sinceSrc'] = s, lsrc if w == 'wp' else wsrc
            if note and not note.startswith(('Wikidata', 'Earlier')): o['note'] = note
        elif p['wp'] or p['wd']:
            a, b = p['wp'] and p['wp'][1], p['wd'] and p['wd'][1]
            if a and b and a != b and abs((full(a) - full(b)).days) > 31: gap['since'].append((n, a, b))
            elif any(x and x[0] != x[1] for x in (p['wp'], p['wd'])): gap['since'].append((n, a, b))  # an earlier post was joined on: often a party or lesser post, so a person or helper decides
            else:
                o['since'], o['sinceSrc'] = (a or b), (lsrc if a else wsrc)
                if a and b and a != b and a[:7] == b[:7]: o['since'] = a[:7]  # they differ by days: only the month is certain
                cur = (p['wp'] or p['wd'])
                if (full(cur[0]) - full(cur[1])).days > 365: o['note'] = 'In the current post since ' + cur[0][:4] + '; head of state or government without a break since ' + cur[1][:4]
        # party and its position
        art = fx['party'][n] if n in fx['party'] else (r['parties'][0][1] if r.get('parties') else None)
        fld = re.search(r'^\s*\|\s*party\s*=(.*?)(?=^\s*\|\s*[\w ]+=|^\s*\}\})', re.sub(r'<ref.*?(?:/>|</ref>)|<!--.*?-->', '', r.get('text') or '', flags=re.S), re.S | re.M)
        if art and n not in fx['party'] and fld and not re.search(r'present', fld[1]) and re.search(r'\(\s*(?:until|before)\b|(?:19|20)\d\d\s*[–-]\s*(?:19|20)\d\d', fld[1].split(']]')[1] if ']]' in fld[1] else '', re.I):
            print('membership ended, decide in fixes.json:', n, art); art = None
        form = wp[n]['form']
        if art and art != 'Independent politician':
            o['party'] = re.sub(r'\s*\([^)]*\)$', '', art)
            q = position(arts.get(art, ''))
            if not q and art in fx['lead']: q = fx['lead'][art]
            if q: o['pos'], o['posText'], o['posSrc'] = q[0], q[1], wiki(art)
        elif art == 'Independent politician' or 'independent' in (p['party'] or '').lower()[:14]:
            o['party'], o['pos'], o['posSrc'] = 'Independent', 'none', lsrc
        elif wp[n]['who'] == 'hos' and (form == 'ruling_mon' or re.search(r'^(king|emir|sultan|pope)', r['title'] or '', re.I)):
            o['pos'], o['posText'], o['posSrc'] = 'none', 'Monarch, no party', lsrc
        if n in fx['partyNote']: o['note'] = '. '.join(x for x in (o.get('note'), fx['partyNote'][n]) if x)
        for k, v in helper.get(n, {}).items():
            if v is not None and k in ('since', 'sinceSrc', 'party', 'pos', 'posText', 'posSrc'): o.setdefault(k, v) if k == 'party' and 'pos' not in helper[n] else o.__setitem__(k, v)
        if 'since' not in o and n not in [g[0] for g in gap['since']]: gap['since'].append(n)
        if 'pos' not in o: gap['pos'].append(n)
        out[n] = o
    return out, gap
