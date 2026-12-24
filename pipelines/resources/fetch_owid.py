"""Downloads the production / consumption / reserves CSVs from Our World in Data into raw/resources/owid (git-ignored).
   python3 pipelines/resources/fetch_owid.py [raw dir]"""
import json, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
G = 'https://ourworldindata.org/grapher/'


def jobs(reg):
    """name -> URL of every file build.py reads"""
    out = {}
    for c in reg['commodities']:
        if 'prod' in c:
            out[c['id'] + '-prod'] = f"{G}{c['prod']}.csv"
            out[c['id'] + '-use'] = f"{G}{c['use']}.csv"
            continue
        u = f"{G}minerals.csv?mineral={c['mineral']}&measure=absolute"
        out[c['id'] + '-prod'] = f"{u}&metric=production&type={c['type']}"
        out[c['id'] + '-res'] = f"{u}&metric=reserves&type={c.get('reserves_type', c['type'])}"
        if c.get('refined'):
            out[c['id'] + '-refined'] = f"{u}&metric=production&type={c['refined']}"
    out['oil-res'] = G + 'oil-proved-reserves.csv'
    out['gas-res'] = G + 'natural-gas-proved-reserves.csv'
    return out


def get(job):
    p, u = job
    r = subprocess.run(['curl', '-sL', '--max-time', '60', '--retry', '3', '-w', '%{http_code}', '-o', str(p), u], capture_output=True, text=True)
    ok = r.stdout.strip() == '200' and p.read_bytes()[:12] == b'Entity,Code,'
    if not ok:
        p.unlink(missing_ok=True)
    return p.name, ok


if __name__ == '__main__':
    raw = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'raw/resources/owid'
    raw.mkdir(parents=True, exist_ok=True)
    J = jobs(json.loads((Path(__file__).parent / 'commodities.json').read_text()))
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(get, [(raw / f'{n}.csv', u) for n, u in J.items()]))
    miss = [n for n, ok in res if not ok]
    print(f'{len(res) - len(miss)} files;', 'missing (no such series):' if miss else 'none missing', *miss)
    sys.exit(1 if any('-prod' in m or '-use' in m for m in miss) else 0)
