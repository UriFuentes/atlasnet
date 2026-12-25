"""Election Night validator (pipelines/elnight/validate.py) on the made-up documents of tests/fixtures/elnight_fictional.py."""
import json
import pathlib
import subprocess
import sys

import pytest

from pipelines.elnight import validate as V
from tests.fixtures import elnight_fictional as F

ROOT = pathlib.Path(__file__).resolve().parent.parent
NAMES = json.loads((ROOT / 'site/data/country-names.json').read_text(encoding='utf-8'))
NOW = V.to_time(F.NOW)


def run(doc, **kw):
    return V.check(doc, NAMES, now=NOW, **kw)


def ice():
    d = F.doc(F.ICELAND)
    e = d['elections'][0]
    return d, e, e['votes'][0], e['votes'][0]['counts'][0]


def test_good_documents_pass():
    assert run(F.doc(F.ICELAND, F.NIGERIA, F.SOMALIA)) == ([], [])
    assert run(F.doc()) == ([], [])


def test_missing_figures_are_fine():
    d, e, v, c = ice()
    for k in ('counted', 'countedOf', 'turnout'):
        c.pop(k)
    c['turnout'] = None
    c['results'] = [{'name': 'Test Party Beta', 'votes': 59900}]
    for k in ('stake', 'updates', 'stories', 'title'):
        e.pop(k)
    assert run(d) == ([], [])


def bad_result(k, x):
    return lambda e, v, c: c['results'][0].update({k: x})


@pytest.mark.parametrize('change,words', [
    (lambda e, v, c: e.update(country='Icelandia'), 'not a name'),
    (lambda e, v, c: e.update(id='ISL-2027-03-08'), 'id should be'),
    (lambda e, v, c: e.update(until='2027-03-05'), 'has passed'),
    (lambda e, v, c: e.update(until='2027-04-20'), 'more than 10 days'),
    (lambda e, v, c: e.update(note='x'), 'unknown field "note"'),
    (lambda e, v, c: e.update(changed='2027-03-07'), 'time with a zone'),
    (lambda e, v, c: v.update(type='parliament'), 'unknown type'),
    (lambda e, v, c: v.update(status='final'), 'unknown status'),
    (lambda e, v, c: v.update(status='voting'), 'there are counts'),
    (lambda e, v, c: v.update(status='certified', outcomes=[]), 'needs a certified'),
    (lambda e, v, c: v.update(status='disputed', outcomes=[]), 'needs the claims'),
    (lambda e, v, c: v.update(counts=[], outcomes=[]), 'needs a count'),
    (lambda e, v, c: v.update(dates=['2027-03-20'], id='ISL-legislative-2027-03-20'), 'has not started'),
    (lambda e, v, c: v.update(total=60), ''),
    (lambda e, v, c: v.update(total=40, majority=21), '50 seats given'),
    (lambda e, v, c: v['counts'].append(dict(c)), 'keep the newest'),
    (lambda e, v, c: v.update(runoff={'date': '2027-03-07', 'source': F.SRC}), 'not after the last voting day'),
    (lambda e, v, c: c.update(certified=True), 'needs status "certified"'),
    (lambda e, v, c: c.update(kind='claim'), 'need status "disputed"'),
    (lambda e, v, c: c.pop('source'), 'missing "source"'),
    (lambda e, v, c: c.pop('asOf'), 'missing "asOf"'),
    (lambda e, v, c: c.update(asOf='2027-03-09T10:00:00Z'), 'in the future'),
    (lambda e, v, c: c.update(source={'name': 'x', 'url': 'javascript:alert(1)'}), 'http(s)'),
    (lambda e, v, c: c.update(by='Exit poll by Fictional Wire'), 'not counts'),
    (lambda e, v, c: c.update(counted='82%'), 'number from 0 to 100'),
    (lambda e, v, c: c.update(counted=182), 'number from 0 to 100'),
    (bad_result('pct', 80), 'add up to'),
    (bad_result('votes', 1.5), 'whole number'),
    (bad_result('color', 'red'), 'official #rrggbb'),
    (bad_result('name', 'Test Party Alpha'), 'listed twice'),
    (bad_result('name', '<b>x</b>'), 'markup'),
    (lambda e, v, c: c.update(results=[{'name': 'A', 'pct': 0}, {'name': 'B', 'pct': 0}]), 'every share figure is 0'),
    (lambda e, v, c: c.update(results=[{'name': 'A'}]), 'no figure for A'),
])
def test_errors(change, words):
    d, e, v, c = ice()
    change(e, v, c)
    err, _ = run(d)
    if words:
        assert any(words in m for m in err), err
    else:
        assert err == []  # a chamber larger than the seats given so far


@pytest.mark.parametrize('doc', [None, [], 'x', {}, {'v': 1, 'updated': F.NOW, 'elections': 'x'}, {'v': 1, 'updated': F.NOW, 'elections': [None, {}]},
                                 {'v': 1, 'updated': F.NOW, 'elections': [{**F.ICELAND, 'id': ['x']}]}, {'v': 1, 'updated': F.NOW, 'elections': [{**F.ICELAND, 'votes': [1]}]}])
def test_malformed_documents_are_errors_not_crashes(doc):
    assert run(doc)[0]


def test_against_calendar_news_and_the_previous_version():
    cal = {'countries': {'Iceland': {'iso3': 'ISL', 'elections': [{'type': 'legislative', 'next': {'date': '2027-03-07'}}]}}}
    d, e, v, c = ice()
    day = {'date': '2027-03-07', 'stories': [{'id': 'eln-story'}]}
    assert run(d, calendar=cal, days=[day], prev=F.doc(F.ICELAND)) == ([], [])
    cal['countries']['Iceland']['elections'][0]['next']['date'] = '2027-04-07'
    assert 'in the election calendar' in run(d, calendar=cal)[1][0]
    assert 'no story' in run(d, days=[{**day, 'stories': []}])[0][0]
    c['asOf'] = '2027-03-07T21:00:00Z'
    assert 'older' in run(d, prev=F.doc(F.ICELAND))[0][0]
    v['status'] = 'provisional'
    old = F.doc(F.ICELAND)
    old['elections'][0]['votes'][0].update(status='certified', counts=[])
    assert 'goes back' in run(d, prev=old)[1][0]
    assert 'missing here' in run(F.doc(), prev=old)[1][0]


def test_runs_alone_with_paths_as_arguments(tmp_path):
    copy = tmp_path / 'validate.py'
    copy.write_bytes((ROOT / 'pipelines/elnight/validate.py').read_bytes())
    (tmp_path / 'd.json').write_text(json.dumps(F.doc(F.ICELAND)))
    cmd = [sys.executable, '-I', str(copy), str(tmp_path / 'd.json'), '--countries', str(ROOT / 'site/data/country-names.json'), '--now', F.NOW]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=tmp_path)
    assert r.returncode == 0 and '1 election, 0 errors' in r.stdout
    (tmp_path / 'd.json').write_text('{"v": 1}')
    assert subprocess.run(cmd, capture_output=True, cwd=tmp_path).returncode == 1
    (tmp_path / 'd.json').write_text('{')
    assert subprocess.run(cmd, capture_output=True, cwd=tmp_path).returncode == 2
