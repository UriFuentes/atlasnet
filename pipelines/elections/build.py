"""Merge Haiku helper outputs (out/*.json) into site data: data/elections/<ISO3>.json + index.json, with party colours."""
import json, glob, re, os, unicodedata, subprocess
OUT = '/home/claude/atlas/data/elections/'; os.makedirs(OUT, exist_ok=True)
IDX = json.load(open('/home/claude/elec/regions_index.json'))
POL = json.load(open('/home/claude/atlas/data/politics.json'))['countries']
SPEC = {'far-left': '#8b1a2b', 'left': '#d7263d', 'centre-left': '#f08a6c', 'centre': '#e6d27c', 'centre-right': '#86b6e8', 'right': '#3f7fd0', 'far-right': '#20407e', 'big-tent': '#a194cc'}
FALLBACK = ['#e07a5f', '#3d9970', '#f2cc8f', '#81b29a', '#b388eb', '#ff9f1c', '#2ec4b6', '#e71d36', '#7bdff2', '#c9ada7']
norm = lambda s: re.sub(r'[^a-z0-9]+', ' ', unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()).strip()

# Wikipedia Module:Political_party colour tables (downloaded earlier to /home/claude/dl/pp)
full, alt = {}, {}
ent = re.compile(r'\[\s*"((?:[^"\\]|\\.)*)"\s*\]\s*=\s*\{([^}]*)\}'); altre = re.compile(r'\[\s*"((?:[^"\\]|\\.)*)"\s*\]\s*=\s*"((?:[^"\\]|\\.)*)"')
for f in glob.glob('/home/claude/dl/pp/*.lua'):
    t = open(f, encoding='utf-8').read(); a = t.find('local alternate'); b = t.find('local full')
    if a >= 0 and b > a:
        for k, v in altre.findall(t[a:b]): alt[k] = v
    for k, body in ent.findall(t[b:]):
        m = re.search(r'color\s*=\s*"([^"]*)"', body); ab = re.search(r'abbrev\s*=\s*"([^"]*)"', body)
        full[k] = {'color': m.group(1) if m else '', 'abbrev': ab.group(1) if ab else ''}
nfull = {}
for k in full: nfull.setdefault(norm(re.sub(r'\s*\([^)]*\)\s*$', '', k)), []).append(k)
try:
    from matplotlib.colors import CSS4_COLORS as CSS
except Exception: CSS = {}
def hexof(c):
    c = (c or '').strip()
    if re.fullmatch(r'#[0-9a-fA-F]{6}', c): return c.upper()
    if re.fullmatch(r'#[0-9a-fA-F]{3}', c): return ('#' + ''.join(x * 2 for x in c[1:])).upper()
    return CSS.get(c.lower(), '').upper() or None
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

index, report = {}, []
for f in sorted(glob.glob('/home/claude/elec/out/*.json')):
    a3 = os.path.basename(f)[:-5]
    d = json.load(open(f)); dropped = []
    for kind in ('legislative', 'presidential'):
        if d.get(kind) and not d[kind].get('regions'): d[kind] = None; dropped.append(kind)
    if not d.get('legislative') and not d.get('presidential'): report.append(f'{a3}: SKIPPED (no regional data: {dropped})'); continue
    if d.get('legislative') is None: d['legislative'] = {'name': 'x', 'date': 'x', 'national': [{'short': 'x', 'pct': 100}], 'regions': {}, 'sources': ['x'], '_drop': 1}
    tmp = f'/tmp/elv_{a3}.json'; json.dump(d, open(tmp, 'w'))
    v = subprocess.run(['python3', '/home/claude/elec/validate.py', tmp], capture_output=True, text=True).stdout
    errs = [] if v.startswith('OK') else [l.strip() for l in v.split('WARNINGS:')[0].split('\n')[1:] if l.strip()]
    if (d['legislative'] or {}).get('_drop'): d['legislative'] = None; errs = [e for e in errs if not e.startswith('legislative')]
    if errs: report.append(f'{a3}: SKIPPED ' + '; '.join(errs)); continue
    country = IDX[a3]['country']; keep = {}; fb = 0
    if dropped: report.append(f'{a3}: dropped {dropped} (no regional data)')
    for kind in ('legislative', 'presidential'):
        e = d.get(kind)
        if not e: continue
        for p in e['national']:
            s, n = p.get('short'), p.get('party') or p.get('short')
            if norm(s) in ('others', 'other') or norm(n).startswith('other'): p['color'] = '#5B636B'; continue
            if norm(s) in ('blank', 'blanco', 'voto en blanco') or norm(n).startswith('blank'): p['color'] = '#C9CED3'; continue
            if norm(n).startswith('independ') or norm(s) in ('ind', 'independent', 'independents'): p['color'] = '#9AA3AB'; continue
            p['color'] = p.get('color') if hexof(p.get('color')) else (pol_color(country, n, s) or wiki_color(country, n, s))
        for p in e['national']:
            if not p.get('color'):
                used = [hexof(q.get('color')) for q in e['national'] if q is not p and hexof(q.get('color'))]
                rgb = lambda h: [int(h[i:i + 2], 16) for i in (1, 3, 5)]
                dist = lambda c: min([sum((a - b) ** 2 for a, b in zip(rgb(c), rgb(u))) for u in used] or [1e9])
                p['color'] = max(FALLBACK, key=dist).upper(); fb += 1; p['colorGuess'] = True
        for a, base in {'AU-NSW-2': 'AU-NSW', 'PE-LMA': 'PE-LIM'}.items():
            if base in e['regions'] and a not in e['regions']: e['regions'][a] = e['regions'][base]
        e['national'].sort(key=lambda p: -(p.get('pct') or 0))
        keep[kind] = e
    json.dump({'iso3': a3, 'country': country, **keep}, open(OUT + a3 + '.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    index[country] = {'iso3': a3, **{k: {'name': e['name'], 'date': e.get('date')} for k, e in keep.items()}}
    nreg = {k: f"{len(e['regions'])}/{len(IDX[a3]['regions'])}" for k, e in keep.items()}
    report.append(f"{a3}: {', '.join(k + ' ' + e['name'] + ' (' + nreg[k] + ' regions)' for k, e in keep.items())}; guessed colours: {fb}")
json.dump(index, open(OUT + 'index.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print('\n'.join(report)); print('countries:', len(index))
