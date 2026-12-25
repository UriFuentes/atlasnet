"""UN votes pipeline (fetch, build, validate) on made-up files."""
import json
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import unvotes_fixture as fx  # noqa: E402
from pipelines.unvotes import build, fetch, validate  # noqa: E402

NAMES = {f['properties']['n'] for f in json.loads((fx.ROOT / 'site/data/countries.json').read_text())['features']}


@pytest.fixture(scope='module')
def out(tmp_path_factory):
    return fx.build(tmp_path_factory.mktemp('un'))


@pytest.fixture(scope='module')
def data(out):
    meta = json.loads((out / 'meta.json').read_text())
    votes = {}
    for c in meta['chunks']:
        votes.update(json.loads((out / c[0]).read_text()))
    ix = {lab: i for i, (n, lab) in enumerate(meta['members'])}
    return meta, {r[0]: r for r in json.loads((out / 'index.json').read_text())}, lambda i, n: votes[i][ix[n]]


def test_valid(out):
    assert validate.validate(out, NAMES) == []


def test_votes_and_blank_means_did_not_vote(data):
    _, rows, v = data
    assert [v('101', n) for n in ('France', 'United States', 'India', 'Brazil', 'Kenya', 'Tuvalu')] == ['Y', 'N', 'A', 'X', 'X', 'Y']
    assert rows['101'][9] == [188, 2, 1, 2] and rows['101'][7] == 'Made-up vote on the colour of maps' and rows['101'][3] == '99/1'


def test_without_a_vote_is_left_out(data, out):
    assert '107' not in data[1]
    assert '99/11' in (out.parent / 'raw/report.txt').read_text()


def test_seats(data):
    _, _, v = data
    assert v('106', 'Russia') == 'N' and v('106', 'Belarus') == 'Y'
    assert v('106', 'China') == '-' and v('106', 'Republic of China') == 'N'
    assert v('106', 'Yemen') == '-' and v('106', 'Yemen (Arab Republic)') == 'X'
    assert v('106', 'Serbia') == '-' and v('106', 'Yugoslavia') == 'A' and v('106', 'Czechoslovakia') == 'Y'
    assert v('203', 'Republic of China') == 'A' and v('204', 'China') == 'Y' and v('201', 'Germany') == '-'


@pytest.mark.parametrize('code,name,date,want', [
    ('YUG', 'YUGOSLAVIA', '1991-01-01', 'YUG'), ('YUG', 'YUGOSLAVIA', '2001-01-01', 'SRB'), ('SCG', 'SERBIA AND MONTENEGRO', '2005-01-01', 'SRB'),
    ('MKD', 'THE FORMER YUGOSLAV REPUBLIC OF MACEDONIA', '2005-01-01', 'MKD'), ('SUN', 'USSR', '1980-01-01', 'RUS'), ('DDR', 'GERMAN DEMOCRATIC REPUBLIC', '1980-01-01', 'DDR'),
    ('YEM', 'YEMEN', '1980-01-01', 'YAR'), ('YMD', 'DEMOCRATIC YEMEN', '1980-01-01', 'YMD'), ('YEM', 'YEMEN', '1991-01-01', 'YEM'), ('CHN', 'CHINA', '1971-10-24', 'ROC'),
    ('CHN', 'CHINA', '1971-10-25', 'CHN'), ('TZA', 'TANGANYIKA', '1963-01-01', 'EAT'), ('TZA', 'UNITED REPUBLIC OF TANZANIA', '1965-01-01', 'TZA'), ('ZAR', 'ZAIRE', '1980-01-01', 'COD')])
def test_seat_rules(code, name, date, want):
    assert build.seat(code, name, date) == want


def test_vetoes(data):
    meta, rows, v = data
    a, b = rows['V2024-12-20-S-2024-TEST1'], rows['V1971-06-03-S-TEST2']
    assert [meta['members'][i][1] for i in a[11]] == ['China', 'Russia'] and a[3] == ''
    assert v(a[0], 'China') == 'N' and v(a[0], 'Brazil') == '?' and v(a[0], 'Germany') == '-'
    assert v(b[0], 'Russia') == 'N' and v(b[0], 'Republic of China') == '?' and v(b[0], 'China') == '-'
    assert meta['vetoes'] == {'n': 2, 'through': '2024-12-20'} and meta['through'] == ['2024-12-12', '2024-12-18']


def test_build_without_vetoes_says_so(tmp_path):
    assert json.loads((fx.build(tmp_path, '--no-vetoes') / 'meta.json').read_text())['vetoes'] is None


@pytest.mark.parametrize('old,new,msg', [('ms_vote', 'vote', 'unexpected header'), ('vote_note', 'extra_column', 'unknown: [\'extra_column\']'),
                                         (',FRA,', ',QQQ,', "['QQQ']"), ('2024-12-12', '12/12/2024', 'date')])
def test_unexpected_input_stops_the_build(tmp_path, old, new, msg):
    fx.write_raw(tmp_path / 'raw')
    p = tmp_path / 'raw/ga.csv'
    p.write_text(p.read_text(encoding='utf-8-sig').replace(old, new), encoding='utf-8')
    with pytest.raises(RuntimeError, match=msg.replace('[', r'\[').replace(']', r'\]')):
        fx.build(tmp_path)


def test_wrong_totals_are_kept_beside_the_roll_call(tmp_path):
    fx.write_raw(tmp_path / 'raw')
    p = tmp_path / 'raw/ga.csv'
    p.write_text(p.read_text().replace(',188,2,1,2,193', ',187,2,1,3,193'))
    r = next(r for r in json.loads((fx.build(tmp_path) / 'index.json').read_text()) if r[0] == '101')
    assert r[9] == [188, 2, 1, 2] and r[12] == [187, 2, 1, 3]


@pytest.mark.parametrize('raw,want', [('Question of X : resolution / adopted by the General Assembly', 'Question of X'),
                                      ('Security Council resolution 2728 (2024) [on Y]', 'Security Council resolution 2728 (2024) [on Y]'),
                                      ('Rights / and duties : resolution', 'Rights / and duties')])
def test_clean_title(raw, want):
    assert build.clean_title(raw) == want


def test_numbers():
    assert [build.res_number(r, 0) for r in ('A/RES/79/1', 'A/RES/2758(XXVI)', 'S/RES/2728 (2024)', 'S/RES/82(1950)')] == ['79/1', '2758 (XXVI)', '2728 (2024)', '82 (1950)']


@pytest.mark.parametrize('old,new,msg', [(',2,Made-up', ',3,Made-up', '2 members marked, 3 counted'), ('china,', 'prc,', 'columns missing'), ('2024-12-20', '20 December 2024', 'date')])
def test_unexpected_veto_list_stops_the_build(tmp_path, old, new, msg):
    fx.write_raw(tmp_path / 'raw')
    p = tmp_path / 'raw/vetoes.csv'
    p.write_text(p.read_text().replace(old, new))
    with pytest.raises(RuntimeError, match=msg):
        fx.build(tmp_path)


def test_veto_by_china_goes_to_the_seat_of_that_day():
    assert [build.seat('CHN', '', d) for d in ('1955-12-13', '1972-08-25')] == ['ROC', 'CHN']


def test_fetch_picks_the_newest_file():
    h = '<a href="/record/4060887/files/2025_7_23_ga_voting.csv?ln=en">x</a> <a href="/record/4060887/files/2025_03_31_ga_voting_corr1.csv">y</a> <a href="/record/4060887/files/readme.csv">z</a>'
    assert fetch.newest_csv(h, 'ga') == '2025_7_23_ga_voting.csv'
    with pytest.raises(SystemExit):
        fetch.newest_csv('<html>challenge</html>', 'ga')
