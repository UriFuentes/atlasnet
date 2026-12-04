"""Build /home/claude/atlas/data/economy.json from raw downloads in /home/claude/econ/raw."""
import json, csv, re, glob, os, math, collections
R = '/home/claude/econ/raw/'
OUT = os.environ.get('ECON_OUT', '/home/claude/econ/economy.json')
PREV = '/home/claude/econ/prev_economy.json'  # last published file; partners/policy carried over when not refreshed
import datetime as _dt
_t = _dt.date.today()
YA = _t.year - 1 if _t.month >= 4 else _t.year - 2   # last full actual year
Y0, YF = YA - 9, YA + 3
YEARS = list(range(Y0, YF + 1))

rows = json.load(open('/home/claude/econ/countries_iso.json'))
by3 = {r['iso3']: r for r in rows if r['iso3']}
IMF_ALIAS = {'XKX': 'UVK', 'PSE': 'WBG'}  # ATLAS iso3 -> IMF code

# ---------- IMF ----------
IMF = {}
for f in glob.glob(R + 'imf_*.json'):
    k = os.path.basename(f)[4:-5]
    try: IMF[k] = json.load(open(f))['values'][k]
    except Exception as e: print('imf parse', k, e)

def imf(ind, iso3):
    v = IMF.get(ind, {}).get(IMF_ALIAS.get(iso3, iso3)) or {}
    return {int(y): x for y, x in v.items() if x is not None}

# ---------- World Bank ----------
WB = {}
for f in glob.glob(R + 'wb_*.json'):
    k = os.path.basename(f)[3:-5]
    if k == 'countries': continue
    try: data = json.load(open(f))[1] or []
    except Exception: continue
    d = collections.defaultdict(dict)
    for x in data:
        if x['value'] is not None: d[x['countryiso3code']][int(x['date'])] = x['value']
    WB[k] = d
WBMETA = {c['id']: c for c in json.load(open(R + 'wb_countries.json'))[1]}

def wb(ind, iso3, scale=1):
    return {y: v * scale for y, v in WB.get(ind, {}).get(iso3, {}).items()}

# ---------- regions ----------
CENTRAL_ASIA = {'KAZ', 'KGZ', 'TJK', 'TKM', 'UZB', 'ARM', 'AZE', 'GEO', 'AFG'}
REGION_FIX = {'TWN': 'East Asia & Pacific', 'ESH': 'Middle East & North Africa', 'FLK': 'Latin America & Caribbean',
              'SHN': 'Sub-Saharan Africa', 'PCN': 'East Asia & Pacific', 'WLF': 'East Asia & Pacific', 'COK': 'East Asia & Pacific',
              'NIU': 'East Asia & Pacific', 'TKL': 'East Asia & Pacific', 'NFK': 'East Asia & Pacific', 'VAT': 'Europe',
              'GGY': 'Europe', 'JEY': 'Europe', 'ALA': 'Europe', 'SPM': 'North America', 'BLM': 'Latin America & Caribbean',
              'MSR': 'Latin America & Caribbean', 'AIA': 'Latin America & Caribbean', 'BES': 'Latin America & Caribbean',
              'GLP': 'Latin America & Caribbean', 'MTQ': 'Latin America & Caribbean', 'GUF': 'Latin America & Caribbean',
              'REU': 'Sub-Saharan Africa', 'MYT': 'Sub-Saharan Africa', 'ATA': None, 'SGS': None, 'ATF': None, 'HMD': None,
              'IOT': None}
def region(iso3):
    if iso3 in REGION_FIX: return REGION_FIX[iso3]
    m = WBMETA.get(iso3)
    if not m or m['region']['value'].strip() == 'Aggregates': return None
    r = m['region']['value'].strip()
    if r == 'Europe & Central Asia': return 'Central Asia & Caucasus' if iso3 in CENTRAL_ASIA else 'Europe'
    return r
def income(iso3):
    if iso3 == 'TWN': return 'High income'
    m = WBMETA.get(iso3); v = m and m['incomeLevel']['value']
    return v if v and v != 'Not classified' and v != 'Aggregates' else None

# ---------- series assembly ----------
SPEC = [  # key, imf code, wb code, wb scale, label
    ('gdp', 'NGDPD', 'NY.GDP.MKTP.CD', 1e-9),
    ('gdpPPP', 'PPPGDP', 'NY.GDP.MKTP.PP.CD', 1e-9),
    ('gdppc', 'NGDPDPC', 'NY.GDP.PCAP.CD', 1),
    ('gdppcPPP', 'PPPPC', 'NY.GDP.PCAP.PP.CD', 1),
    ('growth', 'NGDP_RPCH', 'NY.GDP.MKTP.KD.ZG', 1),
    ('infl', 'PCPIPCH', 'FP.CPI.TOTL.ZG', 1),
    ('unemp', 'LUR', 'SL.UEM.TOTL.ZS', 1),
    ('debt', 'GGXWDG_NGDP', 'GC.DOD.TOTL.GD.ZS', 1),
    ('balance', 'GGXCNL_NGDP', None, 1),
    ('ca', 'BCA_NGDPD', 'BN.CAB.XOKA.GD.ZS', 1),
    ('pop', 'LP', 'SP.POP.TOTL', 1e-6),
    ('exports', None, 'NE.EXP.GNFS.CD', 1e-9),
    ('imports', None, 'NE.IMP.GNFS.CD', 1e-9),
    ('fx', None, 'PA.NUS.FCRF', 1),
]

def rnd(x):
    if x is None: return None
    a = abs(x)
    return round(x, 2 if a < 100 else 1 if a < 10000 else 0)

def series(iso3, key, ic, wc, sc):
    src = None; v = {}
    if ic:
        v = imf(ic, iso3)
        if any(Y0 <= y <= YA for y in v): src = 'IMF'
        else: v = {}
    if not v and wc:
        v = wb(wc, iso3, sc)
        if v: src = 'WB'
    if not v: return None
    vals = [rnd(v.get(y)) for y in YEARS] if src == 'IMF' else [rnd(v.get(y)) for y in YEARS if y <= YA]
    while vals and vals[-1] is None: vals.pop()
    if not any(x is not None for x in vals): return None
    return {'v': vals, 'src': src}

C = {}
for r in rows:
    i3 = r['iso3']
    if not i3: continue
    e = {'iso3': i3, 'region': region(i3), 'income': income(i3), 'currency': r['currency'], 's': {}}
    for key, ic, wc, sc in SPEC:
        s = series(i3, key, ic, wc, sc)
        if s: e['s'][key] = s
    # price level vs US (US = 100): nominal per-capita GDP / PPP per-capita GDP
    pc, pp = imf('NGDPDPC', i3), imf('PPPPC', i3)
    for y in (YA, YA - 1, YA - 2):
        if pc.get(y) and pp.get(y): e['priceLevel'] = {'v': round(100 * pc[y] / pp[y]), 'year': y, 'src': 'IMF'}; break
    C[r['name']] = e

# ---------- ILO wages ----------
wag = collections.defaultdict(dict)
for x in csv.DictReader(open(R + 'ilo_wage.csv', encoding='utf-8-sig')):
    if x['sex'] != 'SEX_T' or not x['obs_value']: continue
    t = {'CUR_TYPE_USD': 'usd', 'CUR_TYPE_PPP': 'ppp', 'CUR_TYPE_LCU': 'lcu'}.get(x['classif1'])
    if not t: continue
    y = int(x['time']); cur = wag[x['ref_area']].get(y, {}); cur[t] = float(x['obs_value']); wag[x['ref_area']][y] = cur
us_ppp = None
for i3, ys in wag.items():
    y = max(k for k, v in ys.items() if 'ppp' in v) if any('ppp' in v for v in ys.values()) else None
    if y is None: continue
    if i3 == 'USA': us_ppp = ys[y]['ppp']
for name, e in C.items():
    ys = wag.get(e['iso3'])
    if not ys: continue
    good = [y for y, v in ys.items() if 'ppp' in v or 'usd' in v]
    if not good: continue
    y = max(good); v = ys[y]
    e['wage'] = {'year': y, 'usd': rnd(v.get('usd')), 'ppp': rnd(v.get('ppp')), 'lcu': rnd(v.get('lcu')), 'src': 'ILO'}
    usy = wag.get('USA', {}); uy = min((k for k in usy if 'ppp' in usy[k]), key=lambda k: abs(k - y), default=None)
    if uy is not None and v.get('ppp'): e['wage']['vsUS'] = round(100 * v['ppp'] / usy[uy]['ppp']); e['wage']['usYear'] = uy

# ---------- FX latest ----------
fx = json.load(open(R + 'fx_latest.json'))
FXDATE = fx['time_last_update_utc']
for e in C.values():
    c = e['currency']
    if c and c != 'USD' and c in fx['rates']: e['fxNow'] = {'rate': fx['rates'][c], 'code': c}
    elif c == 'USD': e['fxNow'] = {'rate': 1, 'code': 'USD'}

# ---------- Policy rates ----------
bis = collections.defaultdict(dict)
for x in csv.DictReader(open(R + 'bis_cbpol.csv', encoding='utf-8-sig')):
    try: v = float(x['OBS_VALUE'])
    except Exception: continue
    if math.isnan(v): continue
    bis[x['REF_AREA']][x['TIME_PERIOD']] = v
def bis_entry(a2):
    d = bis.get(a2)
    if not d: return None
    last = max(d)
    yearly = [d.get(f'{y}-12', d.get(max([k for k in d if k.startswith(str(y))], default=''), None)) for y in range(Y0, YA + 1)]
    return {'rate': d[last], 'asOf': last, 'src': 'BIS', 'hist': yearly}
EURO = {'AUT','BEL','HRV','CYP','EST','FIN','FRA','DEU','GRC','IRL','ITA','LVA','LTU','LUX','MLT','NLD','PRT','SVK','SVN','ESP','BGR'}
ANCHOR = {'USD': 'US', 'AUD': 'AU', 'NZD': 'NZ', 'GBP': 'GB', 'DKK': 'DK', 'CHF': 'CH', 'INR': 'IN', 'ZAR': 'ZA'}
helpers = {}
for f in glob.glob('/home/claude/econ/rate_out/*.json'):
    try: helpers.update(json.load(open(f)))
    except Exception as ex: print('bad rate file', f, ex)
extra = json.load(open('/home/claude/econ/rates_extra.json')) if os.path.exists('/home/claude/econ/rates_extra.json') else {}
for name, e in C.items():
    a2 = next((r['iso2'] for r in rows if r['name'] == name), None)
    i3 = e['iso3']; cur = e['currency']
    p = None
    if a2 in bis: p = bis_entry(a2); p['bank'] = None
    elif i3 in EURO: p = bis_entry('XM'); p['bank'] = 'European Central Bank'
    elif name in helpers and helpers[name].get('rate') is not None:
        h = helpers[name]; p = {'rate': h['rate'], 'asOf': h.get('since'), 'bank': h.get('bank'), 'src': h.get('source')}
    elif cur in extra: p = dict(extra[cur])
    elif cur in ANCHOR and ANCHOR[cur] != a2 and ANCHOR[cur] in bis:
        p = bis_entry(ANCHOR[cur]); p['note'] = f'Uses the {cur}; rate shown is the issuing central bank\'s'
    elif name in helpers: p = {'rate': None, 'note': helpers[name].get('note')}
    if p: e['policy'] = p

# ---------- Credit ratings (Wikipedia list) ----------
txt = open(R + 'ratings.wiki', encoding='utf-8').read()
def section(title):
    a = txt.find('==' + title); b = txt.find('\n==', a + 5)
    while b != -1 and txt[b:b + 4] == '\n===': b = txt.find('\n==', b + 4)
    return txt[a:b if b != -1 else None]
NAMEFIX = {"People's Republic of China": 'China', 'Republic of the Congo': 'Congo', 'Democratic Republic of the Congo': 'DR Congo',
           'Czech Republic': 'Czechia', 'Ivory Coast': "Côte d'Ivoire", 'Republic of Ireland': 'Ireland',
           'East Timor': 'Timor-Leste', 'Swaziland': 'Eswatini', 'The Bahamas': 'Bahamas', 'The Gambia': 'Gambia',
           'Federated States of Micronesia': 'Micronesia', 'Cape Verde': 'Cabo Verde', 'State of Palestine': 'Palestine',
           'Republic of China': 'Taiwan', "Cote d'Ivoire": "Côte d'Ivoire", 'Curacao': 'Curaçao', 'Saint Vincent and the Grenadines': 'St. Vincent and the Grenadines'}
names = set(C)
def atlas_name(n):
    n = NAMEFIX.get(n, n)
    if n in names: return n
    for k in names:
        if k.lower() == n.lower(): return k
    return None
unmatched = set()
for agency, title in (('sp', "Standard & Poor's"), ('fitch', 'Fitch'), ('moodys', "Moody's")):
    for row in section(title).split('\n|-')[1:]:
        m = re.search(r'\{\{flag(?:country)?\|([^}|]+)', row)
        g = re.search(r'Percentage bar\|[^|]*\|[^|]*\|([^|}]+)', row)
        if not (m and g): continue
        parts = [p.strip() for p in row.split('||')]
        outlook = re.sub(r'&nbsp;.*|\{\{.*', '', re.sub(r'^.*?\|\s*', '', parts[2]) if len(parts) > 2 else '').strip()
        date = re.sub(r'<ref.*', '', parts[3]).strip() if len(parts) > 3 else ''
        n = atlas_name(m.group(1).strip())
        if not n: unmatched.add(m.group(1).strip()); continue
        C[n].setdefault('rating', {})[agency] = {'r': g.group(1).strip().replace('-', '−'), 'outlook': outlook, 'date': date}
if unmatched: print('ratings unmatched:', sorted(unmatched))

# ---------- Trade partners (UN Comtrade) ----------
pref = {p['PartnerCode']: p for p in json.load(open(R + 'ct_partners.json'))['results']}
rep = {r['reporterCode']: r for r in json.load(open(R + 'ct_reporters.json'))['results']}
for f in glob.glob(R + 'ct/*.json'):
    d = json.load(open(f)); code = int(os.path.basename(f)[:-5])
    i3 = (rep.get(code) or {}).get('reporterCodeIsoAlpha3')
    tgt = next((n for n, e in C.items() if e['iso3'] == i3), None)
    if code == 490: tgt = 'Taiwan'
    if not tgt: continue
    agg = collections.defaultdict(lambda: {'x': 0, 'm': 0}); tot = {'x': 0, 'm': 0}
    for x in d['data']:
        fl = 'x' if x['flowCode'] == 'X' else 'm' if x['flowCode'] == 'M' else None
        if not fl: continue
        val = x.get('primaryValue') or 0
        if x['partnerCode'] == 0: tot[fl] += val; continue
        p = pref.get(x['partnerCode'], {})
        if p.get('isGroup') or str(p.get('PartnerCodeIsoAlpha3', '')).startswith('_') or x['partnerCode'] in (0, 899, 838, 839, 837, 568, 577, 636, 637, 879, 896, 897, 898): continue
        pi3 = p.get('PartnerCodeIsoAlpha3'); pn = next((n for n, e in C.items() if e['iso3'] == pi3), None)
        if x['partnerCode'] == 490: pn = 'Taiwan'
        agg[pn or p.get('PartnerDesc') or str(x['partnerCode'])][fl] += val
    top = sorted(agg.items(), key=lambda kv: -(kv[1]['x'] + kv[1]['m']))[:5]
    if top and (tot['x'] or tot['m']):
        C[tgt]['partners'] = {'year': d['year'], 'totX': rnd(tot['x'] / 1e9), 'totM': rnd(tot['m'] / 1e9),
                              'top': [{'n': n, 'x': rnd(v['x'] / 1e9), 'm': rnd(v['m'] / 1e9)} for n, v in top], 'src': 'UN Comtrade'}


# ---------- carry over from the previous published file ----------
if os.path.exists(PREV):
    old = json.load(open(PREV)).get('countries', {})
    for n, e in C.items():
        o = old.get(n) or {}
        if 'partners' not in e and o.get('partners'): e['partners'] = o['partners']
        if (not e.get('policy') or e['policy'].get('rate') is None) and (o.get('policy') or {}).get('rate') is not None:
            e['policy'] = dict(o['policy']); e['policy']['stale'] = True

# ---------- Ranks (latest actual year with broad coverage) ----------
RANK = ['gdp', 'gdpPPP', 'gdppc', 'gdppcPPP', 'growth', 'infl', 'unemp', 'debt', 'balance', 'ca', 'exports', 'imports', 'pop']
def val_at(e, k, y):
    s = e['s'].get(k)
    if not s: return None
    i = y - Y0
    return s['v'][i] if 0 <= i < len(s['v']) else None
RY = {}
for k in RANK:
    for y in (YA, YA - 1, YA - 2):
        vals = [(n, val_at(e, k, y)) for n, e in C.items()]
        vals = [(n, v) for n, v in vals if v is not None]
        if len(vals) >= 100 or y == YA - 2: break
    RY[k] = y
    vals.sort(key=lambda t: -t[1])
    for i, (n, v) in enumerate(vals): C[n].setdefault('rank', {})[k] = [i + 1, len(vals), y]
RSC=['AAA','AA+','AA','AA−','A+','A','A−','BBB+','BBB','BBB−','BB+','BB','BB−','B+','B','B−','CCC+','CCC','CCC−','CC','C','SD','D']
rsc=lambda e: (len(RSC)-RSC.index(e['rating']['sp']['r'])) if e.get('rating',{}).get('sp',{}).get('r') in RSC else None
for k, f in (('wage', lambda e: (e.get('wage') or {}).get('ppp')), ('priceLevel', lambda e: (e.get('priceLevel') or {}).get('v')), ('policy', lambda e: (e.get('policy') or {}).get('rate')), ('rating', rsc)):
    vals = sorted([(n, f(e)) for n, e in C.items() if f(e) is not None], key=lambda t: -t[1])
    for i, (n, v) in enumerate(vals): C[n].setdefault('rank', {})[k] = [i + 1, len(vals), None]

# ---------- Region + world aggregates ----------
def agg(members):
    out = {}
    for y in YEARS:
        i = y - Y0; row = {}
        W = [(e, val_at(e, 'gdp', y)) for e in members]; W = [(e, w) for e, w in W if w]
        P = [(e, val_at(e, 'pop', y)) for e in members]; P = [(e, p) for e, p in P if p]
        for k in ('growth', 'infl', 'debt', 'balance', 'ca'):
            xs = [(val_at(e, k, y), w) for e, w in W if val_at(e, k, y) is not None]
            if k == 'infl': xs = [(min(v, 100), w) for v, w in xs]  # cap hyperinflation outliers
            sw = sum(w for _, w in xs)
            row[k] = rnd(sum(v * w for v, w in xs) / sw) if xs and sw else None
        xs = [(val_at(e, 'unemp', y), p) for e, p in P if val_at(e, 'unemp', y) is not None]
        sp = sum(p for _, p in xs); row['unemp'] = rnd(sum(v * p for v, p in xs) / sp) if xs and sp else None
        for k, num in (('gdppc', 'gdp'), ('gdppcPPP', 'gdpPPP')):
            pairs = [(val_at(e, num, y), val_at(e, 'pop', y)) for e in members]
            pairs = [(a, b) for a, b in pairs if a and b]
            row[k] = rnd(1000 * sum(a for a, _ in pairs) / sum(b for _, b in pairs)) if pairs else None
        out[y] = row
    keys = ['growth', 'infl', 'unemp', 'debt', 'balance', 'ca', 'gdppc', 'gdppcPPP']
    return {k: [out[y][k] for y in YEARS] for k in keys}
REG = collections.defaultdict(list)
for e in C.values():
    if e['region']: REG[e['region']].append(e)
AGG = {'World': agg(list(C.values()))}
for rg, mem in REG.items(): AGG[rg] = agg(mem)

import datetime
json.dump({'updated': datetime.date.today().isoformat(), 'years': [Y0, YA, YF], 'fxDate': FXDATE, 'rankYear': RY, 'agg': AGG, 'countries': C},
          open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))
cov = lambda k: sum(1 for e in C.values() if k in e['s'])
print('countries', len(C), 'size', os.path.getsize(OUT))
print({k: cov(k) for k, *_ in SPEC})
print('wage', sum('wage' in e for e in C.values()), 'policy', sum(bool((e.get('policy') or {}).get('rate') is not None) for e in C.values()),
      'rating', sum('rating' in e for e in C.values()), 'partners', sum('partners' in e for e in C.values()),
      'priceLevel', sum('priceLevel' in e for e in C.values()))
