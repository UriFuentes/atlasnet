"""UN votes: download the voting datasets of the UN Dag Hammarskjöld Library into raw/unvotes/ (git-ignored).

Sources (UN Digital Library; each record is one CSV, replaced now and then by a newer file with the date in its name, e.g. 2026_10_15_votes_ga.csv):
  ga  https://digitallibrary.un.org/record/4060887   General Assembly voting data (adopted resolutions put to a recorded vote, from 1946)
  sc  https://digitallibrary.un.org/record/4055387   Security Council voting data (adopted resolutions, from 1946)
Vetoed drafts are not resolutions, so neither file has them. The UN's Peace and Security Data Hub lists them, updated daily:
  vetoes.csv  dataset DPPA-SCVETOES, https://psdata.un.org/dataset/DPPA-SCVETOES
The Library's record pages answer scripts with a browser check (seen 25 Dec 2026), which this script does not try to pass: open the record in a browser,
note the file's name and give it with --ga / --sc (the files themselves download normally).
Licence: UN terms of use, https://digitallibrary.un.org/pages/?page=tos: non-commercial use, with the United Nations named as the source.

Refresh: python3 pipelines/unvotes/fetch.py && python3 pipelines/unvotes/build.py && python3 pipelines/unvotes/validate.py
  fetch.py            downloads what is newer than the cached copy; prints CURRENT when there is nothing new
  fetch.py --check    only says which files are newer (exit code 3 when there are any)
  fetch.py --ga F.csv --sc F.csv --vetoes F.csv   use these: a file saved by hand, or for ga and sc the name of a file on its record page
Standard library only; paths are relative to the repository."""
import argparse
import json
import pathlib
import re
import shutil
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]
RAW = ROOT / 'raw' / 'unvotes'
HOST = 'https://digitallibrary.un.org'
RECORDS = {'ga': 4060887, 'sc': 4055387}
VETO_URL = 'https://api.psdata.un.org/public/data/DPPA-SCVETOES/csv'
UA = {'User-Agent': 'atlas-unvotes/1.0'}


def open_url(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120)


def stamp(name):
    """The date in a dataset's file name as (y, m, d); (0, 0, 0) when it has none."""
    m = re.match(r'(\d{4})_(\d{1,2})_(\d{1,2})_', name)
    return tuple(int(x) for x in m.groups()) if m else (0, 0, 0)


def newest_csv(html, body):
    """The newest voting CSV linked from a record's file page."""
    names = {m for m in re.findall(r'/record/%d/files/([^"\'?#<> ]+\.csv)' % RECORDS[body], html) if {body, 'votes'} <= set(re.split(r'[_.]', m.lower())) or f'{body}_voting' in m.lower()}
    if not names:
        raise SystemExit(f'{body}: no voting CSV linked on the record page: its layout changed, or it answered with a browser check. '
                         f'Open {HOST}/record/{RECORDS[body]} in a browser and pass the CSV (saved, or its name there) with --{body}.')
    return max(names, key=lambda n: (stamp(n), n))


def save(res, dest):
    tmp = dest.with_suffix('.part')
    with open(tmp, 'wb') as f:
        shutil.copyfileobj(res, f, 1 << 20)
    with open(tmp, 'rb') as f:
        head = f.read(200).lstrip().lower()
    if dest.suffix == '.csv' and head.startswith((b'<!doctype', b'<html')):
        tmp.unlink()
        raise SystemExit(f'{dest.name}: got a web page instead of a CSV')
    tmp.replace(dest)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    for k in ('ga', 'sc', 'vetoes'):
        ap.add_argument('--' + k)
    a = ap.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    log = RAW / 'files.json'
    have = json.loads(log.read_text()) if log.exists() else {}
    news = []
    manual = [k for k in ('ga', 'sc', 'vetoes') if getattr(a, k)]
    for k in manual:
        src, dest = pathlib.Path(getattr(a, k)), RAW / (k + '.csv')
        if src.exists():
            shutil.copyfile(src, dest)
        elif k in RECORDS and src.name == str(src):
            with open_url(f'{HOST}/record/{RECORDS[k]}/files/{src.name}') as r:
                save(r, dest)
        else:
            raise SystemExit(f'{k}: no file {src}')
        have[k] = src.name
        print(f'{k}: {src.name} -> {dest}')
    if not a.vetoes and not a.check:   # changes daily and is small: always fetched
        try:
            with open_url(VETO_URL) as r:
                save(r, RAW / 'vetoes.csv')
            print('vetoes: refreshed')
        except OSError as e:
            print(f'vetoes: not refreshed ({e}); the copy in raw/unvotes is kept')
    if not manual:
        for body, rec in RECORDS.items():
            with open_url(f'{HOST}/record/{rec}/files') as r:
                name = newest_csv(r.read().decode('utf-8', 'replace'), body)
            if have.get(body) == name and (RAW / f'{body}.csv').exists():
                print(f'{body}: CURRENT ({name})')
                continue
            news.append(name)
            print(f'{body}: NEW {name} (had {have.get(body)})')
            if not a.check:
                with open_url(f'{HOST}/record/{rec}/files/{name}') as r:
                    save(r, RAW / f'{body}.csv')
                have[body] = name
    if not a.check:
        log.write_text(json.dumps(have, indent=1))
    if a.check and news:
        sys.exit(3)


if __name__ == '__main__':
    main()
