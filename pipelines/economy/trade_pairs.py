"""Goods trade between every pair of countries, for Relations mode (site/data/trade.json).
  trade_pairs.py fetch <raw dir>   UN Comtrade public preview API: each reporter's newest annual totals by partner (resumable)
  trade_pairs.py build <raw dir>   -> site/data/trade.json
trade.json: {updated, src, names: [...], r: {reporter: {y: year, t: [exports, imports], p: [[name index, exports, imports], ...]}}},
US$ millions as the reporter counts them, partners biggest first. A partner that is absent was not in the reporter's own return."""
import concurrent.futures as cf
import datetime
import json
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
API = 'https://comtradeapi.un.org/'
YEARS = (2025, 2024, 2023, 2022)
CAP = 500  # rows the preview API returns at most: a full page may be cut short, so it is refused
NOT_A_PLACE = {0, 899, 838, 839, 837, 568, 577, 636, 637, 879, 896, 897, 898}  # world, areas not elsewhere specified, bunkers ... (as econ_build.py)


def get(url):
    for wait in (3, 8, 20, 40):
        out = subprocess.run(['curl', '-sS', '--max-time', '90', url], capture_output=True, text=True).stdout
        try:
            d = json.loads(out)
            if 'data' in d or 'results' in d:
                return d
        except ValueError:
            pass
        time.sleep(wait)
    return None


def one(raw, code):
    f = raw / f'{code}.json'
    if f.exists():
        return
    for y in YEARS:
        d = get(f'{API}public/v1/preview/C/A/HS?reporterCode={code}&period={y}&cmdCode=TOTAL&flowCode=X,M&partner2Code=0&customsCode=C00&motCode=0')
        time.sleep(1)
        if d is None:
            print('failed', code, y, flush=True)
            return  # not "no data": left out so the next run asks again
        if d['data']:
            assert len(d['data']) < CAP, (code, y)
            f.write_text(json.dumps({'year': y, 'data': [[r['flowCode'], r['partnerCode'], r['primaryValue']] for r in d['data']]}))
            return
    f.write_text(json.dumps({'year': None, 'data': []}))


def fetch(raw):
    raw.mkdir(parents=True, exist_ok=True)
    for n, u in (('reporters', 'Reporters'), ('partners', 'partnerAreas')):
        if not (raw / f'_{n}.json').exists():
            (raw / f'_{n}.json').write_text(json.dumps(get(f'{API}files/v1/app/reference/{u}.json')))
    R = [r['reporterCode'] for r in json.loads((raw / '_reporters.json').read_text())['results'] if not r.get('isGroup') and not r.get('entryExpiredDate')]
    with cf.ThreadPoolExecutor(3) as ex:
        list(ex.map(lambda c: one(raw, c), R))
    print('have', sum((raw / f'{c}.json').exists() for c in R), 'of', len(R))


def sig(v):
    """US$ -> millions, three significant digits (at least $0.01M)"""
    v /= 1e6
    return 0 if v < .005 else round(v, 2) if v < 10 else round(v, 1) if v < 100 else int(float(f'{v:.3g}')) if v < 1e4 else int(float(f'{v:.4g}'))


def build(raw):
    iso = {e['iso3']: n for n, e in json.loads((ROOT / 'site/data/economy.json').read_text(encoding='utf-8'))['countries'].items()}
    P = {p['PartnerCode']: p for p in json.loads((raw / '_partners.json').read_text())['results']}
    R = {r['reporterCode']: r for r in json.loads((raw / '_reporters.json').read_text())['results']}
    pname = lambda c: 'Taiwan' if c == 490 else None if c in NOT_A_PLACE or P.get(c, {}).get('isGroup') else iso.get(P.get(c, {}).get('PartnerCodeIsoAlpha3'))
    out, unknown = {}, {}
    for f in raw.glob('[0-9]*.json'):
        c, d = int(f.stem), json.loads(f.read_text())
        me = 'Taiwan' if c == 490 else iso.get(R[c].get('reporterCodeIsoAlpha3'))
        if not me or not d['data']:
            continue
        t, by = [0, 0], {}
        for fl, pc, v in d['data']:
            if fl not in ('X', 'M') or not v:
                continue
            i = 'XM'.index(fl)
            if pc == 0:
                t[i] += v
                continue
            n = pname(pc)
            if not n:
                unknown[P.get(pc, {}).get('PartnerDesc', pc)] = unknown.get(P.get(pc, {}).get('PartnerDesc', pc), 0) + v
            elif n != me:  # re-imports of a country's own goods are not trade between two countries
                by.setdefault(n, [0, 0])[i] += v
        if by and any(t):
            assert me not in out, me
            out[me] = {'y': d['year'], 't': t, 'p': sorted(by.items(), key=lambda q: -sum(q[1]))}
    names = sorted({n for r in out.values() for n, _ in r['p']})
    ix = {n: i for i, n in enumerate(names)}
    for r in out.values():
        r['t'] = [sig(v) for v in r['t']]
        r['p'] = [q for q in ([ix[n], sig(x), sig(m)] for n, (x, m) in r['p']) if q[1] or q[2]]
    dst = ROOT / 'site/data/trade.json'
    dst.write_text(json.dumps({'updated': datetime.date.today().isoformat(), 'src': 'UN Comtrade', 'names': names, 'r': dict(sorted(out.items()))}, separators=(',', ':'), ensure_ascii=False), encoding='utf-8')
    print(len(out), 'reporters,', sum(len(r['p']) for r in out.values()), 'rows,', dst.stat().st_size // 1024, 'KB; not matched to a country (US$ bn):', {k: round(v / 1e9, 1) for k, v in sorted(unknown.items(), key=lambda q: -q[1])[:12]})


if __name__ == '__main__':
    {'fetch': fetch, 'build': build}[sys.argv[1]](pathlib.Path(sys.argv[2]))
