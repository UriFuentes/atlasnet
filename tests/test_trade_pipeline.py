"""Trade routes pipeline (pipelines/trade) and the shipped data files."""
import datetime as dt
import json
import pytest

from pipelines.trade import build, traffic

SITE = 'site/data/'
load = lambda f: json.load(open(SITE + f, encoding='utf-8'))
G = [{'id': 'x', 'pw': 1}, {'id': 'y', 'pw': 2}]


def series(last, n, v):
    return {last - dt.timedelta(days=k): v for k in range(n)}


def test_traffic_week_base_and_common_last_day():
    last = dt.date(2026, 12, 20)
    a = {**series(dt.date(2023, 12, 31), 365, (90, 50)), **series(last, 400, (30, 10)), **series(last, 7, (3, 1))}
    b = {**series(dt.date(2023, 12, 31), 365, (10, 2)), **series(last + dt.timedelta(days=2), 400, (12, 2))}
    d = traffic.build({1: a, 2: b}, G)
    assert d['asOf'] == '2026-12-20'  # the newest day both have
    assert d['points']['x'] == {'base': 90, 'tbase': 50, 'now': 3, 'tnow': 1, 'weeks': [30] * 52 + [3]}


def test_traffic_keeps_old_base_and_refuses_gaps():
    last = dt.date(2026, 12, 20)
    D = {1: series(last, 400, (30, 10)), 2: series(last, 400, (12, 2))}
    old = {'base': 2023, 'points': {'x': {'base': 90, 'tbase': 50}, 'y': {'base': 10, 'tbase': 2}}}
    assert traffic.build(D, G, old)['points']['x']['base'] == 90
    with pytest.raises(SystemExit):
        traffic.build(D, G)  # no 2023 data and no earlier file
    del D[1][last - dt.timedelta(days=3)]
    with pytest.raises(SystemExit):
        traffic.build(D, G, old)


def test_dependence_shares():
    r = lambda i, c, v, s: {'iso3': i, 'canal': c, 'v_canal': str(v), 'v_sea_predict': str(s)}
    dep, world = build.dependence([r('AAA', 'S', 30, 100), r('BBB', 'T', 5, 100)], [r('AAA', 'S', 10, 100), r('BBB', 'S', 120, 100)],
                                  {'AAA': 'A', 'BBB': 'B'})
    assert dep['S']['A'] == [20, 30, 10]
    assert dep['S']['B'] == [60, 0, None]  # exports above 100% are an error in the source: a gap, not a number
    assert dep['T']['A'] == [0, 0, 0] and world['S'] == 40


def test_shipped_files_agree():
    t, tr, l = load('chokepoints.json'), load('trade-traffic.json'), load('trade-lanes.json')
    ids = [p['id'] for p in t['points']]
    assert len(ids) == len(set(ids)) == 24 and set(ids) == set(l['ids']) == set(tr['points'])
    names = {f['properties']['n'] for f in load('countries.json')['features']}
    for p in t['points']:
        assert set(p['dep']) <= names and p['share']['src'].startswith('https://')
        assert all(v is None or 0 <= v <= 100 for r in p['dep'].values() for v in r)
        assert all(p[k]['src'].startswith('https://') for k in ('oil', 'gas') if k in p)
        assert len(tr['points'][p['id']]['weeks']) == 53 and tr['points'][p['id']]['base'] > 0
    assert {v for x in l['lanes'] for v in x['v']} == set(range(24))  # every chokepoint has a lane
    assert [p['share']['v'] for p in t['points']] == sorted((p['share']['v'] for p in t['points']), reverse=True)
