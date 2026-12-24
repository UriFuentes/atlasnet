"""Monthly politics refresh: state bundle, leader changes (pipelines/worldpol/refresh.py) and the calendar build in a fresh folder."""
import importlib.util
import json
import pathlib
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def load(rel):
    s = importlib.util.spec_from_file_location(pathlib.Path(rel).stem + '_t', ROOT / rel)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


R, B = load('pipelines/worldpol/refresh.py'), load('pipelines/politics/state_bundle.py')
ROW = {'name': 'A', 'since': '2020-01-01', 'sinceSrc': 'https://x', 'party': 'P', 'pos': 'left', 'posSrc': 'https://y'}


@pytest.fixture
def tree(tmp_path):
    """what the scheduled run has: the bundle and the live data files"""
    B.unpack(B.pack(ROOT), tmp_path)
    (tmp_path / 'site/data').mkdir(parents=True)
    for f in ('politics', 'worldpol', 'countries', 'election-calendar'):
        shutil.copy(ROOT / f'site/data/{f}.json', tmp_path / 'site/data')
    return tmp_path


def run(tree, *a):
    r = subprocess.run([sys.executable, *a], cwd=tree, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def test_new_leader_never_inherits():
    new = {**ROW, 'name': 'B', 'since': '2026-12-20'}
    rows, fresh, check = R.merge({'X': ROW}, {'X': new}, {'X': 'B'})
    assert rows == {'X': new} and fresh == ['X'] and not check
    rows, fresh, _ = R.merge({'X': ROW}, {}, {'X': 'B'})
    assert rows == {} and fresh == []


def test_same_leader_changes_are_listed_until_accepted():
    new = {**ROW, 'pos': 'right'}
    assert R.merge({'X': ROW}, {'X': new}, {'X': 'A'}) == ({'X': ROW}, [], [('X', 'pos', 'left', 'right')])
    assert R.merge({'X': ROW}, {'X': new}, {'X': 'A'}, {'X'})[0] == {'X': new}
    left = {k: v for k, v in ROW.items() if k not in ('party', 'pos', 'posSrc')}
    assert R.merge({'X': ROW}, {'X': left}, {'X': 'A'})[2] == [('X', 'party', 'P', None)]


def test_helper_answer_fills_a_gap():
    gap = {k: v for k, v in ROW.items() if k not in ('pos', 'posSrc')}
    assert R.merge({'X': gap}, {'X': ROW}, {'X': 'A'}) == ({'X': ROW}, [], [])


def test_decisions_name_their_leader():
    fx = json.loads((ROOT / 'pipelines/worldpol/fixes.json').read_text(encoding='utf-8'))
    for k in ('tenure', 'skip', 'party', 'partyNote'):
        assert set(fx[k]) <= set(fx['for']), k
    for f in (ROOT / 'pipelines/worldpol/helper_out').glob('*.json'):
        assert all(x.get('leader') for x in json.loads(f.read_text(encoding='utf-8')).values()), f.name


def test_bundle_rejects_paths_outside_pipelines(tmp_path):
    for bad in ('../x', 'pipelines/../../x', 'site/index.html'):
        with pytest.raises(ValueError):
            B.unpack({bad: ''}, tmp_path)


def test_leader_change_drops_the_old_facts_in_a_fresh_folder(tree):
    p = tree / 'site/data/politics.json'
    d = json.loads(p.read_text(encoding='utf-8'))
    d['countries']['United Kingdom']['leaders']['headOfGovernment']['name'] = 'Someone New'
    p.write_text(json.dumps(d), encoding='utf-8')
    assert run(tree, 'pipelines/worldpol/build.py')[0] == 0
    r = json.loads((tree / 'site/data/worldpol.json').read_text(encoding='utf-8'))['countries']['United Kingdom']
    assert r['name'] == 'Someone New' and not {'since', 'party', 'pos'} & set(r)


def test_calendar_builds_in_a_fresh_folder_and_keeps_old_entries_for_bad_files(tree):
    f = tree / 'pipelines/calendar/v2/out/FRA.json'
    d = json.loads(f.read_text(encoding='utf-8'))
    d['elections'][0]['next'] = {'status': 'scheduled', 'date': '2020-01-01', 'source': 'https://example.org/x', 'sourceType': 'official'}
    f.write_text(json.dumps(d), encoding='utf-8')
    before = json.loads((tree / 'site/data/election-calendar.json').read_text(encoding='utf-8'))['countries']['France']
    assert run(tree, 'pipelines/calendar/v2/build.py')[0] == 1
    code, out = run(tree, 'pipelines/calendar/v2/build.py', '--partial')
    assert code == 0 and 'kept the old entry: FRA' in out
    cal = json.loads((tree / 'site/data/election-calendar.json').read_text(encoding='utf-8'))['countries']
    assert cal['France'] == before and len(cal) == 237


def test_a_lesser_post_never_counts_as_leading_the_country(monkeypatch):
    monkeypatch.setattr(sys, 'argv', ['x', '.'])
    spell = load('pipelines/worldpol/leaders_parse.py').spell
    rows = [['Member of the Privy Council of the United Kingdom', '2007-01-01', None], ['Prime Minister of the United Kingdom', '2026-07-20', None]]
    assert spell(rows, 'United Kingdom') == ['2026-07-20', '2026-07-20', 'Prime Minister of the United Kingdom']
    assert spell([['King of Bahrain', '2002-02-14', None]], 'Bahrain')[1] == '2002-02-14'


def test_new_leader_with_a_namesake_article_gets_nothing_from_it_even_on_a_second_run(tree):
    p = tree / 'site/data/politics.json'
    d = json.loads(p.read_text(encoding='utf-8'))
    d['countries']['Portugal']['leaders']['headOfGovernment']['name'] = 'John Smith'
    p.write_text(json.dumps(d), encoding='utf-8')
    w = tree / 'work'
    w.mkdir()
    (w / 'raw.json').write_text(json.dumps({'Portugal': {'name': 'John Smith', 'title': 'Prime Minister', 'art': 'John Smith', 'qid': 'Q1', 'text': '| party = [[Labour]]\n}}', 'parties': [['Labour', 'Labour', '| position = [[Centre-left politics|Centre-left]]\n}}']]}}))
    (w / 'parsed.json').write_text(json.dumps({'Portugal': {'name': 'John Smith', 'wp': None, 'wd': None, 'party': 'Labour'}}))
    (w / 'articles.json').write_text('{}')
    row = lambda: json.loads((tree / 'site/data/worldpol.json').read_text(encoding='utf-8'))['countries']
    before = row()
    for _ in range(2):
        code, out = run(tree, 'pipelines/worldpol/refresh.py', 'work', '--no-fetch')
        assert code == 0, out
        assert not {'since', 'party', 'pos'} & set(row()['Portugal'])
    assert {n: r for n, r in row().items() if n != 'Portugal'} == {n: r for n, r in before.items() if n != 'Portugal'}
    job = next((tree / 'pipelines/worldpol/jobs').glob('gaps-*.json'))
    assert json.loads(job.read_text(encoding='utf-8'))['Portugal'] == {'leader': 'John Smith', 'office': 'Prime Minister', 'party': None, 'need': ['pos', 'since']}
    (tree / 'pipelines/worldpol/helper_out/gaps-2027-01.json').write_text(json.dumps({'Portugal': {'leader': 'John Smith', 'since': '2026-12-20', 'sinceSrc': 'https://a.b', 'party': 'X', 'pos': 'centre', 'posSrc': 'https://a.c'}}))
    assert run(tree, 'pipelines/worldpol/refresh.py', 'work', '--no-fetch')[0] == 0
    r = row()['Portugal']
    assert (r['since'], r['party'], r['pos']) == ('2026-12-20', 'X', 'centre')
