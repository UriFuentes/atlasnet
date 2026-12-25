"""Relations mode tests with made-up data. Needs the local server: python -m http.server 8765 --directory site.
GLOBE_GL=<globe.gl.min.js> serves globe.gl from a local copy where jsDelivr can't be reached."""
import json
import os
import pathlib
import pytest
from playwright.sync_api import sync_playwright
from test_calendar_ui import ARGS, FAKE_DB, NEWS, URL, day

SRC = 'https://example.org/a'


def m(n, status='member', y='2000-01-01', to=None):
    return {'n': n, 'status': status, 'from': y, 'to': to, 'note': None, 'src': SRC}


def group(i, name, members, **k):
    return {'id': i, 'set': 'western', 'name': name, 'full': name + ' full', 'colour': '#3d7dff', 'hub': None, 'founded': '2000', 'hq': '', 'purpose': '',
            'statusDefs': {}, 'members': members, 'psc': [], 'treaties': [], **k}


ALLY = {'updated': '2026-12-05', 'statusDefs': {}, 'territories': {'Greenland': 'Denmark', 'Faroe Islands': 'Denmark'}, 'groups': [
    group('one', 'Group One', [m('France'), m('Germany', y='2005-01-01'), m('Denmark'), m('Spain', to='2010-01-01')]),
    group('two', 'Group Two', [m('France'), m('Germany', 'observer')]),
    group('hub', 'Hub treaties', [m(n) for n in ('United States', 'Japan', 'Philippines', 'Australia')], hub='United States', treaties=[
        {'name': 'Japan Treaty', 'signed': '1960-01-19', 'partners': ['Japan'], 'src': SRC},
        {'name': 'Pact', 'signed': '1954', 'partners': ['Philippines', 'Australia'], 'src': SRC}])]}


def side(i, *states):
    return {'id': i, 'role': 'grey1', 'basis': None, 'basisSrc': None, 'parties': [{'name': n + ' army', 'n': n, 'kind': 'state', 'src': SRC} for n in states]}


def conf(i, countries, sides, backers=(), support=()):
    return {'id': i, 'name': 'War ' + i, 'type': 'interstate', 'tier': 'war', 'countries': countries, 'centre': [0, 0], 'start': {'date': '2020-01-01', 'label': '', 'src': SRC},
            'sides': sides, 'backers': [{'n': n, 'side': s, 'kind': 'troops', 'src': SRC} for n, s in backers],
            'support': [{'n': n, 'side': s, 'kind': 'arms', 'alleged': al, 'src': SRC} for n, s, al in support], 'casualties': [], 'control': {'method': 'none'}, 'sources': []}


CONF = {'updated': '2026-12-15', 'month': '2026-12', 'ended': [], 'conflicts': [
    conf('x', ['France', 'Germany', 'Italy', 'Austria'], [side('a', 'France'), side('b', 'Germany')], [('Poland', 'a'), ('Poland', 'a')], [('Spain', 'b', True)])]}
NAMES = ['France', 'Germany', 'Italy', 'Spain', 'Poland', 'Norway', 'Chad', 'Peru']
TRADE = {'updated': '2026-12-24', 'src': 'UN Comtrade', 'names': NAMES, 'r': {
    'France': {'y': 2025, 't': [100000, 200000], 'p': [[1, 10000, 50000], [2, 0, 1500], [3, 1000, 1], [4, 900, 1], [5, 800, 1], [6, 700, 0.4], [7, 1, 0]]},
    'Germany': {'y': 2023, 't': [300000, 300000], 'p': [[3, 3000, 3000]]}}}


def briefing(date, *countries):
    d = day(date)
    d['stories'][0]['countries'] = list(countries)
    return d


# the newest 7 load at boot, the rest (4 and 5 Dec, 20 Nov) only when the mode opens; no briefing on 6-16 Dec
DB = [briefing(f'2026-12-{d}', 'Brazil') for d in range(17, 24)] + [briefing('2026-12-05', 'France', 'Germany'), briefing('2026-12-04', 'France'), briefing('2026-11-20', 'Germany', 'France')]


@pytest.fixture(scope='module')
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(args=ARGS)
        yield b
        b.close()


def serve(pg, f, d):
    pg.route(f'**/data/{f}.json', lambda r: r.fulfill(body=json.dumps(d), content_type='application/json'))


def boot(browser, vp=(1440, 900), **ctx):
    c = browser.new_context(viewport={'width': vp[0], 'height': vp[1]}, **ctx)
    pg = c.new_page()
    if os.environ.get('GLOBE_GL'):
        pg.route('**/globe.gl.min.js', lambda r: r.fulfill(path=os.environ['GLOBE_GL'], content_type='application/javascript'))
        pg.route('**/fonts.g*/**', lambda r: r.abort())
    for f, d in (('alliances', ALLY), ('conflicts', CONF), ('trade', TRADE), ('news', {**NEWS, 'days': [DB[0]]})):
        serve(pg, f, d)
    pg.errors = []
    pg.on('pageerror', lambda e: pg.errors.append(str(e)))
    pg.add_init_script(f'({FAKE_DB})({json.dumps(DB)})')
    pg.goto(URL)
    pg.wait_for_function('window.__atlas&&__atlas.S.booted', timeout=90000)
    return pg


@pytest.fixture(scope='module')
def shared(browser):
    pg = boot(browser)
    yield pg
    assert pg.errors == []
    pg.context.close()


def loaded(pg):
    pg.wait_for_function('__atlas.rel.ready()&&__atlas.rel.REL.news==="ok"', timeout=30000)


@pytest.fixture
def page(shared):
    """Relations mode, nothing picked, everything loaded."""
    shared.evaluate('()=>{const s=document.querySelector("#mode");s.value="rel";s.dispatchEvent(new Event("change"));__atlas.rel.set(null,null)}')
    loaded(shared)
    return shared


def pair(pg, a, b):
    pg.evaluate('([a,b])=>__atlas.rel.set(a,b)', [a, b])
    return pg.inner_text('#card')


def kinds(pg, a, b):
    return pg.evaluate('([a,b])=>__atlas.rel.links(a,b).n', [a, b])


def test_links_are_the_same_both_ways(page):
    for a, b in (('France', 'Germany'), ('France', 'Italy'), ('Poland', 'Spain'), ('Greenland', 'France'), ('Japan', 'United States')):
        assert kinds(page, a, b) == kinds(page, b, a), (a, b)


def test_alliances(page):
    assert kinds(page, 'France', 'Germany')['ally'] == 2
    assert kinds(page, 'France', 'Spain')['ally'] == 0  # Spain left in 2010
    t = pair(page, 'France', 'Germany')
    assert 'both members since 2005' in t and 'Germany: observer since 2000' in t


def test_hub_groups_link_partners_only_through_a_common_treaty(page):
    assert kinds(page, 'Japan', 'United States')['ally'] == 1
    assert kinds(page, 'Japan', 'Philippines')['ally'] == 0
    assert kinds(page, 'Australia', 'Philippines')['ally'] == 1
    assert 'Japan Treaty, signed 19 Jan 1960' in pair(page, 'Japan', 'United States')


def test_territories_follow_their_sovereign_but_are_not_allied_with_it(page):
    assert kinds(page, 'Greenland', 'France')['ally'] == 1
    assert kinds(page, 'Greenland', 'Denmark')['ally'] == 0 and kinds(page, 'Greenland', 'Faroe Islands')['ally'] == 0
    assert 'Greenland is a territory of Denmark.' in pair(page, 'Greenland', 'Denmark')
    assert 'Greenland through Denmark' in pair(page, 'France', 'Greenland')
    page.evaluate('()=>__atlas.rel.set("France",null)')
    t = page.inner_text('#list')
    assert 'Denmark' in t and 'Greenland' not in t and '2 more countries and territories are shaded but not listed' in t


def test_trade_reports(page):
    t = pair(page, 'France', 'Germany')
    assert 'Reported by France' in t and '$50B' in t and '25.0% of its imports' in t and 'Germany is number 1 of its 7 trading partners.' in t
    assert 'No trade with France in its report.' in t
    assert '87% of its exports are reported without naming the partner' in t
    # a small partner: figures in the card, but not counted as a link
    t = pair(page, 'Chad', 'France')
    assert 'number 6 of its 7' in t and '$700M' in t and 'under $1M' in t and 'Chad: no trade report in UN Comtrade since 2022.' in t
    assert kinds(page, 'Chad', 'France')['trade'] == 0 and kinds(page, 'Norway', 'France')['trade'] == 1
    assert 'NO INFORMATION' in pair(page, 'Japan', 'Brazil').upper().split('CONFLICTS')[0]


def test_conflict_roles(page):
    rel = lambda a, b: page.evaluate('([a,b])=>__atlas.rel.links(a,b).conf.map(x=>x.rel)', [a, b])
    assert rel('France', 'Germany') == ['Opposite sides']
    assert rel('France', 'Poland') == ['Same side']
    assert rel('Germany', 'Spain') == ['Same side (alleged)'] and rel('France', 'Spain') == ['Opposite sides (alleged)']
    assert rel('France', 'Italy') == [None]
    assert rel('Italy', 'Austria') == []  # both only on the list of affected countries
    assert 'Italy: fighting on its territory' in pair(page, 'France', 'Italy')
    assert pair(page, 'France', 'Poland').count('backer (troops)') == 1


def test_older_briefings_are_loaded(page):
    assert kinds(page, 'France', 'Germany')['news'] == 2
    t = pair(page, 'France', 'Germany')
    assert t.index('Headline 2026-12-05') < t.index('Headline 2026-11-20')
    assert 'Briefings stored: 20 Nov 2026 to 23 Dec 2026, with 24 days missing.' in t


def test_ranked_list_and_shading(page):
    page.evaluate('()=>__atlas.rel.set("France",null)')
    assert page.evaluate('()=>document.querySelector("#list [data-rel]").dataset.rel') == 'Germany'
    assert '4 KINDS OF LINK' in page.inner_text('#list')
    assert page.evaluate('()=>["France","Germany","Italy","Brazil"].map(n=>__atlas.rel.REL.lv.get(n)??null)') == ['a', 4, 2, None]
    page.click('#list [data-rel="Germany"]')
    page.click('#list [data-rel="Italy"]')
    assert page.evaluate('()=>[__atlas.S.rel.b,__atlas.rel.REL.last,__atlas.ARC.list.length]') == ['Italy', 2, 1]  # two patches, one arc


def test_no_link_no_arc(page):
    t = pair(page, 'Brazil', 'Greenland')
    assert 'None of the 3 security groups' in t and 'No active conflict' in t and 'No stored story names both.' in t
    assert page.evaluate('()=>__atlas.ARC.list.length') == 0


def test_slots_swap_clear(page):
    page.fill('[data-relin=a]', 'fran')
    page.keyboard.press('Enter')
    page.fill('[data-relin=b]', 'deutsch')
    assert 'No match' in page.inner_text('#rell')
    page.fill('[data-relin=b]', 'german')
    page.click('#rell [data-relo="Germany"]')
    ab = lambda: page.evaluate('()=>[__atlas.S.rel.a,__atlas.S.rel.b]')
    assert ab() == ['France', 'Germany']
    page.click('#relswap')
    assert ab() == ['Germany', 'France'] and page.input_value('[data-relin=a]') == 'Germany'
    page.click('[data-relx=a]')
    assert ab() == ['France', None] and not page.evaluate('()=>__atlas.sideOn()')


def test_country_panel_over_a_pair_closes_back_to_it(page):
    pair(page, 'France', 'Germany')
    page.click('#card [data-country="Germany"]')
    assert page.inner_text('#sidehead') == 'COUNTRY'
    page.click('#close')
    assert page.inner_text('#sidehead') == 'RELATIONS' and page.evaluate('()=>__atlas.S.rel.b') == 'Germany'
    page.keyboard.press('Escape')
    assert page.evaluate('()=>[__atlas.S.rel.a,__atlas.S.rel.b,__atlas.sideOn()]') == ['France', None, False]


def test_leaving_and_coming_back(page):
    pair(page, 'France', 'Germany')
    page.select_option('#mode', 'news')
    assert page.evaluate('()=>[__atlas.sideOn(),document.body.classList.contains("rel"),!!document.querySelector("#relslots"),__atlas.ARC.list.length]') == [False, False, False, 0]
    page.select_option('#mode', 'rel')
    assert page.evaluate('()=>[__atlas.S.rel.a,__atlas.S.rel.b,document.querySelector("#sidehead").textContent]') == ['France', 'Germany', 'RELATIONS']


def test_card_links_open_story_conflict_and_group(page):
    pair(page, 'France', 'Germany')
    page.click('#card [data-conf-story^="2026-11-20"]')
    assert page.evaluate('()=>[__atlas.S.mode,__atlas.S.story.id]') == ['news', 's-2026-11-20']
    page.select_option('#mode', 'rel')
    page.click('#card [data-conf-go=x]')
    page.wait_for_function('__atlas.S.conf.sel==="x"')
    page.select_option('#mode', 'rel')
    page.click('#card [data-ally-g=one]')
    assert page.evaluate('()=>[__atlas.S.mode,__atlas.S.ally.sel]') == ['ally', 'one']


def test_button_in_the_country_panel(page):
    page.select_option('#mode', 'econ')
    page.evaluate('()=>__atlas.openCountry("Italy",true)')
    page.click('#card [data-relgo]')
    assert page.evaluate('()=>[__atlas.S.mode,__atlas.S.rel.a,__atlas.S.rel.b,__atlas.S.country]') == ['rel', 'Italy', None, None]
    page.evaluate('()=>__atlas.openCountry("Italy",true)')
    page.click('#card [data-relgo]')
    assert page.evaluate('()=>[__atlas.S.rel.a,__atlas.S.country,__atlas.sideOn()]') == ['Italy', None, False]


def test_header_search_and_globe_fill_the_slots(page):
    for n in ('France', 'Germany'):
        page.fill('#find', n)
        page.keyboard.press('Enter')
    assert page.evaluate('()=>[__atlas.S.rel.a,__atlas.S.rel.b]') == ['France', 'Germany']


def test_phone_and_saved_pair(browser):
    pg = boot(browser, (390, 844), has_touch=True, is_mobile=True)
    pg.select_option('#mode', 'rel')
    loaded(pg)
    assert pg.evaluate('()=>document.querySelector("#brief").classList.contains("up")')
    pg.evaluate('()=>__atlas.rel.pick("France")')
    pg.wait_for_timeout(500)
    pg.tap('#list [data-rel="Germany"]')
    assert pg.evaluate('()=>!document.querySelector("#brief").classList.contains("up")&&__atlas.sideOn()')
    assert pg.evaluate('()=>document.documentElement.scrollWidth<=innerWidth&&[...document.querySelectorAll(".ctrl>*")].every(e=>e.hidden||e.getBoundingClientRect().right<=innerWidth)')
    pg.reload()
    pg.wait_for_function('window.__atlas&&__atlas.S.booted', timeout=90000)
    assert pg.evaluate('()=>[__atlas.S.mode,__atlas.sideOn()]') == ['news', False]  # always starts on the news screen; the pair is kept
    pg.select_option('#mode', 'rel')
    loaded(pg)
    assert pg.evaluate('()=>[__atlas.S.rel.a,__atlas.S.rel.b]') == ['France', 'Germany']
    assert pg.errors == []
    pg.context.close()


def test_shipped_trade_file():
    root = pathlib.Path(__file__).resolve().parent.parent / 'site/data'
    d = json.loads((root / 'trade.json').read_text(encoding='utf-8'))
    on_map = {f['properties']['n'] for f in json.loads((root / 'countries.json').read_text(encoding='utf-8'))['features']}
    assert set(d['names']) | set(d['r']) <= on_map and len(d['r']) > 150
    for n, r in d['r'].items():
        ids = [q[0] for q in r['p']]
        assert 2022 <= r['y'] <= 2025 and len(ids) == len(set(ids)) and n not in [d['names'][i] for i in ids], n
        assert all(sum(q[i] for q in r['p']) <= t * 1.06 + 1 for i, t in ((1, r['t'][0]), (2, r['t'][1]))), n
