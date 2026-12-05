"""Adds SIPRI military spending to the published site/data/economy.json, touching nothing else.

  s.mil     military expenditure, current US$ billions
  s.milGdp  military expenditure, % of GDP
Both are SIPRI figures: first from the World Bank API (MS.MIL.XPND.CD / MS.MIL.XPND.GD.ZS,
which republishes SIPRI), gaps filled from SIPRI's own spreadsheet. Values align with the
file's actual years (years[0]..years[1]). Usage: python mil_merge.py [path/to/economy.json]
"""
import io, json, pathlib, sys, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]
WB = 'https://api.worldbank.org/v2/country/all/indicator/{}?format=json&per_page=20000&date={}:{}'
SIPRI = 'https://www.sipri.org/sites/default/files/SIPRI-Milex-data-1949-2025_v1.2.xlsx'
ALIAS = {'Cape Verde': 'Cabo Verde', 'Congo, DR': 'DR Congo', 'Congo, Republic': 'Congo', "Cote d'Ivoire": "Côte d'Ivoire",
         'Gambia, The': 'Gambia', 'United States of America': 'United States', 'Korea, North': 'North Korea',
         'Korea, South': 'South Korea', 'Timor Leste': 'Timor-Leste', 'Viet Nam': 'Vietnam', 'Kyrgyz Republic': 'Kyrgyzstan',
         'Türkiye': 'Turkey'}


def cell(v):
    """A SIPRI cell as a float, or None for '. .', '...', 'xxx', blanks."""
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def combine(wb, sipri, years):
    v, via = [], set()
    for y in years:
        if wb.get(y) is not None:
            v.append(round(wb[y], 3)); via.add('World Bank')
        elif sipri.get(y) is not None:
            v.append(round(sipri[y], 3)); via.add('SIPRI file')
        else:
            v.append(None)
    if not via:
        return None
    return {'v': v, 'src': 'SIPRI', 'via': 'both' if len(via) == 2 else via.pop()}


def merge(eco, wb_usd, wb_pct, sip_usd, sip_pct):
    years = list(range(eco['years'][0], eco['years'][1] + 1))
    for n, e in eco['countries'].items():
        for key, a, b in (('mil', wb_usd, sip_usd), ('milGdp', wb_pct, sip_pct)):
            s = combine(a.get(n, {}), b.get(n, {}), years)
            if s:
                e['s'][key] = s
            else:
                e['s'].pop(key, None)
    return eco


def wb_series(ind, iso_to_name, y0, y1, scale):
    rows = json.loads(urllib.request.urlopen(WB.format(ind, y0, y1), timeout=120).read())[1] or []
    out = {}
    for r in rows:
        n = iso_to_name.get(r.get('countryiso3code'))
        if n and r.get('value') is not None:
            out.setdefault(n, {})[int(r['date'])] = r['value'] * scale
    return out


def sipri_series(xlsx_bytes, names, y0, y1):
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes), read_only=True, data_only=True)
    res, unmatched = {}, set()
    for sheet, key, scale in (('Current US$', 'usd', 1 / 1000), ('Share of GDP', 'pct', 100)):
        hdr, d = None, {}
        for r in wb[sheet].iter_rows(values_only=True):
            if r and r[0] == 'Country':
                hdr = r; continue
            if not hdr or not r or not r[0]:
                continue
            n = ALIAS.get(r[0], r[0])
            if n not in names:
                unmatched.add(r[0]); continue
            for y, v in zip(hdr[2:], r[2:]):
                if isinstance(y, int) and y0 <= y <= y1 and cell(v) is not None:
                    d.setdefault(n, {})[y] = cell(v) * scale
        res[key] = d
    return res['usd'], res['pct'], unmatched


if __name__ == '__main__':
    path = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'site/data/economy.json'
    raw = path.read_text(encoding='utf-8')
    eco = json.loads(raw)
    y0, y1 = eco['years'][0], eco['years'][1]
    iso = {e['iso3']: n for n, e in eco['countries'].items() if e.get('iso3')}
    wb_usd = wb_series('MS.MIL.XPND.CD', iso, y0, y1, 1e-9)
    wb_pct = wb_series('MS.MIL.XPND.GD.ZS', iso, y0, y1, 1)
    sip_usd, sip_pct, unmatched = sipri_series(urllib.request.urlopen(SIPRI, timeout=120).read(), set(eco['countries']), y0, y1)
    merge(eco, wb_usd, wb_pct, sip_usd, sip_pct)
    ascii_ = '\\u' in raw[:200000] and not any(ord(c) > 127 for c in raw[:200000])
    sep = (',', ':') if '": ' not in raw[:2000] else (', ', ': ')
    path.write_text(json.dumps(eco, ensure_ascii=ascii_, separators=sep), encoding='utf-8')
    have = lambda k: sum(1 for e in eco['countries'].values() if k in e['s'])
    us = eco['countries'].get('United States', {}).get('s', {}).get('mil', {})
    print(f"mil: {have('mil')} countries, milGdp: {have('milGdp')} countries; United States {y1}: {us.get('v', [None])[-1]} bn")
    print('SIPRI rows not matched (regions/historic states expected):', ', '.join(sorted(unmatched)))
