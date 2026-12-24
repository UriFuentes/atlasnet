"""World politics mode tests. Needs the local server: python -m http.server 8765 --directory site."""
import json
import pytest
from playwright.sync_api import sync_playwright

URL = 'http://localhost:8765/index.html'
ARGS = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']
SRC = 'https://example.org/a'
POL = {'updated': '2026-12-03', 'countries': {
    n: {'country': n, 'system': 's', 'leaders': {'headOfState': {'title': 'President', 'name': a}, 'headOfGovernment': {'title': 'Prime Minister', 'name': b}},
        'ruling': 'r', 'chambers': [{'name': 'House', 'type': 'lower', 'total': 10, 'majority': 6, 'parties': [
            {'name': 'Alpha', 'short': 'A', 'seats': 6, 'position': 'centre-right', 'side': 'gov'},
            {'name': 'Beta', 'short': 'B', 'seats': 4, 'position': 'left', 'side': 'gov'}]}], 'cabinet': [], 'elections': {}, 'sources': []}
    for n, a, b in [('Germany', 'S1', 'G1'), ('France', 'S2', 'G2'), ('Spain', 'S3', 'New Person'), ('Switzerland', 'S4', 'G4'), ('Italy', 'S5', 'G5')]}}


def row(name, who='hog', **k):
    return {'form': 'parl_rep', 'rating': 3, 'who': who, 'basis': 'vdem', 'name': name, 'title': 'T', **k}


WP = {'updated': '2026-12-03', 'rating': {'version': 'v16', 'year': 2025, 'source': SRC, 'doi': SRC}, 'countries': {
    'Germany': row('G1', since='2025-05-06', sinceSrc=SRC, party='A', pos='centre-right', posSrc=SRC),
    'France': row('S2', 'hos', form='semi', since='2000', sinceSrc=SRC, party='C', pos='big-tent', posSrc=SRC),
    'Spain': row('Old Person', since='2018-06-02', sinceSrc=SRC, party='X', pos='centre-left', posSrc=SRC),
    'Switzerland': {'form': 'council', 'rating': 3, 'who': 'none', 'basis': 'manual', 'whoNote': 'Collective executive'},
    'Italy': row('G5', rating=None)}}


def serve(pg, f, d):
    pg.route(f'**/data/{f}.json', lambda r: r.fulfill(body=json.dumps(d), content_type='application/json'))


@pytest.fixture(scope='module')
def page():
    with sync_playwright() as p:
        b = p.chromium.launch(args=ARGS)
        pg = b.new_context(viewport={'width': 1440, 'height': 900}).new_page()
        pg.errors = []
        pg.on('pageerror', lambda e: pg.errors.append(str(e)))
        for f, d in (('worldpol', WP), ('politics', POL)):
            serve(pg, f, d)
        pg.goto(URL)
        pg.wait_for_function('document.querySelector("#boot").classList.contains("gone")', timeout=90000)
        pg.select_option('#mode', 'wp')
        pg.wait_for_function('__atlas.wp.loaded()', timeout=30000)
        yield pg
        assert pg.errors == []
        b.close()


def keys(pg, view, rate='form'):
    pg.evaluate('([v,r])=>__atlas.wp.setView(v,r)', [view, rate])
    return pg.evaluate('()=>Object.fromEntries(["Germany","France","Spain","Switzerland","Italy"].map(n=>[n,__atlas.wp.key(n)]))')


def test_alignment(page):
    assert keys(page, 'align') == {'Germany': 'centre-right', 'France': 'grey', 'Spain': None, 'Switzerland': None, 'Italy': None}


def test_years(page):
    k = keys(page, 'years')
    assert k['France'] == 4 and k['Spain'] is None and k['Switzerland'] is None and k['Italy'] is None
    assert 25 < page.evaluate('()=>__atlas.wp.years(__atlas.wp.row("France"))')


def test_form_and_rating(page):
    assert keys(page, 'gov')['Switzerland'] == 'council'
    k = keys(page, 'gov', 'rating')
    assert k['Germany'] == 3 and k['Italy'] is None
    assert 'V-Dem' in page.inner_text('#legend')


def test_changed_leader_drops_researched_facts(page):
    r = page.evaluate('()=>__atlas.wp.row("Spain")')
    assert r['name'] == 'New Person' and 'since' not in r and 'pos' not in r and 'party' not in r


def test_tooltip_lists_partners(page):
    keys(page, 'align')
    t = page.evaluate('()=>__atlas.wp.tipHTML("Germany")')
    assert 'G1' in t and 'Centre-right' in t and 'Governing parties' in t
    assert 'No information' in page.evaluate('()=>__atlas.wp.tipHTML("Italy")')


def test_years_list_longest_first(page):
    keys(page, 'years')
    assert page.evaluate('()=>[...document.querySelectorAll("#list [data-country]")].map(b=>b.dataset.country)') == ['France', 'Germany']


def test_panel_and_leaving(page):
    page.evaluate('()=>__atlas.openCountry("Germany",false)')
    t = page.inner_text('#card')
    assert 'since 2025-05-06' in t and 'V-Dem rating, 2025' in t
    page.select_option('#mode', 'news')
    assert page.evaluate('()=>document.querySelector("#wpv").hidden&&!document.body.classList.contains("wp")&&__atlas.S.ctab==="news"')
