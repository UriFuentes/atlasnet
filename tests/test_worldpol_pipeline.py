"""World politics data: rules and invariants of pipelines/worldpol/build.py."""
import datetime
import importlib.util
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('wp_build', ROOT / 'pipelines/worldpol/build.py')
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)
OUT = B.build()[0]['countries']


def test_forms():
    f = lambda s: B.form_of('x', s, {})[0]
    assert f('Unitary semi-presidential republic under military junta (transition)') == 'transitional'
    assert f('Unitary presidential republic (de facto one-party; co-presidency since 2025)') == 'presidential'
    assert f('Self-governing British Overseas Territory under a constitutional monarchy') == 'territory'
    assert f('Unitary Islamic absolute monarchy') == 'ruling_mon'
    assert f(None) is None


def test_power_holder():
    assert {n: OUT[n]['who'] for n in ('United Kingdom', 'United States', 'Saudi Arabia', 'Russia', 'Switzerland')} == {
        'United Kingdom': 'hog', 'United States': 'hos', 'Saudi Arabia': 'hos', 'Russia': 'hos', 'Switzerland': 'none'}


def test_every_researched_fact_has_a_source():
    for n, r in OUT.items():
        for a, s in (('since', 'sinceSrc'), ('pos', 'posSrc')):
            assert (a in r) == (s in r), n
            if a in r: assert re.match(r'https?://', r[s]), n
        if 'since' in r: assert re.fullmatch(r'\d{4}(-\d\d(-\d\d)?)?', r['since']) and '1950' < r['since'] <= datetime.date.today().isoformat(), n


def test_built_file_is_current():
    assert json.load(open(ROOT / 'site/data/worldpol.json', encoding='utf-8'))['countries'] == OUT
