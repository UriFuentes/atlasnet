import copy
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
