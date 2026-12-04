"""Merge Haiku helper outputs (wave 2+, see ELECTIONS_WORLD.md) into site data.

Usage: python build_world.py <work dir> <site dir> [ISO3 ...]
<work>/out/<ISO3>.json -> <site>/data/elections/<ISO3>.json, merged into <site>/data/elections/index.json.
Elections with no regional results are kept: the app then shows national results on the country outline.
Party colours: given colour > politics.json chamber colour > Wikipedia Module:Political_party (<work>/pp/*.lua) > fallback.
"""
import json, glob, re, os, sys, unicodedata, subprocess
WORK, SITE = sys.argv[1:3]; ONLY = set(sys.argv[3:])
OUT = f'{SITE}/data/elections/'
IDX = json.load(open(f'{WORK}/regions_index.json', encoding='utf-8'))
POL = json.load(open(f'{SITE}/data/politics.json', encoding='utf-8'))['countries']
SPEC = {'far-left': '#8b1a2b', 'left': '#d7263d', 'centre-left': '#f08a6c', 'centre': '#e6d27c', 'centre-right': '#86b6e8', 'right': '#3f7fd0', 'far-right': '#20407e', 'big-tent': '#a194cc'}
FALLBACK = ['#e07a5f', '#3d9970', '#f2cc8f', '#81b29a', '#b388eb', '#ff9f1c', '#2ec4b6', '#e71d36', '#7bdff2', '#c9ada7']
norm = lambda s: re.sub(r'[^a-z0-9]+', ' ', unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()).strip()

full, alt = {}, {}
ent = re.compile(r'\[\s*"((?:[^"\\]|\\.)*)"\s*\]\s*=\s*\{([^}]*)\}'); altre = re.compile(r'\[\s*"((?:[^"\\]|\\.)*)"\s*\]\s*=\s*"((?:[^"\\]|\\.)*)"')
for f in glob.glob(f'{WORK}/pp/*.lua'):
    t = open(f, encoding='utf-8').read(); a = t.find('local alternate'); b = t.find('local full')
    if a >= 0 and b > a:
        for k, v in altre.findall(t[a:b]): alt[k] = v
    for k, body in ent.findall(t[max(b, 0):]):
        m = re.search(r'color\s*=\s*"([^"]*)"', body); ab = re.search(r'abbrev\s*=\s*"([^"]*)"', body)
        full[k] = {'color': m.group(1) if m else '', 'abbrev': ab.group(1) if ab else ''}
nfull = {}
for k in full: nfull.setdefault(norm(re.sub(r'\s*\([^)]*\)\s*$', '', k)), []).append(k)
CSS = {'red': '#FF0000', 'blue': '#0000FF', 'green': '#008000', 'orange': '#FFA500', 'yellow': '#FFFF00', 'purple': '#800080', 'black': '#000000', 'white': '#FFFFFF', 'gray': '#808080', 'grey': '#808080', 'darkred': '#8B0000', 'darkblue': '#00008B', 'darkgreen': '#006400', 'navy': '#000080', 'crimson': '#DC143C', 'gold': '#FFD700', 'teal': '#008080', 'maroon': '#800000', 'pink': '#FFC0CB', 'brown': '#A52A2A', 'lightblue': '#ADD8E6', 'lightgreen': '#90EE90', 'royalblue': '#4169E1', 'firebrick': '#B22222', 'forestgreen': '#228B22', 'skyblue': '#87CEEB', 'darkorange': '#FF8C00', 'magenta': '#FF00FF', 'cyan': '#00FFFF'}
def hexof(c):
    c = (c or '').strip()
    if re.fullmatch(r'#[0-9a-fA-F]{6}', c): return c.upper()
    if re.fullmatch(r'#[0-9a-fA-F]{3}', c): return ('#' + ''.join(x * 2 for x in c[1:])).upper()
    return CSS.get(c.lower())
def wiki_color(country, name, short):
    for cand in (name, alt.get(name or ''), f'{name} ({country})'):
        if cand and cand in full and hexof(full[cand]['color']): return hexof(full[cand]['color'])
    ks = nfull.get(norm(name), [])
    if len(ks) == 1 and hexof(full[ks[0]]['color']): return hexof(full[ks[0]]['color'])
    ks = [k for k in ks if country.lower()[:5] in k.lower()]
    if len(ks) == 1 and hexof(full[ks[0]]['color']): return hexof(full[ks[0]]['color'])
    if short and len(short) >= 2:
        ab = [k for k, v in full.items() if v['abbrev'] == short and country.lower()[:5] in k.lower()]
        if len(ab) == 1 and hexof(full[ab[0]]['color']): return hexof(full[ab[0]]['color'])
    return None
def pol_color(country, name, short):
    for ch in (POL.get(country) or {}).get('chambers') or []:
        for p in ch['parties']:
            if (short and norm(p.get('short')) == norm(short)) or norm(p['name']) == norm(name) or (short and norm(p['name']) == norm(short)):
                if p.get('color'): return p['color'].upper()
                if p.get('position') in SPEC: return SPEC[p['position']]
    return None

index = json.load(open(OUT + 'index.json', encoding='utf-8')); report = []
for f in sorted(glob.glob(f'{WORK}/out/*.json')):
    a3 = os.path.basename(f)[:-5]
    if ONLY and a3 not in ONLY: continue
    v = subprocess.run([sys.executable, f'{WORK}/validate.py', f], capture_output=True, text=True, encoding='utf-8', env={**os.environ, 'PYTHONUTF8': '1'}).stdout
    if not v.startswith('OK'): report.append(f'{a3}: SKIPPED ' + ' | '.join(l.strip() for l in v.split('WARNINGS:')[0].split('\n')[1:] if l.strip())); continue
    d = json.load(open(f, encoding='utf-8')); country = IDX[a3]['country']; keep = {}; fb = 0
    for kind in ('legislative', 'presidential'):
        e = d.get(kind)
        if not e or not e.get('national'): continue
        for p in e['national']:
            s, n = p.get('short'), p.get('party') or p.get('short')
            if norm(s) in ('others', 'other') or norm(n).startswith('other'): p['color'] = '#5B636B'; continue
            if norm(s) in ('blank', 'blanco', 'voto en blanco') or norm(n).startswith('blank'): p['color'] = '#C9CED3'; continue
            if norm(n).startswith('independ') or norm(s) in ('ind', 'independent', 'independents'): p['color'] = '#9AA3AB'; continue
            p['color'] = hexof(p.get('color')) or pol_color(country, n, s) or wiki_color(country, n, s)
        for p in e['national']:
            if not p.get('color'):
                used = [hexof(q.get('color')) for q in e['national'] if q is not p and hexof(q.get('color'))]
                rgb = lambda h: [int(h[i:i + 2], 16) for i in (1, 3, 5)]
                dist = lambda c: min([sum((x - y) ** 2 for x, y in zip(rgb(c), rgb(u))) for u in used] or [1e9])
                p['color'] = max(FALLBACK, key=dist).upper(); fb += 1; p['colorGuess'] = True
        e['national'].sort(key=lambda p: -(p.get('pct') or 0))
        e.setdefault('regions', {})
        keep[kind] = e
    if not keep:
        report.append(f"{a3}: no elections ({d.get('legislative_reason') or ''} / {d.get('presidential_reason') or ''})")
        index.pop(country, None)
        if os.path.exists(OUT + a3 + '.json'): os.remove(OUT + a3 + '.json')
        continue
    json.dump({'iso3': a3, 'country': country, **keep}, open(OUT + a3 + '.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    index[country] = {'iso3': a3, **{k: {'name': e['name'], 'date': e.get('date')} for k, e in keep.items()}}
    nreg = {k: f"{len(e['regions'])}/{len(IDX[a3]['regions'])}" if e['regions'] else 'national only' for k, e in keep.items()}
    report.append(f"{a3}: {', '.join(k[:4] + ' ' + e['name'] + ' (' + nreg[k] + ')' for k, e in keep.items())}; guessed colours: {fb}")
json.dump(dict(sorted(index.items())), open(OUT + 'index.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('\n'.join(report)); print('countries in index:', len(index))
