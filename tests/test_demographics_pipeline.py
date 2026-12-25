"""Demographics pipeline and the shipped data file: python3 -m pytest tests/test_demographics_pipeline.py"""
import io
import json
import pathlib
import pytest
from pipelines.demographics import build, validate
ROOT = pathlib.Path(__file__).resolve().parents[1]
HEAD = 'Entity,Code,Year,X,X (Projected)\n'


def test_parse_keeps_estimates_and_projections_apart():
    S, est, end = build.parse(io.StringIO(HEAD + 'A,AAA,-100,3,\nA,AAA,1950,4.5,\nA,AAA,1951,5,\nA,AAA,1952,,6\nB,,1950,,\n'))
    assert S == {'A': {1950: 4.5, 1951: 5.0, 1952: 6.0}}
    assert (est, end) == (1951, 1952)


def test_parse_refuses_a_year_with_both():
    with pytest.raises(SystemExit):
        build.parse(io.StringIO(HEAD + 'A,AAA,1950,4,5\n'))


def test_rows_unpack_to_the_source_values_within_half_a_step():
    meta = {k: {'est': 1951, 'end': 1952} for k in build.KEY}
    D = {'age': {'A': {1950: 20.04, 1951: 21.96, 1952: 21.9}}, 'fert': {'A': {1950: 6.123, 1951: 2.099, 1952: 2.1}}, 'urb': {},
         'pop': {'A': {1950: 1234567, 1951: 2345678, 1952: 1999999}, 'V': {1950: 500, 1951: 501, 1952: 499}}}
    r = build.row({k: 'A' for k in build.KEY}, D, meta)
    assert validate.unpack(r, 'age') == [20.0, 22.0, 21.9]
    assert validate.unpack(r, 'fert') == [6.12, 2.1, 2.1]
    assert validate.unpack(r, 'pop') == [1234600, 2345700, 2000000] and r['pk'] == [1951, 2345678]
    assert 'u' not in r
    assert validate.unpack(build.row({k: 'V' for k in build.KEY}, D, meta), 'pop') == [500, 501, 499]
    del D['age']['A'][1951]
    with pytest.raises(SystemExit):
        build.row({k: 'A' for k in build.KEY}, D, meta)


@pytest.fixture(scope='module')
def data():
    return json.loads((ROOT / 'site/data/demographics.json').read_text())


def test_shipped_file_is_consistent(data):
    assert validate.check(data, set(json.loads((ROOT / 'site/data/country-names.json').read_text()))) == []
    assert (ROOT / 'site/data/demographics.json').stat().st_size < 500_000


def test_shipped_values_match_the_un_figures(data):
    """read off the source CSVs by hand (24 Dec 2026)"""
    C, R = data['countries'], data['regions']
    for r, k, y, v in [(C['Japan'], 'age', 2026, 50.2), (C['Niger'], 'fert', 1985, 7.93), (C['Vatican'], 'pop', 2023, 501), (C['India'], 'pop', 2061, 1701300000),
                       (C['Kosovo'], 'pop', 2023, 1700000), (C['Taiwan'], 'age', 2100, 56.8), (C['Western Sahara'], 'urb', 2050, 89.8), (C['Puerto Rico'], 'fert', 2023, .94),
                       (C['Afghanistan'], 'age', 1950, 18.4), (C['Zimbabwe'], 'fert', 2100, 1.98), (C['Zimbabwe'], 'urb', 2050, 55.7), (R['World'], 'urb', 2025, 57.8)]:
        got = validate.unpack(r, k)[y - 1950]
        assert abs(got - v) <= (.011 if k == 'fert' else .051 if k != 'pop' else 0), (k, y, got)


def test_territories_are_never_given_their_sovereigns_figures(data):
    for n in ('Åland', 'Norfolk Island', 'Pitcairn Is.', 'Antarctica', 'South Georgia'):
        assert n not in data['countries']
    for n in ('Puerto Rico', 'Greenland', 'Hong Kong', 'Taiwan', 'Kosovo', 'Western Sahara', 'Palestine'):
        assert n in data['countries']


def test_urban_share_is_not_extended_past_2050(data):
    assert data['series']['urb'] == {'est': 2025, 'end': 2050, 'div': 10}
    assert {len(r['u']) for r in data['countries'].values()} == {101}
