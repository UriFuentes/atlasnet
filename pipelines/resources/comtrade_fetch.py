"""Imports by supplier from UN Comtrade (public preview API, no key) into raw/resources/ct/<reporter>-<year>.json (git-ignored).
One request per reporter and batch of HS codes; a reply is cut at 500 rows, so a full one is split into single codes.
   python3 pipelines/resources/comtrade_fetch.py [--years 2025,2024,2023] [--only JPN,CHN]
Resumable: finished reporters are skipped. A reporter takes the newest year Comtrade lists as available for it (getDA)."""
import argparse, json, subprocess, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RAW = ROOT / 'raw/resources/ct'
API = 'https://comtradeapi.un.org/public/v1/preview/C/A/HS'
AVAIL = 'https://comtradeapi.un.org/public/v1/getDA/C/A/HS?period='
REF = 'https://comtradeapi.un.org/files/v1/app/reference/'
CAP = 500


def curl(url, tries=8):
    for i in range(tries):
        r = subprocess.run(['curl', '-s', '--max-time', '60', url], capture_output=True, text=True)
        try:
            d = json.loads(r.stdout.lstrip('\ufeff'))
            if 'data' in d or 'results' in d:
                return d
        except ValueError:
            pass
        time.sleep(2 * (i + 1))  # rate limit or a dropped connection
    raise RuntimeError('no answer: ' + url)


def rows(rep, year, codes, get=curl):
    """[[hs, partner code, US$]]; splits a batch that hits the 500-row cap"""
    d = get(f"{API}?reporterCode={rep}&period={year}&cmdCode={','.join(codes)}&flowCode=M&partner2Code=0&customsCode=C00&motCode=0")
    data = d.get('data') or []
    if len(data) >= CAP and len(codes) > 1:
        m = len(codes) // 2
        return rows(rep, year, codes[:m], get) + rows(rep, year, codes[m:], get)
    if len(data) >= CAP:
        print(f'  {rep} {year} {codes[0]}: {CAP} rows, may be cut')
    return [[r['cmdCode'], r['partnerCode'], r['primaryValue']] for r in data if r.get('primaryValue')]


def reporter(rep, iso, year, codes, get=curl, batch=12):
    f = RAW / f'{iso}.json'
    if f.exists():
        return iso, 'kept'
    out = [x for i in range(0, len(codes), batch) for x in rows(rep, year, codes[i:i + batch], get)]
    f.write_text(json.dumps({'iso': iso, 'year': year if out else None, 'rows': out}))
    return iso, f'{year}, {len(out)} rows'


def newest(years, get=curl):
    """{reporter code: (iso3, newest year with annual data)}"""
    R = {}
    for y in sorted(years):
        for r in get(AVAIL + str(y))['data']:
            R[r['reporterCode']] = (r['reporterISO'], y)
    return R


if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('--years', default='2025,2024,2023')
    a.add_argument('--only', default='')
    a = a.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    codes = sorted({h for c in json.loads((HERE / 'commodities.json').read_text())['commodities'] for h in c['hs'] or []})
    # the replies carry partner codes only: trade_build.py turns them into ISO codes with this list
    (RAW / '_partners.json').write_text(json.dumps({p['PartnerCode']: p.get('PartnerCodeIsoAlpha3') for p in curl(REF + 'partnerAreas.json')['results']}))
    R = [(c, *v) for c, v in newest([int(y) for y in a.years.split(',')]).items() if not a.only or v[0] in a.only.split(',')]
    with ThreadPoolExecutor(3) as ex:
        for f in as_completed([ex.submit(reporter, *r, codes) for r in R]):
            print(*f.result(), flush=True)
