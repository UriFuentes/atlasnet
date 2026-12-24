"""Resources mode pipeline: python3 -m pytest tests/test_resources_pipeline.py"""
import json
import pathlib
from pipelines.resources import build, comtrade_fetch, trade_build, validate
ROOT = pathlib.Path(__file__).resolve().parents[1]
REG = {'commodities': [{'id': 'cobalt', 'hs': ['2605', '282200']}, {'id': 'gallium', 'hs': None}]}
KNOWN = {'COD', 'CHN', 'FIN', 'TWN'}
PARTNERS = {'0': 'W00', '180': 'COD', '246': 'FIN', '899': '_X ', '490': 'S19', '156': 'CHN'}


def test_shares_fall_back_one_year_only():
    C = {'A': {2025: 50}, 'B': {2024: 20}, 'C': {2023: 9}, 'D': {2025: 0, 2024: 5}}
    assert build.shares(C, {2025: 100, 2024: 80}, 2025) == {'A': [50, 50.0, 2025], 'B': [20, 25.0, 2024]}


def test_fuel_use_needs_both_figures_for_the_same_year():
    P = {'A': {2025: 5, 2024: 4}, 'B': {2024: 30}}
    U = {'A': {2025: 10}, 'B': {2025: 10, 2024: 20}, 'C': {2025: 7}}
    assert build.fuel_use(P, U) == {'B': [20, 2024, 150.0], 'A': [10, 2025, 50.0]}


def test_trade_adds_codes_and_keeps_unnamed_origin_in_the_total():
    f = {'iso': 'CHN', 'year': 2025, 'rows': [['2605', 0, 400000], ['282200', 0, 600000], ['2605', 180, 400000], ['282200', 180, 300000],
                                              ['282200', 246, 200000], ['282200', 899, 95000], ['282200', 490, 4000], ['282200', 156, 1000]]}
    r = trade_build.build([f], REG, KNOWN, PARTNERS)
    assert r == {'cobalt': {'CHN': {'y': 2025, 'usd': 1000000, 's': [['COD', 70.0], ['FIN', 20.0]], 'u': 9.6}}}


def test_trade_skips_tiny_import_bills():
    assert trade_build.build([{'iso': 'FIN', 'year': 2025, 'rows': [['2605', 180, 900]]}], REG, KNOWN, PARTNERS) == {'cobalt': {}}


def test_capped_reply_is_split_into_smaller_batches():
    seen = []

    def get(url):
        codes = url.split('cmdCode=')[1].split('&')[0].split(',')
        seen.append(codes)
        n = 500 if len(codes) > 1 else 1
        return {'data': [{'cmdCode': codes[0], 'partnerCode': 0, 'primaryValue': 5}] * n}
    assert [r[0] for r in comtrade_fetch.rows(1, 2025, ['a', 'b', 'c'], get)] == ['a', 'b', 'c']
    assert seen[0] == ['a', 'b', 'c']


def test_shipped_file_is_valid():
    d = json.loads((ROOT / 'site/data/resources.json').read_text())
    names = {f['properties']['n'] for f in json.loads((ROOT / 'site/data/countries.json').read_text())['features']}
    assert validate.check(d, names, int(d['updated'][:4])) == [] and len(d['commodities']) == 31
