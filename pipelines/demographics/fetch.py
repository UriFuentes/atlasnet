"""Downloads the UN population series from Our World in Data into raw/demographics (git-ignored): one zip per chart with the full CSV,
   its metadata and a readme that names each source and its licence.  python3 -m pipelines.demographics.fetch [raw dir]"""
import subprocess, sys, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / 'raw/demographics'
SLUGS = {'age': 'median-age', 'fert': 'fertility-rate-with-projections', 'urb': 'urban-population-share-2050', 'pop': 'population-with-un-projections'}


def get(slug, raw):
    p = raw / f'{slug}.zip'
    r = subprocess.run(['curl', '-sL', '--max-time', '120', '--retry', '3', '-w', '%{http_code}', '-o', str(p),
                        f'https://ourworldindata.org/grapher/{slug}.zip?csvType=full'], capture_output=True, text=True)
    ok = r.stdout.strip() == '200' and zipfile.is_zipfile(p) and {f'{slug}.csv', 'readme.md'} <= set(zipfile.ZipFile(p).namelist())
    if not ok:
        p.unlink(missing_ok=True)
    return ok


if __name__ == '__main__':
    raw = Path(sys.argv[1]) if len(sys.argv) > 1 else RAW
    raw.mkdir(parents=True, exist_ok=True)
    bad = [s for s in SLUGS.values() if not get(s, raw)]
    print('failed: ' + ', '.join(bad) if bad else f'{len(SLUGS)} files in {raw}')
    sys.exit(1 if bad else 0)
