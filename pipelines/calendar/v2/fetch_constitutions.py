"""Download the English text of every constitution in force on constituteproject.org into raw/cal/const/<id>.txt (git-ignored).

Usage: python3 pipelines/calendar/v2/fetch_constitutions.py
The first line of each file is its address, to cite as the source.
"""
import html
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

OUT = Path(__file__).resolve().parents[3] / 'raw/cal/const'
API = 'https://www.constituteproject.org/service/constitutions?in_force=true&lang=en'


def get(url):
    return subprocess.run(['curl', '-sLf', '-m', '60', url], capture_output=True, text=True, errors='ignore').stdout


def text(page):
    page = re.sub(r'<(script|style)\b.*?</\1>', ' ', page, flags=re.S)
    page = re.sub(r'</?(p|div|li|h\d|section|br|ol|ul|tr)\b[^>]*>', '\n', page)
    page = html.unescape(re.sub(r'<[^>]+>', ' ', page))
    return re.sub(r'\n\s*\n+', '\n', re.sub(r'[ \t\xa0]+', ' ', page)).strip()


def one(cid):
    dest = OUT / f'{cid}.txt'
    if dest.exists():
        return cid, True
    url = f'https://www.constituteproject.org/constitution/{cid}?lang=en'
    body = text(get(url))
    if len(body) < 5000:
        return cid, False
    dest.write_text(url + '\n' + body + '\n')
    return cid, True


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    ids = sorted({c['id'] for c in json.loads(get(API))})
    with ThreadPoolExecutor(4) as pool:
        res = list(pool.map(one, ids))
    print(sum(ok for _, ok in res), 'of', len(ids), 'saved; failed:', [c for c, ok in res if not ok])
