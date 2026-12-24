"""raw/resources/ct/*.json (comtrade_fetch.py) -> trade.json: per commodity and importer the total import value and suppliers.
   python3 pipelines/resources/trade_build.py
{updated, c: {commodity: {importer iso3: {y, usd, s: [[supplier iso3, share %], ...]}}}}: suppliers with at least 1% of the value, at
most 12, largest first; goods whose origin the importer doesn't state count in the total only (u = their share, when 1% or more)."""
import json
from datetime import date
from pathlib import Path
HERE = Path(__file__).resolve().parent
RAW = HERE.parents[1] / 'raw/resources/ct'
FIX = {'S19': 'TWN', '_KS': 'XKX'}  # Comtrade's own codes: "Other Asia, nes" is Taiwan
MIN_USD = 100_000  # smaller import bills are samples and noise, not supply


def build(files, reg, known, partners):
    by = {h: c['id'] for c in reg['commodities'] for h in c['hs'] or []}
    out = {c['id']: {} for c in reg['commodities'] if c['hs']}
    for d in files:
        imp = FIX.get(d['iso'], d['iso'])
        if not d['year'] or imp not in known:
            continue
        S, T = {}, {}
        for hs, pc, usd in d['rows']:
            c = by.get(str(hs))
            if not c:
                continue
            if pc == 0:
                T[c] = T.get(c, 0) + usd
            else:
                iso = partners.get(str(pc))
                iso = FIX.get(iso, iso)
                S.setdefault(c, {})[iso] = S.setdefault(c, {}).get(iso, 0) + usd
        for c, s in S.items():
            tot = max(T.get(c, 0), sum(s.values()))
            if tot < MIN_USD:
                continue
            s.pop(imp, None)  # returned goods
            named = {i: v for i, v in s.items() if i in known}
            row = {'y': d['year'], 'usd': round(tot), 's': [[i, round(100 * v / tot, 1)] for i, v in sorted(named.items(), key=lambda t: -t[1])[:12] if v / tot >= .01]}
            u = round(100 * (1 - sum(named.values()) / tot), 1)
            if u >= 1:
                row['u'] = u
            out[c][imp] = row
    return out


if __name__ == '__main__':
    known = {x['iso3'] for x in json.loads((HERE.parent / 'economy/countries_iso.json').read_text())}
    files = [json.loads(p.read_text()) for p in sorted(RAW.glob('[A-Z]*.json'))]
    c = build(files, json.loads((HERE / 'commodities.json').read_text()), known, json.loads((RAW / '_partners.json').read_text()))
    (HERE / 'trade.json').write_text(json.dumps({'updated': date.today().isoformat(), 'src': 'UN Comtrade, reported imports', 'c': c}, separators=(',', ':')))
    print(len(files), 'reporters;', {k: len(v) for k, v in c.items()})
