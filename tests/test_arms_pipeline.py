"""Coat of arms site assets (pipelines/heraldry/build_site.py output)."""
import json
import pathlib
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = ROOT / 'site'
ARMS = json.loads((SITE / 'data/arms.json').read_text(encoding='utf-8'))
NAMES = {f['properties']['n'] for f in json.loads((SITE / 'data/countries.json').read_text(encoding='utf-8'))['features']}
GAPS = ['Antarctica', 'Heard and McDonald Islands', 'Australian Indian Ocean Territories', 'Saint Helena', 'Western Sahara']


def test_names_match_countries_and_gaps_absent():
    assert set(ARMS) <= NAMES
    assert len(ARMS) == 232
    assert not set(GAPS) & set(ARMS)


def img(a):
    return Image.open(SITE / f"img/arms/{a['b']}.webp").crop((a['x'], a['y'], a['x'] + a['iw'], a['y'] + a['ih']))


def test_sheets_small_with_alpha():
    sheets = list((SITE / 'img/arms').glob('*.webp'))
    assert len(sheets) <= 32 and not list((SITE / 'img/arms').glob('*.bin'))
    assert all(p.stat().st_size <= 600 * 1024 for p in sheets)
    for n, a in ARMS.items():
        assert max(a['iw'], a['ih']) <= 512, n
        im = img(a)
        assert im.mode == 'RGBA' and im.getchannel('A').getbbox(), n
        assert abs(a['iw'] / a['ih'] - a['ar']) < .01, n


def test_fields():
    for n, a in ARMS.items():
        assert a['w'] > 0 and len(a['c']) == 2 and a['page'].startswith('https://commons.wikimedia.org/'), n
        assert a['lic'], n


def test_niue_white_box_removed():
    im = img(ARMS['Niue'])
    w, h = im.size
    for xy in [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]:
        assert im.getpixel(xy)[3] == 0


def test_antimeridian_width_sane():
    assert ARMS['Fiji']['w'] < 5 and ARMS['Russia']['w'] > 40
