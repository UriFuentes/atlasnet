"""Read chamber composition straight from Wikipedia infoboxes and compare it with ATLAS.

No agent is involved: the script fetches each chamber article's rendered lead section
(MediaWiki API, action=parse, section 0), reads the infobox "Political groups" row and
compares every party's bloc (government / supports government / opposition / other) and
seat count with site/data/politics.json.

Usage (from the repo root):
  python pipelines/politics/wiki_sync.py                 # fetch (cached 24 h) + report
  python pipelines/politics/wiki_sync.py --only Russia Egypt
  python pipelines/politics/wiki_sync.py --apply-sides   # also write side changes

Outputs pipelines/politics/wiki_sync/report.md (readable) and report.json (machine).
Every reading carries a permanent link to the exact revision it came from (oldid).

Seats are never written: they change only from certified results, so seat differences are
reported for a person to check. --apply-sides writes only government/opposition sides of
parties that matched unambiguously, into politics.json and side_overrides.json.
"""
import argparse, difflib, json, os, re, sys, time, unicodedata, urllib.error, urllib.parse, urllib.request
from bs4 import BeautifulSoup, NavigableString, Tag

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
POL = os.path.join(ROOT, 'site', 'data', 'politics.json')
OVR = os.path.join(ROOT, 'pipelines', 'politics', 'side_overrides.json')
ALIAS = os.path.join(ROOT, 'pipelines', 'politics', 'wiki_aliases.json')
OUT = os.path.join(ROOT, 'pipelines', 'politics', 'wiki_sync')
CACHE = os.path.join(os.environ.get('TEMP') or '/tmp', 'atlas-wiki-cache')
API = 'https://en.wikipedia.org/w/api.php'
UA = {'User-Agent': 'atlas-wiki-sync/1.0 (static site data check; python urllib)'}

# ---------------------------------------------------------------- fetching
_last = [0.0]
def fetch(title, max_age=86400):
    """One page's rendered lead section, cached (missing pages too). Paced and polite:
    at most one request every 1.5 s, and a 429/503 waits for Retry-After before trying again."""
    os.makedirs(CACHE, exist_ok=True)
    fn = os.path.join(CACHE, re.sub(r'[^\w.-]+', '_', title) + '.json')
    if os.path.exists(fn) and time.time() - os.path.getmtime(fn) < max_age:
        return json.load(open(fn, encoding='utf-8'))
    q = urllib.parse.urlencode({'action': 'parse', 'page': title, 'prop': 'text|revid',
                                'section': 0, 'redirects': 1, 'format': 'json', 'formatversion': 2,
                                'disablelimitreport': 1, 'maxlag': 5})
    J = None
    for attempt in range(6):
        time.sleep(max(0, _last[0] + 1.5 - time.time())); _last[0] = time.time()
        try:
            J = json.load(urllib.request.urlopen(urllib.request.Request(API + '?' + q, headers=UA), timeout=30))
            if J.get('error', {}).get('code') == 'maxlag':
                time.sleep(10); continue
            break
        except urllib.error.HTTPError as e:
            if e.code in (429, 503):
                wait = int(e.headers.get('Retry-After') or 0) or 15 * (attempt + 1)
                print(f'  {e.code} from Wikipedia, waiting {wait}s', flush=True); time.sleep(wait); continue
            return {'error': f'HTTP {e.code}'}
        except Exception as e:
            time.sleep(5 * (attempt + 1)); J = {'error': {'info': str(e), 'transient': 1}}
    if J is None: return {'error': 'rate limited, gave up'}
    if 'error' in J:
        r = {'error': J['error'].get('info', 'api error')}
        if J['error'].get('code') == 'missingtitle': json.dump(r, open(fn, 'w', encoding='utf-8'))
        return r
    P = J['parse']
    r = {'title': P['title'], 'revid': P['revid'], 'html': P['text']}
    json.dump(r, open(fn, 'w', encoding='utf-8'))
    return r

def title_from_url(u):
    m = re.search(r'wikipedia\.org/wiki/([^#?]+)', u or '')
    return urllib.parse.unquote(m.group(1)).replace('_', ' ') if m else None

# ---------------------------------------------------------------- parsing
SEATS = re.compile(r'\((\d[\d,]*)\)\s*$')
def bloc_of(h):
    s = h.lower()
    if re.search(r'supported by|confidence|supply|support', s): return 'support'
    if re.search(r'opposition', s) and not re.search(r'government', s): return 'opp'
    if re.search(r'government|ruling|coalition|cabinet|majority|governing', s): return 'gov'
    if re.search(r'presiding|speaker|chair', s): return 'skip'
    return 'none'  # "Other parties", "Non-partisan", "Independents", "Vacant", ...

def clean(t):
    t = re.sub(r'\[\s*\w{1,3}\s*\]', '', t)          # footnote markers [a] [1]
    t = re.sub(r'\(\s*(\d[\d,]*)\s*\)', r'(\1)', t)  # "( 37 )" from linked counts
    t = re.sub(r'\(\s+', '(', re.sub(r'\s+\)', ')', t))
    t = unicodedata.normalize('NFKC', t).replace('ِ', '')
    return re.sub(r'\s+', ' ', t).strip()

def strip_nested(el):
    el = BeautifulSoup(str(el), 'lxml').find(el.name)
    for x in el.find_all(['sup', 'style', 'link']): x.decompose()
    for x in el.find_all(['dl', 'ul', 'ol']): x.decompose()
    return el

def parse_groups(html):
    S = BeautifulSoup(html, 'lxml')
    rows = [th for th in S.select('table.infobox th')
            if re.search(r'political\s+group|parliamentary\s+group|^\s*groups\s*$', th.get_text(' '), re.I)]
    if not rows: return None
    td = rows[0].find_next_sibling('td') or rows[0].find_next('td')
    for x in td.find_all(['style', 'link']): x.decompose()
    entries, heads = [], []
    cur = None
    swatches = td.select('span.legend-color')
    # Walk every element in order; a heading is bold text (or a plain div) that is not inside a swatch entry.
    def entry_container(sw):
        # the nearest ancestor whose text carries a seat count: "NDA (319)", "<li>… Labour (404)</li>"
        for a in sw.parents:
            if a is td: return sw.parent
            if re.search(r'\(\s*\d[\d,]*\s*\)', clean(a.get_text(' '))): return a
        return sw.parent
    conts, bold = [], set()
    for sw in swatches:
        c = entry_container(sw)
        if c not in conts: conts.append(c)
        # a swatch inside bold text is an alliance row (India's NDA / INDIA), not a party
        if any(x.name in ('b', 'strong') for x in sw.parents if x is not td and td in x.parents): bold.add(id(c))
    cont_set = set(id(c) for c in conts)
    def inside_entry(el):
        return any(id(a) in cont_set for a in el.parents) or id(el) in cont_set
    order = []
    for el in td.descendants:
        if not isinstance(el, Tag): continue
        if id(el) in cont_set: order.append(('e', el))
        elif el.name in ('b', 'strong', 'dt') and not inside_entry(el) and not el.select('span.legend-color'):
            order.append(('h', el))
        elif el.name == 'div' and not el.select('span.legend-color') and not inside_entry(el) and el.get_text(strip=True) and not el.find(['b', 'div']):
            order.append(('h', el))
    for kind, el in order:
        if kind == 'h':
            t = clean(el.get_text(' '))
            m = SEATS.search(t) or re.search(r'\((\d+)\)', t)
            cur = {'text': t, 'bloc': bloc_of(t), 'seats': int(m.group(1).replace(',', '')) if m else None, 'n': 0}
            heads.append(cur)
            continue
        depth = sum(1 for a in el.parents if id(a) in cont_set)
        se = strip_nested(el)
        t = clean(se.get_text(' '))
        m = SEATS.search(t) or re.search(r'\((\d[\d,]*)\)', t)
        if not m: continue
        a = se.find('a', href=re.compile(r'^/wiki/'))
        name = clean(SEATS.sub('', t))
        links = [urllib.parse.unquote(x['href'][6:]).replace('_', ' ') for x in se.find_all('a', href=re.compile(r'^/wiki/')) if not re.fullmatch(r'\d+', x.get_text(strip=True))]
        group = id(el) in bold
        loose = not any(x.name in ('ul', 'ol', 'dl') for x in el.parents)
        bloc = cur['bloc'] if cur else None
        if VAC.search(name) or (loose and IND.search(name) and not group): bloc = 'none'
        e = {'name': name, 'links': links, 'seats': int(m.group(1).replace(',', '')),
             'bloc': bloc, 'head': cur['text'] if cur else None, 'depth': depth, 'group': group,
             'loose': loose, 'hidx': len(heads)}
        if cur: cur['n'] += 1
        entries.append(e)
    # An unlisted row followed by a list that adds up to it is an alliance (Rajya Sabha's "NDA (152)").
    for i, e in enumerate(entries):
        if not e['loose'] or e['group']: continue
        kids = []
        for f in entries[i + 1:]:
            if f['loose'] or f['hidx'] != e['hidx']: break
            if f['depth'] == e['depth']: kids.append(f['seats'])
        if kids and sum(kids) == e['seats']: e['group'] = True
    # A heading with a count but no entries under it ("Independents (11)") is an entry itself.
    for h in heads:
        if h['n'] == 0 and h['seats'] and h['bloc'] in ('none',) and re.search(r'independ|vacant|non-?attached|unaffiliated', h['text'], re.I):
            entries.append({'name': SEATS.sub('', h['text']).strip(), 'links': [], 'seats': h['seats'], 'bloc': 'none', 'head': h['text'], 'depth': 0, 'group': False, 'loose': True, 'hidx': 0})
    split = any(e['bloc'] in ('gov', 'opp', 'support') for e in entries)
    return {'entries': entries, 'heads': heads, 'split': split, 'rows': len(rows),
            'lead': norm(S.get_text(' ')[:6000])}

# ---------------------------------------------------------------- matching
GENERIC = {'party', 'the', 'of', 'and', 'for', 'national', 'political', 'movement', 'de', 'la', 'del', 'des', 'du', 'le', 'el', 'al'}
def norm(s):
    s = re.sub(r'[‐-―−/·•]', ' ', s or '')  # dashes would vanish in the ascii step
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'\(.*?\)', ' ', s)
    s = s.replace('&', ' and ')
    return re.sub(r'[^a-z0-9]+', ' ', s).strip()
def keys(s):
    n = norm(s); return {n, ' '.join(w for w in n.split() if w not in GENERIC)} - {''}
IND = re.compile(r'independ|non.?attached|non.?inscrit|unaffiliated|non.?partisan|no party', re.I)
VAC = re.compile(r'vacan', re.I)
IND_START = re.compile(r'\s*(independ|non.?attached|non.?inscrit|unaffiliated|non.?partisan|no party|ind\.?$)', re.I)

def match(entries, parties, aliases):
    """Return {atlas party index: [entry]}; prefers top-level entries, then sub-entries."""
    res, used = {}, set()
    def cands(p):
        return keys(p['name']) | keys(p.get('short') or '') | keys(re.sub(r'\s*\(.*', '', p['name']))
    def score(e, p):
        pk = cands(p)
        al = aliases.get(e['name']) or next((aliases[l] for l in e['links'] if l in aliases), None)
        if al: return 3 if al in (p['name'], p.get('short')) else 0
        if IND_START.match(p['name']) or IND_START.match(p.get('short') or ''):
            if IND_START.match(e['name']) or (len(e['links']) == 1 and IND.search(e['links'][0])): return 2.5
        if VAC.search(p['name']) and VAC.search(e['name']): return 2.5
        ek = keys(e['name']).union(*[keys(l) for l in e['links']]) if e['links'] else keys(e['name'])
        if pk & ek: return 2
        best = max((difflib.SequenceMatcher(None, a, b).ratio() for a in pk for b in ek if len(a) > 3 and len(b) > 3), default=0)
        if best >= 0.88: return 1 + best
        # a shared acronym token ("PD" in "PD-IDP"), only with identical seats
        acr = set(norm(p.get('short') or '').split()) - GENERIC
        if e['seats'] == p['seats'] and acr and acr <= set(norm(e['name']).split()): return 1.2
        # partial name ("PD-IDP" / "Democratic Party (Italy)" vs "Democratic Party-IDP"): only with identical seats
        if e['seats'] == p['seats'] and any(set(a.split()) <= set(b.split()) or set(b.split()) <= set(a.split())
                                            for a in pk for b in ek if len(a) > 3 and len(b) > 3): return 1.5
        return 0
    # Biggest parties first; best name score, then closest seat count, then shallowest row; alliances last.
    for i in sorted(range(len(parties)), key=lambda i: -parties[i]['seats']):
        p = parties[i]
        sc = [(score(e, p), -abs(e['seats'] - p['seats']), -e['group'], -e['depth'], j)
              for j, e in enumerate(entries) if j not in used]
        sc = [x for x in sc if x[0] > 0]
        if not sc: continue
        sc.sort(reverse=True)
        if len(sc) > 1 and sc[0][:4] == sc[1][:4] and sc[0][0] < 3: continue  # ambiguous
        j = sc[0][-1]; res[i] = entries[j]; used.add(j)
    return res, used

# ---------------------------------------------------------------- compare
def compare(country, ch, parsed, aliases):
    parties = ch['parties']
    m, used = match(parsed['entries'], parties, aliases.get(country, {}).get(ch['name'], {}) | aliases.get(country, {}).get('*', {}))
    rows, side_changes, seat_diffs, kept = [], [], [], []
    reviewed = aliases.get('_reviewed', {}).get(f'{country} / {ch["name"]}', {})
    for i, p in enumerate(parties):
        e = m.get(i)
        if not e:
            rows.append({'party': p['name'], 'short': p.get('short'), 'atlas_side': p.get('side'), 'atlas_seats': p['seats'], 'wiki': None}); continue
        ws = e['bloc'] if parsed['split'] else 'none'
        if ws == 'skip': ws = None
        r = {'party': p['name'], 'short': p.get('short'), 'atlas_side': p.get('side'), 'atlas_seats': p['seats'],
             'wiki': e['name'], 'wiki_head': e['head'], 'wiki_side': ws, 'wiki_seats': e['seats']}
        rows.append(r)
        rv = reviewed.get(p.get('short') or p['name'])
        if ws and ws != (p.get('side') or 'none'):
            if rv and rv.get('side') == (p.get('side') or 'none'): r['reviewed'] = rv['why']; kept.append(r)
            else: side_changes.append(r)
        if e['seats'] != p['seats']: seat_diffs.append(r)
    leaf = [e for e in parsed['entries'] if e['depth'] == 0 and not e['group'] and e['bloc'] != 'skip']
    top = [e for j, e in enumerate(parsed['entries']) if j not in used and e in leaf]
    wiki_total = sum(e['seats'] for e in leaf)
    return {'rows': rows, 'side_changes': side_changes, 'seat_diffs': seat_diffs, 'reviewed_kept': kept,
            'unmatched_atlas': [r for r in rows if not r['wiki']], 'unmatched_wiki': top,
            'wiki_total': wiki_total, 'atlas_total': ch.get('total'), 'split': parsed['split']}

# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', nargs='*'); ap.add_argument('--apply-sides', action='store_true')
    ap.add_argument('--refetch', action='store_true')
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    D = json.load(open(POL, encoding='utf-8'))
    aliases = json.load(open(ALIAS, encoding='utf-8')) if os.path.exists(ALIAS) else {}
    titles = (aliases.get('_titles') or {})
    report, applied = [], []
    for c, d in D['countries'].items():
        if a.only and c not in a.only: continue
        for ch in d.get('chambers') or []:
            if not ch.get('parties'): continue
            key = f'{c} / {ch["name"]}'
            item = {'country': c, 'chamber': ch['name']}
            report.append(item)
            age = 0 if a.refetch else 86400
            # 1. a title pinned in wiki_aliases.json, 2. the chamber's source if it is a Wikipedia page,
            # 3. the usual chamber-article titles. The first page with a political-groups row wins.
            tries = [titles.get(key), title_from_url(ch.get('source'))] if titles.get(key) else                     [title_from_url(ch.get('source')), f'{ch["name"]} ({c})', f'{ch["name"]} of {c}', ch['name']]
            tries = [x for i, x in enumerate(tries) if x and x not in tries[:i]]
            P = g = None; errs = []
            for t in tries:
                Q = fetch(t, age)
                if 'error' in Q: errs.append(f'{t}: {Q["error"]}'); continue
                gq = parse_groups(Q['html'])
                if not (gq and gq['entries']):
                    errs.append(f'{t}: no political-groups row'); continue
                if t != titles.get(key):
                    # an unpinned title must be about this country and this one chamber
                    cw = [w for w in norm(c).split() if len(w) > 3 and w not in GENERIC] or norm(c).split()
                    if not any(w in gq['lead'] or w in norm(Q['title']) for w in cw):
                        errs.append(f'{t}: not about {c}'); continue
                    chw = set(norm(re.sub(r'\(.*', '', ch['name'])).split()) - GENERIC - set(norm(c).split())
                    if not chw <= set(norm(Q['title']).split()):
                        errs.append(f'{t}: redirects to {Q["title"]}'); continue
                    if gq['rows'] > 1:
                        errs.append(f'{t}: covers {gq["rows"]} chambers'); continue
                P, g = Q, gq; break
            if not P:
                item['status'] = 'not found: ' + '; '.join(errs) + ' (pin a title in wiki_aliases.json _titles)'; continue
            item['title'] = P['title']
            item['guessed_title'] = not titles.get(key) and P['title'] != title_from_url(ch.get('source'))
            item['url'] = f"https://en.wikipedia.org/w/index.php?title={urllib.parse.quote(P['title'].replace(' ', '_'))}&oldid={P['revid']}"
            item.update(compare(c, ch, g, aliases))
            n = len(item['side_changes']) + len(item['seat_diffs']) + len(item['unmatched_atlas']) + len(item['unmatched_wiki'])
            item['status'] = 'match' if n == 0 else 'differs'
            if a.apply_sides and item['side_changes']:
                by = {r['party']: r['wiki_side'] for r in item['side_changes']}
                for p in ch['parties']:
                    if p['name'] in by: p['side'] = by[p['name']]
                applied.append((c, ch['name'], by))
    os.makedirs(OUT, exist_ok=True)
    stamp = time.strftime('%Y-%m-%d')
    json.dump({'generated': stamp, 'chambers': report}, open(os.path.join(OUT, 'report.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    write_md(report, stamp)
    if applied:
        json.dump(D, open(POL, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        O = json.load(open(OVR, encoding='utf-8'))
        for c, chn, by in applied:
            ch = next(x for x in D['countries'][c]['chambers'] if x['name'] == chn)
            sh = {p['name']: p.get('short') or p['name'] for p in ch['parties']}
            O.setdefault(c, {}).setdefault(chn, {}).update({sh[k]: v for k, v in by.items()})
        json.dump(O, open(OVR, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    from collections import Counter
    print(Counter(r['status'].split(':')[0] for r in report))
    print('side changes:', sum(len(r.get('side_changes', [])) for r in report),
          '| seat diffs:', sum(len(r.get('seat_diffs', [])) for r in report),
          '| applied sides in', len(applied), 'chambers')

def write_md(report, stamp):
    L = [f'# Wikipedia infobox check, {stamp}', '',
         'Generated by `pipelines/politics/wiki_sync.py`. Sides = the bloc headings in each chamber\'s Wikipedia infobox. '
         'Seats are never changed from this report: confirm against certified results first.', '']
    from collections import Counter
    L.append('Status: ' + ', '.join(f'{k} {v}' for k, v in Counter(r['status'].split(':')[0] for r in report).items()))
    L.append('')
    for r in report:
        if r['status'] == 'match': continue
        L.append(f"## {r['country']} / {r['chamber']}")
        if r.get('url'): L.append(f"Source: {r['url']}" + (' (article found by title guess: check it is this chamber)' if r.get('guessed_title') else ''))
        if r['status'] != 'differs': L += [f"- {r['status']}", '']; continue
        if not r['split']: L.append('- Wikipedia shows no government/opposition split for this chamber.')
        for x in r['side_changes']:
            L.append(f"- SIDE {x['short'] or x['party']}: ATLAS {x['atlas_side']} -> Wikipedia {x['wiki_side']} (under \"{x['wiki_head']}\")")
        for x in r.get('reviewed_kept', []):
            L.append(f"- kept {x['short'] or x['party']} as {x['atlas_side']} (Wikipedia: {x['wiki_side']}), reviewed: {x['reviewed']}")
        for x in r['seat_diffs']:
            L.append(f"- SEATS {x['short'] or x['party']}: ATLAS {x['atlas_seats']} vs Wikipedia {x['wiki_seats']}")
        for x in r['unmatched_atlas']:
            L.append(f"- ATLAS only: {x['party']} ({x['atlas_seats']})")
        for x in r['unmatched_wiki']:
            L.append(f"- Wikipedia only: {x['name']} ({x['seats']}) under \"{x['head']}\"")
        if r['wiki_total'] != r['atlas_total']: L.append(f"- TOTAL: ATLAS {r['atlas_total']} vs Wikipedia {r['wiki_total']}")
        L.append('')
    open(os.path.join(OUT, 'report.md'), 'w', encoding='utf-8').write('\n'.join(L))

if __name__ == '__main__':
    main()
