"""calendar_status.py with the 2026-12 calendar schema: python -m pytest tests/test_calendar_status.py"""
import json
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'pipelines/calendar/calendar_status.py'


def states(tmp_path, elections, index=None):
    cal, idx = tmp_path / 'cal.json', tmp_path / 'idx.json'
    cal.write_text(json.dumps({'countries': {'X': {'elections': elections}}}))
    idx.write_text(json.dumps({'X': index or {}}))
    out = subprocess.run([sys.executable, str(SCRIPT), str(cal), str(idx), '--today', '2027-01-15', '--json'], capture_output=True, text=True, check=True)
    return [(r['type'], r['state']) for r in json.loads(out.stdout)]


def vote(kind, **kw):
    return {'type': kind, 'body': kind, 'direct': True, 'next': {'status': 'unknown'}, **kw}


def test_indirect_vote_whose_date_passed_is_flagged(tmp_path):
    e = vote('presidential', direct=False, last={'date': '2022-01-05'}, next={'status': 'due by', 'latest': '2027-01-10'})
    assert states(tmp_path, [e]) == [('presidential', 'CHECK_RESULT')]


def test_recent_indirect_vote_refreshes_politics_not_the_map(tmp_path):
    e = vote('presidential', direct=False, last={'date': '2027-01-05'}, next={'status': 'due by', 'latest': '2032-01-10'})
    assert states(tmp_path, [e], {'presidential': {'date': '2020-01-01'}}) == [('presidential', 'REFRESH_POLITICS')]


def test_upper_house_is_compared_with_the_senate_map(tmp_path):
    e = vote('upper house', last={'date': '2026-09-01', 'certified': '2026-09-20'}, next={'status': 'due by', 'latest': '2030-09-01'})
    assert states(tmp_path, [e], {'senate': {'date': '2022-09-01'}}) == [('upper house', 'UPDATE_MAP')]


def test_referendum_transition_and_unknown(tmp_path):
    els = [vote('referendum', next={'status': 'scheduled', 'date': '2027-02-01'}), vote('transition', next={'status': 'promised', 'latest': '2026-12-31'}), vote('legislative')]
    assert states(tmp_path, els) == [('referendum', 'SOON'), ('transition', 'CHECK_RESULT')]


def test_direct_vote_waits_for_certification(tmp_path):
    e = vote('legislative', last={'date': '2027-01-10'}, next={'status': 'due by', 'latest': '2031-01-10'})
    assert states(tmp_path, [e]) == [('legislative', 'AWAIT_CERT')]
