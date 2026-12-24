import copy
import json
import pathlib
import pytest
from pipelines.sanctions.build import merge
from pipelines.sanctions.validate import validate

NAMES = {'Iran', 'Belarus'}
SENDERS = [{'id': i, 'name': i} for i in ('un', 'eu', 'us')]


def part(sender, **row):
    r = {'id': sender + '-a', 'n': 'Iran', 'title': 'Iran', 'from': '2006-12-23', 'to': None, 'measures': ['assets'], 'legal': None, 'note': None, 'src': 'https://a', 'endSrc': None}
    return {'sender': sender, 'asOf': '2026-12-24', 'purpose': 'p', 'purposeSrc': 'https://p', 'regimes': [{**r, **row}], 'themes': [{'name': 'Terrorism', 'src': 'https://t'}], 'gaps': 'g'}


def errs(**row):
    return validate(merge(SENDERS, [part('un', **row), part('eu'), part('us')]), NAMES, today='2026-12-24')


def test_valid():
    assert errs() == []


def test_merge_tags_sender():
    d = merge(SENDERS, [part('un'), part('eu')])
    assert [r['by'] for r in d['regimes']] == ['un', 'eu'] and d['themes'][0]['by'] == 'un' and d['gaps'] == {'un': 'g', 'eu': 'g'}


@pytest.mark.parametrize('row,msg', [
    ({'n': 'Persia'}, 'unknown country'), ({'src': ''}, 'missing src'), ({'measures': ['ban']}, 'bad measures'), ({'from': '2006-13'}, 'bad dates'),
    ({'to': '2016-01-16'}, 'without endSrc'), ({'to': '2005', 'endSrc': 'https://e'}, 'not before'), ({'from': '2027-01-01'}, 'future'),
    ({'from': '1980', 'to': '1981', 'endSrc': 'https://e'}, 'ended before 1990'), ({'title': ''}, 'missing title')])
def test_rejects(row, msg):
    assert any(msg in e for e in errs(**row)), errs(**row)


def test_overlap_and_duplicate_id():
    p = part('un')
    p['regimes'].append(copy.deepcopy(p['regimes'][0]))
    e = validate(merge(SENDERS, [p, part('eu'), part('us')]), NAMES, today='2026-12-24')
    assert any('duplicate id' in x for x in e) and any('overlapping' in x for x in e)


ROOT = pathlib.Path(__file__).resolve().parents[1]


@pytest.fixture(scope='module')
def shipped():
    return json.loads((ROOT / 'site/data/sanctions.json').read_text(encoding='utf-8'))


def test_shipped_file_is_valid_and_up_to_date(shipped):
    names = {f['properties']['n'] for f in json.loads((ROOT / 'site/data/countries.json').read_text(encoding='utf-8'))['features']}
    load = lambda p: json.loads(p.read_text(encoding='utf-8'))
    assert validate(shipped, names) == []
    P = ROOT / 'pipelines/sanctions'
    assert merge(load(P / 'senders.json'), [load(p) for p in sorted((P / 'helper_out').glob('*.json'))]) == shipped


def test_shipped_targets(shipped):
    now = {s: {r['n'] for r in shipped['regimes'] if r['by'] == s and not r['to']} for s in ('un', 'eu', 'us')}
    assert {'North Korea', 'Iran', 'Libya', 'Somalia', 'Haiti'} <= now['un'] and 'Russia' not in now['un']
    assert {'Russia', 'Belarus', 'China', 'Syria'} <= now['eu'] and 'United States' not in now['eu']
    assert {'Cuba', 'Russia', 'Venezuela'} <= now['us'] and not {'Ethiopia', 'Zimbabwe'} & now['us']


def test_shipped_wording_is_for_readers(shipped):
    for r in shipped['regimes']:
        t = f"{r['title']} {r['legal']} {r['note']}".lower()
        assert not any(w in t for w in ('the job', 'gaps', 'from memory', 'search result', 'someone else', 'not opened')), r['id']
        assert r['measures'] and r['legal'], r['id']
