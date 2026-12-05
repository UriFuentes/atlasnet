import copy
from pipelines.economy.mil_merge import combine, merge, cell


def test_wb_wins_over_sipri():
    r = combine({2024: 5.0}, {2024: 6.0, 2023: 4.0}, [2023, 2024])
    assert r['v'] == [4.0, 5.0] and r['via'] == 'both' and r['src'] == 'SIPRI'


def test_all_missing_is_none():
    assert combine({}, {}, [2024]) is None


def test_sipri_unavailable_markers():
    assert cell('xxx') is None and cell('. .') is None and cell('') is None and cell(None) is None
    assert cell(12.5) == 12.5 and cell('3.25') == 3.25


def test_merge_leaves_other_fields():
    eco = {'years': [2016, 2025, 2028], 'countries': {
        'Turkey': {'iso3': 'TUR', 'region': 'Europe', 's': {'gdp': {'v': [1, 2], 'src': 'IMF'}}, 'rank': {'gdp': 3}}}}
    before = copy.deepcopy(eco)
    out = merge(eco, {'Turkey': {2025: 30.0}}, {'Turkey': {2025: 2.1}}, {}, {})
    t = out['countries']['Turkey']
    assert t['s']['gdp'] == before['countries']['Turkey']['s']['gdp'] and t['rank'] == {'gdp': 3} and t['region'] == 'Europe'
    assert t['s']['mil']['v'][-1] == 30.0 and len(t['s']['mil']['v']) == 10
    assert t['s']['milGdp']['v'][-1] == 2.1 and t['s']['mil']['via'] == 'World Bank'
