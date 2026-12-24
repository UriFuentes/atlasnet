"""Raw material for leaders.json: each power holder's Wikipedia article (infobox offices, term starts, party) and Wikidata
position (P39 + P580) and party (P102) statements. Usage: python leaders_fetch.py <work dir>  -> <work dir>/raw.json"""
import json, pathlib, re, sys, time, urllib.error, urllib.parse, urllib.request
HERE = pathlib.Path(__file__).resolve().parent
W = pathlib.Path(sys.argv[1])
UA = {'User-Agent': 'atlas-map-data/1.0 (static data build script)'}


# names whose plain article title is someone else, a disambiguation page or missing
TITLES = {'Philip Davis': 'Philip Davis (Bahamian politician)', 'Mark Brown': 'Mark Brown (Cook Islands politician)', 'John Lee': 'John Lee Ka-chiu',
          'Chris Thomas': 'Chris Thomas (Manx politician)', 'Albert II': 'Albert II, Prince of Monaco', 'Daniel Ortega and Rosario Murillo': 'Daniel Ortega',
          'Salman': 'Salman of Saudi Arabia', 'Mark Phillips': 'Mark Phillips'}


def get(url, data=None):
    for i in range(7):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, data, UA), timeout=50))
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504): raise
            time.sleep(max(int(e.headers.get('Retry-After') or 0), 4 * 2 ** min(i, 4)))  # the sites rate-limit bots: wait at least as long as they ask
    raise RuntimeError(url[:100])


def articles(titles, prop='revisions|pageprops', rv=True):
    """title -> {title, text, qid}, following redirects"""
    cache = W / 'articles.json'  # a rerun continues where the last one stopped
    out = json.load(open(cache)) if rv and cache.exists() else {}
    titles = [t for t in titles if t not in out]
    for i in range(0, len(titles), 25):
        t = titles[i:i + 25]
        q = {'action': 'query', 'format': 'json', 'formatversion': 2, 'redirects': 1, 'prop': prop, 'titles': '|'.join(t)}
        if rv: q.update(rvprop='content', rvslots='main', rvsection=0)
        d = get('https://en.wikipedia.org/w/api.php', urllib.parse.urlencode(q).encode())['query']
        m = {}
        for k in ('normalized', 'redirects'):
            for r in d.get(k, []): m[r['from']] = r['to']
        pages = {p['title']: p for p in d['pages']}
        for a in t:
            b = a
            for _ in range(4): b = m.get(b, b)
            p = pages.get(b)
            if p and not p.get('missing'):
                out[a] = {'title': b, 'text': p['revisions'][0]['slots']['main']['content'] if rv else None, 'qid': p.get('pageprops', {}).get('wikibase_item'),
                          'dis': 'disambiguation' in p.get('pageprops', {})}
        if rv: json.dump(out, open(cache, 'w'), ensure_ascii=False)
        time.sleep(3)
    return out


if __name__ == '__main__':
    wp = json.load(open(HERE.parent.parent / 'site/data/worldpol.json', encoding='utf-8'))['countries']
    who = {n: r['name'] for n, r in wp.items() if r['who'] != 'none' and r.get('name')}
    TITLES.update(json.load(open(HERE / 'fixes.json', encoding='utf-8')).get('titles', {}))  # {leader name: article title}, added by monthly runs
    got = articles(sorted({TITLES.get(x, x) for x in who.values()}))
    art = {x: got[TITLES.get(x, x)] for x in who.values() if TITLES.get(x, x) in got}
    # party articles: links in each infobox's party field
    links = {}
    for x, a in art.items():
        m = re.search(r'^\s*\|\s*party\s*=(.*?)(?=^\s*\|\s*[\w ]+=|^\s*\}\})', a['text'] or '', re.S | re.M)
        links[x] = [l.split('#')[0].strip() for l in re.findall(r'\[\[([^\]|]+)', re.sub(r'<ref.*?(/>|</ref>)', '', m[1], flags=re.S))][:4] if m else []
    parties = articles(sorted({l for v in links.values() for l in v if l and ':' not in l}))
    qs = [a['qid'] for a in art.values() if a['qid']]
    wd = {}
    for i in range(0, len(qs), 80):
        q = 'SELECT ?p ?o ?oLabel ?s ?e ?party ?partyLabel WHERE { VALUES ?p {%s} { ?p p:P39 ?st . ?st ps:P39 ?o . ?st pq:P580 ?s . OPTIONAL { ?st pq:P582 ?e } } UNION { ?p p:P102 ?pt . ?pt ps:P102 ?party . FILTER NOT EXISTS { ?pt pq:P582 ?x } } SERVICE wikibase:label { bd:serviceParam wikibase:language "en" } }' % ' '.join('wd:' + x for x in qs[i:i + 80])
        for b in get('https://query.wikidata.org/sparql', urllib.parse.urlencode({'query': q, 'format': 'json'}).encode())['results']['bindings']:
            p = wd.setdefault(b['p']['value'].rsplit('/', 1)[1], {'pos': [], 'party': []})
            if 'o' in b: p['pos'].append([b['oLabel']['value'], b['s']['value'][:10], b.get('e', {}).get('value', '')[:10]])
            else: p['party'].append([b['partyLabel']['value'], b['party']['value'].rsplit('/', 1)[1]])
        time.sleep(1)
    out = {n: {'name': nm, 'title': wp[n]['title'], **({'art': art[nm]['title'], 'dis': art[nm]['dis'], 'qid': art[nm]['qid'], 'text': art[nm]['text'][:30000], 'parties': [[l, parties[l]['title'], parties[l]['text'][:12000]] for l in links[nm] if l in parties], 'wd': wd.get(art[nm]['qid'])} if nm in art else {'art': None})} for n, nm in who.items()}
    json.dump(out, open(W / 'raw.json', 'w'), ensure_ascii=False)
    print(len(out), 'leaders; no article:', [(n, r['name']) for n, r in out.items() if not r['art'] or r['dis']])
