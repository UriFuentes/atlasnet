"""Conflict mode pipeline tests (pipelines/conflicts)."""
import pytest
import copy

from pipelines.conflicts.validate import validate

CN = {'Ukraine', 'Russia', 'North Korea', 'Sudan', 'Cyprus', 'Turkey'}


def ok():
    return {'updated': '2026-12-06', 'month': '2026-12', 'tierDefs': {},
            'conflicts': [{
                'id': 'russia-ukraine', 'name': 'Russia–Ukraine war', 'tier': 'war', 'type': 'interstate', 'ucdp': 13243,
                'tierBasis': {'deaths': 1500, 'period': '2025', 'src': 'https://ucdp.uu.se/a'},
                'countries': ['Ukraine', 'Russia'], 'centre': [35.0, 48.5],
                'start': {'date': '2022-02-24', 'label': 'full-scale invasion', 'src': 'https://a'},
                'summary': 's', 'summarySrc': ['https://a'],
                'sides': [
                    {'id': 'a', 'role': 'blue', 'basis': 'b', 'basisSrc': 'https://un',
                     'parties': [{'name': 'Ukraine', 'n': 'Ukraine', 'kind': 'state', 'src': 'https://a'}]},
                    {'id': 'b', 'role': 'red', 'basis': 'b', 'basisSrc': 'https://un',
                     'parties': [{'name': 'Russia', 'n': 'Russia', 'kind': 'state', 'src': 'https://a'}]}],
                'backers': [{'n': 'North Korea', 'side': 'b', 'kind': 'troops', 'from': '2024-10', 'to': None, 'src': 'https://a'}],
                'support': [],
                'casualties': [{'type': 'battle_deaths', 'value': 1500, 'low': None, 'high': None, 'period': '2025',
                                'asOf': '2026-06-10', 'srcName': 'UCDP', 'src': 'https://ucdp.uu.se/a'}],
                'control': {'method': 'polygon', 'asOf': '2026-11-30', 'rest': 'a', 'restSrc': 'https://a',
                            'srcName': 'x', 'src': 'https://a', 'licence': 'CC BY 4.0', 'shares': []},
                'sources': ['https://a']}],
            'ended': []}


def c0(d):
    return d['conflicts'][0]


def test_valid_minimal():
    assert validate(ok(), CN) == []


def test_unknown_country():
    d = ok(); c0(d)['countries'] = ['Ukrane']
    e = validate(d, CN)
    assert len(e) == 1 and 'Ukrane' in e[0]


def test_red_blue_needs_basis():
    d = ok(); c0(d)['sides'][1]['basisSrc'] = None
    assert any('basis' in x for x in validate(d, CN))


def test_grey_needs_no_basis():
    d = ok()
    for s, r in zip(c0(d)['sides'], ('grey1', 'grey2')):
        s['role'] = r; s['basis'] = None; s['basisSrc'] = None
    assert validate(d, CN) == []


def test_row_without_src():
    d = ok(); del c0(d)['casualties'][0]['src']
    assert validate(d, CN)


def test_dates():
    d = ok(); c0(d)['start']['date'] = '2022-02-31'
    assert validate(d, CN)
    d = ok(); c0(d)['start']['date'] = '1974'
    assert validate(d, CN) == []
    d = ok(); c0(d)['backers'][0]['from'] = '2024-10'
    assert validate(d, CN) == []


def test_tier_basis_or_note():
    d = ok(); c0(d)['tierBasis'] = None
    assert validate(d, CN)
    c0(d)['tierNote'] = 'No information: not yet coded by UCDP'
    assert validate(d, CN) == []


def test_ids_stable():
    e = validate(ok(), CN, prev_ids={'sudan-war'})
    assert any('sudan-war' in x for x in e)
    d = ok(); d['ended'] = [{'id': 'sudan-war', 'name': 'x', 'endedMonth': '2026-12', 'reason': 'r', 'src': 'https://a'}]
    assert validate(d, CN, prev_ids={'sudan-war'}) == []


def test_news_ids_exist():
    news = {'days': [{'date': '2026-12-03', 'stories': [{'id': 's1', 'countries': ['Ukraine'], 'conflict': ['nope']}]}]}
    assert any('nope' in x for x in validate(ok(), CN, news=news))
    news['days'][0]['stories'][0]['conflict'] = ['russia-ukraine']
    assert validate(ok(), CN, news=news) == []


def ctl(areas):
    return {'q': 100, 'russia-ukraine': {'asOf': '2026-11-30', 'src': 'https://a', 'areas': areas}}


def test_admin1_ids():
    c = ctl([{'side': 'b', 'kind': 'held', 'regions': ['UA-99']}])
    assert validate(ok(), CN, region_ids={'UKR': {'UA-74'}}, control=c)
    c = ctl([{'side': 'b', 'kind': 'held', 'regions': ['UA-74']}])
    assert validate(ok(), CN, region_ids={'UKR': {'UA-74'}}, control=c) == []


def test_contested_needs_sides():
    c = ctl([{'side': None, 'kind': 'contested', 'rings': [[0, 0, 1, 0, 0, 1]]}])
    assert any('sides' in x for x in validate(ok(), CN, control=c))
    c = ctl([{'side': None, 'kind': 'contested', 'sides': ['a', 'b'], 'rings': [[0, 0, 1, 0, 0, 1]]}])
    assert validate(ok(), CN, control=c) == []


def test_rest_side_exists():
    d = ok(); c0(d)['control']['rest'] = 'c'
    assert validate(d, CN)


# ---------- Task 2: UCDP fetch ----------
from pipelines.conflicts.ucdp_fetch import latest_links, tier_for, candidates

HTML = '''<a href="https://ucdp.uu.se/downloads/ged/ged261-csv.zip">x</a>
<a href="https://ucdp.uu.se/downloads/ucdpprio/ucdp-prio-acd-261-csv.zip">x</a>
<a href="https://ucdp.uu.se/downloads/brd/ucdp-brd-conf-261-csv.zip">x</a>
<a href="https://ucdp.uu.se/downloads/candidateged/GEDEvent_v26_0_10.csv">x</a>
<a href="https://ucdp.uu.se/downloads/candidateged/GEDEvent_v26_01_26_09.csv">x</a>'''


def test_latest_links():
    L = latest_links(HTML)
    assert L['acd'].endswith('ucdp-prio-acd-261-csv.zip')
    assert L['brd'].endswith('ucdp-brd-conf-261-csv.zip')
    assert L['cand_months'] == ['https://ucdp.uu.se/downloads/candidateged/GEDEvent_v26_0_10.csv']
    assert L['cand_ytd'].endswith('GEDEvent_v26_01_26_09.csv')


def test_tier_for():
    assert tier_for(1000) == 'war' and tier_for(999) == 'minor' and tier_for(25) == 'minor' and tier_for(24) is None


def acd(cid, typ='3', loc='Sudan', a='Government of Sudan', b='RSF'):
    return {'conflict_id': cid, 'location': loc, 'side_a': a, 'side_a_2nd': '', 'side_b': b, 'side_b_2nd': '', 'year': '2025',
            'type_of_conflict': typ, 'start_date': '2023-04-15', 'intensity_level': '1'}


def ev(cid, month, best, tov='1', country='Sudan'):
    return {'conflict_new_id': cid, 'type_of_violence': tov, 'best': str(best), 'country': country,
            'date_start': f'{month}-15 00:00:00.000', 'conflict_name': 'Sudan: Government', 'side_a': 'Government of Sudan', 'side_b': 'RSF'}


def test_trailing_12_beats_annual():
    brd = [{'conflict_id': '1', 'year': '2025', 'bd_best': '300'}]
    cand = [ev('1', m, 100) for m in ['2025-12'] + [f'2026-{i:02d}' for i in range(1, 12)]]
    C = candidates([acd('1')], brd, cand, ('2025-12', '2026-11'))
    assert C[1]['tier'] == 'war' and C[1]['deaths'] == 1200 and C[1]['period'] == 'Dec 2025–Nov 2026'


def test_annual_beats_trailing():
    C = candidates([acd('1')], [{'conflict_id': '1', 'year': '2025', 'bd_best': '1300'}], [ev('1', '2026-01', 30)], ('2025-12', '2026-11'))
    assert C[1]['deaths'] == 1300 and C[1]['period'] == '2025' and C[1]['tier'] == 'war'


def test_non_state_excluded():
    cand = [ev('1', '2026-01', 500, tov='2'), ev('1', '2026-02', 500, tov='3'), ev('1', '2026-03', 10)]
    C = candidates([acd('1')], [], cand, ('2025-12', '2026-11'))
    assert C[1]['deaths'] == 10 and C[1]['tier'] is None


def test_out_of_window_ignored():
    C = candidates([acd('1')], [], [ev('1', '2025-10', 500)], ('2025-12', '2026-11'))
    assert C[1]['deaths'] == 0


def test_type_map():
    C = candidates([acd('1', '2'), acd('2', '3'), acd('3', '4'), acd('4', '1')], [], [], ('2025-12', '2026-11'))
    assert [C[i]['type'] for i in (1, 2, 3, 4)] == ['interstate', 'intrastate', 'internationalized', 'intrastate']


def test_new_conflict_from_candidates_only():
    C = candidates([], [], [ev('9', '2026-05', 40)], ('2025-12', '2026-11'))
    assert C[9]['tier'] == 'minor' and C[9]['countries'] == ['Sudan'] and C[9]['side_a'] == 'Government of Sudan'


def test_old_conflicts_dropped():
    old = dict(acd('5'), year='1990')
    C = candidates([acd('1'), old], [], [], ('2025-12', '2026-11'))
    assert 5 not in C and 1 in C


def test_annual_only_from_latest_dataset_year():
    brd = [{'conflict_id': '1', 'year': '2022', 'bd_best': '90000'}, {'conflict_id': '2', 'year': '2025', 'bd_best': '50'}]
    C = candidates([acd('1'), acd('2')], brd, [ev('1', '2026-01', 40)], ('2025-12', '2026-11'))
    assert C[1]['deaths'] == 40 and C[1]['annual'] is None


# ---------- Task 3: regions + jobs ----------
from pipelines.conflicts.regions import region_file
from pipelines.conflicts.make_jobs import make_jobs


def ne(code, name, x):
    return {'type': 'Feature', 'properties': {'iso_3166_2': code, 'name': name, 'adm0_a3': 'SDN'},
            'geometry': {'type': 'Polygon', 'coordinates': [[[x, 10], [x + 1, 10], [x + 1, 11], [x, 11], [x, 10]]]}}


def test_region_file_shape():
    R = region_file([ne('SD-DS', 'South Darfur', 24), ne('SD-KH', 'Khartoum', 32)], 'SDN', 'Sudan')
    assert R['country'] == 'Sudan' and len(R['features']) == 2
    p = R['features'][0]['properties']
    assert p['id'] == 'SD-DS' and p['n'] == 'South Darfur' and len(p['c']) == 2


def cand(i, tier='minor', countries=('Sudan',)):
    return {'ucdp': i, 'name': f'c{i}', 'countries': list(countries), 'side_a': 'a', 'side_b': 'b', 'tier': tier, 'deaths': 100, 'period': '2025'}


RI = {'Sudan': {'iso3': 'SDN', 'regions': [['SD-DS', 'South Darfur']]}}


def test_jobs_size_and_regions():
    J = make_jobs({i: cand(i) for i in range(17)}, [], RI)
    assert [len(j['conflicts']) for j in J] == [8, 8, 1]
    assert J[0]['conflicts'][0]['regions'] == {'SDN': [['SD-DS', 'South Darfur']]}


def test_untiered_left_out():
    J = make_jobs({1: cand(1), 2: cand(2, tier=None)}, [], RI)
    assert [c['ucdp'] for j in J for c in j['conflicts']] == [1]


def test_extra_frozen_included():
    J = make_jobs({}, [{'name': 'Cyprus', 'countries': ['Cyprus'], 'tier': 'frozen'}], RI)
    assert J[0]['conflicts'][0]['name'] == 'Cyprus' and J[0]['conflicts'][0]['ucdp'] is None


# ---------- Task 4: control geometry ----------
from shapely.geometry import Polygon, box
from pipelines.conflicts.control import encode, decode, share


def test_roundtrip():
    g = Polygon([(30, 45), (32, 45), (32, 47), (30, 47)], [[(30.5, 45.5), (31, 45.5), (31, 46), (30.5, 46)]])
    R = encode(g)
    assert len(R) == 2
    back = decode(R)
    assert all(abs(x - a) <= 0.01 and abs(y - b) <= 0.01 for (x, y), (a, b) in zip(back[0], g.exterior.coords))
    assert Polygon(back[0], [back[1]]).area == pytest.approx(g.area, rel=0.02)


def test_share_half():
    assert share([box(0, -1, 1, 1)], box(-1, -1, 1, 1)) == 50.0


def test_share_high_lat_equal_area():
    s = share([box(0, 61, 2, 62)], box(0, 60, 2, 62))
    assert 48 <= s < 50


# ---------- Task 5: build ----------
from pipelines.conflicts.build import merge, archive_append


def helper(ucdp=309, name='Sudanese civil war', **kw):
    h = copy.deepcopy(c0(ok()))
    for k in ('id', 'tier', 'tierBasis', 'ucdp'):
        h.pop(k, None)
    h.update({'ucdp': ucdp, 'name': name, 'drop': False, 'countries': ['Sudan'], 'tier': None, 'notes': 'n',
              'control': {'method': 'admin1', 'asOf': '2026-11-30', 'rest': 'a', 'restSrc': 'https://a', 'srcName': 'x', 'src': 'https://a',
                          'licence': None, 'areas': [{'side': 'b', 'kind': 'held', 'regions': ['SD-DS']}], 'polygonSource': None}})
    h['sides'][0]['parties'][0]['n'] = None
    h['sides'][1]['parties'][0]['n'] = None
    h['backers'] = []
    h.update(kw)
    return h


CANDS = {309: {'ucdp': 309, 'type': 'intrastate', 'deaths': 1500, 'period': '2025', 'tier': 'war', 'src': 'https://ucdp.uu.se/conflict/309'}}


def test_merge_fills_tier_from_ucdp():
    D, C = merge(CANDS, [helper()], {}, None, '2026-12')
    c = D['conflicts'][0]
    assert c['tier'] == 'war' and c['tierBasis']['deaths'] == 1500
    assert c['casualties'][0]['type'] == 'battle_deaths' and c['casualties'][0]['srcName'] == 'UCDP'
    assert C[c['id']]['areas'][0]['regions'] == ['SD-DS'] and 'areas' not in c['control']
    assert 'notes' not in c and 'drop' not in c


def test_ids_reused():
    prev = {'conflicts': [{'id': 'sudan-war', 'ucdp': 309, 'name': 'Sudan war'}], 'ended': []}
    D, _ = merge(CANDS, [helper()], {}, prev, '2026-12')
    assert D['conflicts'][0]['id'] == 'sudan-war'


def test_new_id_is_slug():
    D, _ = merge(CANDS, [helper(name='Sudanese civil war')], {}, None, '2026-12')
    assert D['conflicts'][0]['id'] == 'sudanese-civil-war'


def test_ended():
    prev = {'conflicts': [{'id': 'x', 'ucdp': 1, 'name': 'X war'}], 'ended': []}
    D, _ = merge(CANDS, [helper()], {}, prev, '2026-12')
    assert D['ended'][0]['id'] == 'x' and D['ended'][0]['endedMonth'] == '2026-12'
    assert 'x' not in [c['id'] for c in D['conflicts']]


def test_dropped_seed_skipped():
    D, _ = merge({}, [helper(ucdp=None, name='Korea', drop=True, dropReason='no basis')], {}, None, '2026-12')
    assert D['conflicts'] == []


def test_frozen_seed():
    h = helper(ucdp=None, name='Cyprus', tier='frozen', frozenBasis={'text': 'RULAC: occupation', 'src': 'https://rulac.org/x'})
    D, _ = merge({}, [h], {}, None, '2026-12')
    c = D['conflicts'][0]
    assert c['tier'] == 'frozen' and c['tierBasis']['src'] == 'https://rulac.org/x' and c['ucdp'] is None


def test_shares_computed_only_for_polygon():
    D, _ = merge(CANDS, [helper()], {}, None, '2026-12')
    assert D['conflicts'][0]['control']['shares'] == []
    adapter = {309: {'asOf': '2026-12-01', 'src': 'https://map', 'srcName': 'Map', 'licence': 'CC BY',
                     'areas': [{'side': 'b', 'kind': 'held', 'geom': box(0, -1, 1, 1)}]}}
    D, C = merge(CANDS, [helper()], adapter, None, '2026-12', {'Sudan': box(-1, -1, 1, 1)})
    c = D['conflicts'][0]
    assert c['control']['method'] == 'polygon' and c['control']['shares'] == [{'side': 'b', 'of': 'Sudan', 'pct': 50.0, 'computed': True}]
    assert C[c['id']]['areas'][0]['rings'] and 'geom' not in C[c['id']]['areas'][0]


def test_archive_replace_month():
    D, C = merge(CANDS, [helper()], {}, None, '2026-12')
    A = archive_append({}, '2026-12', D, C)
    A = archive_append(A, '2026-12', D, C)
    assert list(A) == ['2026-12'] and 'summary' not in A['2026-12']['conflicts']['conflicts'][0]
    assert 'summary' in D['conflicts'][0]


def test_unidentified_actors_left_out():
    c = dict(cand(3), side_a='XXX475', side_b='XXX475', name='XXX475')
    J = make_jobs({1: cand(1), 3: c}, [], RI)
    assert [x['ucdp'] for j in J for x in j['conflicts']] == [1]


def test_region_files_named_in_control():
    D, C = merge(CANDS, [helper()], {}, None, '2026-12', region_index={'SDN': {'SD-DS', 'SD-KH'}, 'TCD': {'TD-OD'}})
    assert C[D['conflicts'][0]['id']]['regionFiles'] == ['SDN']


# ---------- orchestrator overrides ----------
from pipelines.conflicts.build import apply_overrides


def test_override_replaces_fields_and_merges_sides_by_id():
    h = helper()
    ov = {'309': {'_why': 'seat', 'start': {'date': '2023-04-15', 'label': 'x', 'src': 'https://u'},
                  'sides': {'a': {'role': 'blue', 'basis': 'UN seat', 'basisSrc': 'https://undocs.org/A/80/1'}}}}
    out = apply_overrides([h], ov)
    assert out[0]['start']['date'] == '2023-04-15' and '_why' not in out[0]
    a = next(s for s in out[0]['sides'] if s['id'] == 'a')
    assert a['role'] == 'blue' and a['basisSrc'] == 'https://undocs.org/A/80/1' and a['parties'] == h['sides'][0]['parties']
    assert next(s for s in h['sides'] if s['id'] == 'a').get('basisSrc') != 'https://undocs.org/A/80/1'  # input not mutated


def test_override_by_name_for_seeds():
    h = helper(ucdp=None, name='Cyprus')
    out = apply_overrides([h], {'name:cyprus': {'summary': 'S'}})
    assert out[0]['summary'] == 'S'


def test_override_appends_casualties():
    h = helper()
    row = {'type': 'civilians_killed', 'value': 10, 'low': None, 'high': None, 'period': '2025', 'asOf': '2025-12-31', 'srcName': 'OHCHR', 'src': 'https://o'}
    out = apply_overrides([h], {'309': {'+casualties': [row]}})
    assert out[0]['casualties'][-1] == row and len(out[0]['casualties']) == len(h.get('casualties') or []) + 1


def test_override_unknown_key_reported():
    import pytest
    with pytest.raises(KeyError):
        apply_overrides([helper()], {'999': {'summary': 'S'}})


# ---------- UNHCR displacement ----------
from pipelines.conflicts.unhcr_fetch import attach_displacement


def test_unhcr_rows_for_first_country_summed():
    items = [{'coo_iso': 'SDN', 'refugees': '1,200', 'idps': 9000, 'year': 2025}, {'coo_iso': 'SDN', 'refugees': 300, 'idps': '-', 'year': 2025},
             {'coo_iso': 'UKR', 'refugees': 5, 'idps': 0, 'year': 2025}]
    cs = [{'countries': ['Sudan', 'Chad'], 'casualties': []}, {'countries': ['Sudan'], 'casualties': []}]
    attach_displacement(cs, items, {'Sudan': 'SDN', 'Chad': 'TCD'}, 2025)
    r = cs[0]['casualties']
    assert [x['type'] for x in r] == ['displaced_internal', 'refugees']
    assert r[0]['value'] == 9000 and r[1]['value'] == 1500 and r[0]['srcName'].startswith('UNHCR')
    assert 'country total' in r[0]['period'] and r[0]['src'].startswith('https://')
    assert [x['type'] for x in cs[1]['casualties']] == ['displaced_internal', 'refugees']


def test_unhcr_zero_or_missing_skipped():
    cs = [{'countries': ['Ukraine'], 'casualties': []}]
    attach_displacement(cs, [{'coo_iso': 'UKR', 'refugees': 0, 'idps': None}], {'Ukraine': 'UKR'}, 2025)
    assert cs[0]['casualties'] == []


# ---------- UN-seat rule (civil wars) ----------
from pipelines.conflicts.build import un_seat_roles

SEATS = {'doc': 'A/80/547', 'src': 'https://undocs.org/A/80/547', 'accepted': ['Sudan', 'Mali'], 'deferred': ['Myanmar'], 'rival': ['Libya']}


def grey(name='X', countries=('Sudan',), typ='intrastate', b_kinds=('armed group',)):
    return {'name': name, 'type': typ, 'countries': list(countries),
            'sides': [{'id': 'a', 'role': 'grey1', 'basis': None, 'basisSrc': None, 'parties': [{'name': 'SAF', 'n': 'Sudan', 'kind': 'state'}]},
                      {'id': 'b', 'role': 'grey2', 'basis': None, 'basisSrc': None, 'parties': [{'name': 'P', 'n': None, 'kind': k} for k in b_kinds]}]}


def test_seat_holder_blue_armed_groups_red():
    c = un_seat_roles(grey(), 'Government of Sudan', SEATS)
    a, b = c['sides']
    assert a['role'] == 'blue' and a['basisSrc'] == 'https://undocs.org/A/80/547' and 'A/80/547' in a['basis']
    assert b['role'] == 'red' and b['basisSrc'] == 'https://undocs.org/A/80/547'


def test_seat_rule_skips_deferred_rival_foreign_and_interstate():
    for c, sa in [(grey(countries=['Myanmar']), 'Government of Myanmar (Burma)'),
                  (grey(countries=['Libya']), 'Government of Libya'),
                  (grey(countries=['Chad', 'Sudan']), 'Government of Sudan'),       # main theatre is another country
                  (grey(typ='interstate'), 'Government of Sudan'),
                  (grey(b_kinds=('armed group', 'state')), 'Government of Sudan'),  # a state on the other side
                  (grey(), 'Government of Chad')]:                                  # not in the accepted list
        assert [s['role'] for s in un_seat_roles(c, sa, SEATS)['sides']] == ['grey1', 'grey2']


def test_seat_rule_keeps_helper_red_blue():
    c = grey()
    c['sides'][0].update(role='blue', basis='own', basisSrc='https://press.un.org/x')
    c['sides'][1].update(role='red', basis='own', basisSrc='https://press.un.org/x')
    assert un_seat_roles(c, 'Government of Sudan', SEATS)['sides'][0]['basis'] == 'own'


# ---------- merge clean-up of helper slips ----------
from pipelines.conflicts.build import slug


def test_slug_dash_becomes_hyphen():
    assert slug('Israel–Hamas war (Gaza)') == 'israel-hamas-war-gaza'


def test_missing_start_falls_back_to_ucdp():
    cands = {309: dict(CANDS[309], ucdpStart='2023-04-15')}
    D, _ = merge(cands, [helper(start={'date': None, 'label': None, 'src': None})], {}, None, '2026-12')
    assert D['conflicts'][0]['start'] == {'date': '2023-04-15', 'label': 'start of the current episode as recorded by UCDP', 'src': 'https://ucdp.uu.se/conflict/309'}


def test_backer_non_date_bounds_cleared_and_empty_casualties_dropped():
    h = helper(backers=[{'n': 'Chad', 'side': 'b', 'kind': 'troops', 'from': 'Chad', 'to': 'Sudan', 'src': 'https://x'}],
               casualties=[{'type': 'civilians_killed', 'value': None, 'low': None, 'high': None, 'period': 'x', 'asOf': None, 'srcName': 'x', 'src': 'https://x'}])
    c = merge(CANDS, [h], {}, None, '2026-12')[0]['conflicts'][0]
    assert c['backers'][0]['from'] is None and c['backers'][0]['to'] is None
    assert [r['type'] for r in c['casualties']] == ['battle_deaths']


def test_low_only_casualty_is_at_least():
    D = ok()
    D['conflicts'][0]['casualties'] = [{'type': 'killed_total', 'value': None, 'low': 7000, 'high': None, 'period': 'since 2017', 'asOf': None, 'srcName': 'x', 'src': 'https://x'}]
    assert not [e for e in validate(D, CN) if 'casualty' in e]


def test_ucdp_country_spelling_normalised():
    h = helper(backers=[{'n': 'United States of America', 'side': 'a', 'kind': 'strikes', 'from': None, 'to': None, 'src': 'https://x'}])
    assert merge(CANDS, [h], {}, None, '2026-12')[0]['conflicts'][0]['backers'][0]['n'] == 'United States'


from pipelines.conflicts.build import keep_region_file


def test_region_file_pruned_only_if_generated_and_unused():
    gen = {'SDN', 'AZE', 'BRA'}
    assert keep_region_file('SDN', {'SDN'}, set(), gen)       # a conflict uses it
    assert keep_region_file('BRA', set(), {'BRA'}, gen)       # an election map uses it
    assert keep_region_file('ZAF', set(), set(), gen)         # not made by this pipeline: never touched
    assert not keep_region_file('AZE', set(), {'BRA'}, gen)   # generated for conflicts, no longer used


def test_unknown_start_allowed_but_dated_start_needs_src():
    D = ok()
    D['conflicts'][0]['start'] = None
    assert not [e for e in validate(D, CN) if 'start' in e]
    D['conflicts'][0]['start'] = {'date': '2020', 'label': 'x', 'src': None}
    assert [e for e in validate(D, CN) if 'start' in e]


def test_current_episode_start_kept():
    a = dict(acd('7'), start_date='1987-10-15', start_date2='2015-08-23')
    C = candidates([a], [], [], ('2025-11', '2026-10'))
    assert C[7]['ucdpStart'] == '1987-10-15' and C[7]['ucdpStart2'] == '2015-08-23'


def test_fallback_start_is_current_episode():
    cands = {309: dict(CANDS[309], ucdpStart='1987-10-15', ucdpStart2='2015-08-23')}
    c = merge(cands, [helper(start=None)], {}, None, '2026-12')[0]['conflicts'][0]
    assert c['start']['date'] == '2015-08-23' and 'current' in c['start']['label']
    assert c['roots'] == {'date': '1987-10-15', 'label': 'first recorded onset of this armed conflict (UCDP)', 'src': 'https://ucdp.uu.se/conflict/309'}


from pipelines.conflicts.build import control_layer


def test_control_pass_replaces_helper_control_but_not_overrides():
    ctl = {'method': 'admin1', 'asOf': '2026-11-28', 'rest': 'a', 'restSrc': 'https://r', 'srcName': 'S', 'src': 'https://s', 'licence': None,
           'areas': [{'side': 'b', 'kind': 'held', 'regions': ['SD-DS']}], 'polygonSource': None}
    ov = control_layer({'1': {'control': {'method': 'none'}}}, [{'ucdp': 309, 'control': ctl, 'notes': 'n'}, {'ucdp': 1, 'control': ctl}])
    assert ov['309'] == {'control': ctl} and ov['1'] == {'control': {'method': 'none'}}
    out = apply_overrides([helper(control={'method': 'none'})], {'309': ov['309']})
    assert out[0]['control']['areas'][0]['regions'] == ['SD-DS']


def test_region_files_fewest_covering():
    h = helper(control={'method': 'admin1', 'asOf': '2026-11-30', 'rest': None, 'restSrc': None, 'srcName': 'x', 'src': 'https://a', 'licence': None,
                        'areas': [{'side': 'a', 'kind': 'held', 'regions': ['UA-09', 'UA-43']}], 'polygonSource': None})
    _, C = merge(CANDS, [h], {}, None, '2026-12', region_index={'RUS': {'UA-43', 'RU-MOS'}, 'UKR': {'UA-09', 'UA-43'}})
    assert next(v for k, v in C.items() if k != 'q')['regionFiles'] == ['UKR']


# ---- monthly cloud run (Task 11) ----
from pipelines.conflicts.build import latest_helpers, election_region_files
from pipelines.conflicts.make_jobs import refresh_ids, control_jobs
from pipelines.conflicts import bundle


def test_latest_helpers_last_wins_per_ucdp_and_name():
    H = [{'ucdp': 1, 'name': 'A', 'v': 1}, {'ucdp': None, 'name': 'Cyprus', 'v': 1},
         {'ucdp': 2, 'name': 'B', 'v': 1}, {'ucdp': 1, 'name': 'A renamed', 'v': 2},
         {'ucdp': None, 'name': 'Cyprus', 'v': 2}]
    out = latest_helpers(H)
    assert [(h['ucdp'], h['v']) for h in out] == [(1, 2), (None, 2), (2, 1)]


def test_election_region_files_none_without_index(tmp_path):
    assert election_region_files(str(tmp_path)) is None
    (tmp_path / 'data' / 'elections').mkdir(parents=True)
    (tmp_path / 'data' / 'elections' / 'index.json').write_text('{"Chile": {"iso3": "CHL"}, "Peru": {"iso3": "PER"}}')
    (tmp_path / 'data' / 'elections' / 'CHL.json').write_text('{"leg": {"regions": {"CL-AP": {}}}}')
    (tmp_path / 'data' / 'elections' / 'PER.json').write_text('{"pres": {"regions": {}}}')
    assert election_region_files(str(tmp_path)) == {'CHL'}


def test_refresh_ids_new_changed_and_wars():
    prev = {1: {'tier': 'war', 'deaths': 5000}, 2: {'tier': 'minor', 'deaths': 40, 'ucdpStart': '2001-01-01'},
            3: {'tier': 'minor', 'deaths': 40}, 4: {'tier': 'minor', 'deaths': 30, 'ucdpStart2': '2020-01-01'},
            5: {'tier': 'minor', 'deaths': 30}}
    now = {1: {'tier': 'war', 'deaths': 5000}, 2: {'tier': 'minor', 'deaths': 40, 'ucdpStart': '2001-01-01'},
           3: {'tier': 'minor', 'deaths': 41}, 4: {'tier': 'minor', 'deaths': 30, 'ucdpStart2': '2024-05-01'},
           5: {'tier': 'war', 'deaths': 30}, 6: {'tier': 'minor', 'deaths': 26}, 7: {'tier': None, 'deaths': 3}}
    assert refresh_ids(now, prev) == [1, 3, 4, 5, 6]


def test_control_jobs_wars_two_per_job():
    RI = {'Ukraine': {'iso3': 'UKR', 'regions': [['UA-09', 'Kharkiv']]}}
    C = [{'ucdp': 13243, 'id': 'ru-ua', 'name': 'Russia–Ukraine war', 'tier': 'war', 'countries': ['Ukraine', 'Russia'],
          'summary': 's', 'sides': [{'id': 'a', 'parties': [{'name': 'Russian Armed Forces'}]}, {'id': 'b', 'parties': [{'name': 'UAF'}]}]},
         {'ucdp': 9, 'id': 'm', 'name': 'M', 'tier': 'minor', 'countries': ['Ukraine'], 'summary': 's', 'sides': []},
         {'ucdp': 10, 'id': 'w2', 'name': 'W2', 'tier': 'war', 'countries': ['Ukraine'], 'summary': 's', 'sides': []},
         {'ucdp': 11, 'id': 'w3', 'name': 'W3', 'tier': 'war', 'countries': ['Ukraine'], 'summary': 's', 'sides': []}]
    J = control_jobs(C, RI)
    assert [j['job'] for j in J] == [1, 2]
    assert [c['id'] for c in J[0]['conflicts']] == ['ru-ua', 'w2']
    c = J[0]['conflicts'][0]
    assert c['sides'] == [{'id': 'a', 'parties': ['Russian Armed Forces']}, {'id': 'b', 'parties': ['UAF']}]
    assert c['regions'] == {'Ukraine': [['UA-09', 'Kharkiv']]}


def test_bundle_round_trip(tmp_path):
    src, dst = tmp_path / 'a', tmp_path / 'b'
    for d in ('helper_out', 'control_out'):
        (src / d).mkdir(parents=True)
    (src / 'helper_out' / '1.json').write_text('{"conflicts": [{"ucdp": 1}]}')
    (src / 'control_out' / '2.json').write_text('{"job": 2, "conflicts": []}')
    (src / 'overrides.json').write_text('{"1": {"name": "x"}}')
    (src / 'un_seats.json').write_text('{"doc": "A/80/547"}')
    S = bundle.pack(str(src))
    assert S['helper_out'] == {'1.json': {'conflicts': [{'ucdp': 1}]}}
    assert S['files']['overrides.json'] == {'1': {'name': 'x'}} and 'frozen_seed.json' not in S['files']
    dst.mkdir()
    bundle.unpack(S, str(dst))
    assert (dst / 'helper_out' / '1.json').exists() and (dst / 'control_out' / '2.json').exists()
    assert bundle.pack(str(dst)) == S


def test_helper_order_numeric_then_month_files():
    from pipelines.conflicts.build import helper_order
    P = ['h/2027-01-10.json', 'h/22.json', 'h/2027-02-1.json', 'h/3.json', 'h/2027-01-2.json']
    assert helper_order(P) == ['h/3.json', 'h/22.json', 'h/2027-01-2.json', 'h/2027-01-10.json', 'h/2027-02-1.json']


# ---- final review fixes ----
def test_control_layer_later_output_wins():
    from pipelines.conflicts.build import control_layer
    ov = control_layer({}, [{'ucdp': 1, 'control': 'OLD'}, {'ucdp': 1, 'control': 'NEW'}])
    assert ov['1']['control'] == 'NEW'
    assert control_layer({'1': {'control': 'ORCH'}}, [{'ucdp': 1, 'control': 'NEW'}])['1']['control'] == 'ORCH'


def test_active_conflict_without_helper_is_an_error_not_ended():
    prev = {'conflicts': [{'id': 'sudan-war', 'ucdp': 309, 'name': 'Sudan war'}], 'ended': []}
    with pytest.raises(ValueError, match='sudan-war'):
        merge(CANDS, [], {}, prev, '2026-12')


def test_seed_without_helper_is_an_error_but_dropped_seed_ends():
    prev = {'conflicts': [{'id': 'korea', 'ucdp': None, 'name': 'Korea'}], 'ended': []}
    with pytest.raises(ValueError, match='korea'):
        merge({}, [], {}, prev, '2026-12')
    D, _ = merge({}, [helper(ucdp=None, name='Korea', drop=True, dropReason='no basis')], {}, prev, '2026-12')
    assert D['ended'][0]['id'] == 'korea'


def test_jobs_name_their_output_file():
    RI = {}
    J = make_jobs({1: cand(1)}, [], RI, prefix='2027-01-')
    assert J[0]['out'] == '2027-01-1.json'
    assert make_jobs({1: cand(1)}, [], RI)[0]['out'] == '1.json'
    C = [{'ucdp': 10, 'id': 'w', 'name': 'W', 'tier': 'war', 'countries': ['Sudan'], 'summary': 's', 'sides': []}]
    assert control_jobs(C, RI, prefix='2027-01-')[0]['out'] == '2027-01-1.json'


def test_source_lists_must_be_http():
    d = ok()
    c0(d)['sources'] = ['javascript:alert(1)']
    assert any('sources' in e for e in validate(d, CN))
    d = ok()
    c0(d)['summarySrc'] = ['javascript:alert(1)']
    assert any('summarySrc' in e for e in validate(d, CN))
