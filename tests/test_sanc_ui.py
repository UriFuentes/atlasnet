"""Sanctions mode tests with made-up data. Needs the local server: python -m http.server 8765 --directory site (GLOBE_GL: see conftest.py)."""
import json
import pathlib
import pytest
from playwright.sync_api import sync_playwright

URL = 'http://localhost:8765/index.html'
ARGS = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']


def row(by, n, a, b=None, **k):
    return {'id': f'{by}-{n}-{a}', 'by': by, 'n': n, 'title': f'{n} programme', 'from': a, 'to': b, 'measures': ['assets', 'arms'], 'legal': 'Act 1', 'note': None,
            'src': 'https://s', 'endSrc': 'https://e' if b else None, **k}


FIX = {'asOf': '2026-12-24', 'gaps': {'eu': 'One gap.'}, 'senders': [
    {'id': 'un', 'short': 'UN', 'name': 'United Nations', 'full': 'Council', 'country': None, 'colour': '#4aa8ff', 'seat': {'city': 'New York', 'll': [-73.97, 40.75]}, 'purpose': 'P.', 'purposeSrc': 'https://p', 'listUrl': 'https://l'},
    {'id': 'eu', 'short': 'EU', 'name': 'European Union', 'full': 'Council', 'country': None, 'colour': '#ffcf3d', 'seat': {'city': 'Brussels', 'll': [4.38, 50.84]}, 'purpose': 'P.', 'purposeSrc': 'https://p', 'listUrl': 'https://l'},
    {'id': 'us', 'short': 'US', 'name': 'US Treasury', 'full': 'OFAC', 'country': 'United States', 'colour': '#ff5fa2', 'seat': {'city': 'Washington', 'll': [-77.03, 38.9]}, 'purpose': 'P.', 'purposeSrc': 'https://p', 'listUrl': 'https://l'}],
    'regimes': [row('un', 'Iran', '2006-12-23', '2016-01-16'), row('un', 'Iran', '2025-09-28', note='Disputed.'), row('un', 'North Korea', '2006-10-14'),
                row('eu', 'Iran', '2007'), row('eu', 'Belarus', '2004-09-24'), row('us', 'Iran', '1979-11-14'), row('us', 'Cuba', '1963-07-08', measures=['embargo']),
                row('us', 'Russia', '2014-03-06'), row('un', 'South Africa', '1977-11-04', '1994-05-25')],
    'themes': [{'by': 'us', 'name': 'Terrorism', 'from': '2001', 'note': 'Listed.', 'src': 'https://t'}]}


@pytest.fixture(scope='module')
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(args=ARGS)
        yield b
        b.close()


def boot(browser, vp=None, data=FIX, status=200):
    ctx = browser.new_context(viewport=vp or {'width': 1440, 'height': 900})
    pg = ctx.new_page()
    pg.route('**/data/sanctions.json', lambda r: r.fulfill(status=status, body=json.dumps(data), content_type='application/json'))
    pg.errors = []
    pg.on('pageerror', lambda e: pg.errors.append(str(e)))
    pg.goto(URL)
    pg.wait_for_function('window.__atlas&&__atlas.S.booted', timeout=90000)
    pg.select_option('#mode', 'sanc')
    pg.wait_for_function('__atlas.sanc.loaded()')
    return pg


@pytest.fixture(scope='module')
def shared(browser):
    pg = boot(browser)
    yield pg
    assert pg.errors == [], pg.errors
    pg.context.close()


@pytest.fixture
def page(shared):
    shared.evaluate('''()=>{const A=__atlas;A.closeSide();if(document.querySelector("#mode").value!=="sanc"){const m=document.querySelector("#mode");m.value="sanc";m.dispatchEvent(new Event("change"))}
      A.S.sanc.shown=new Set(["un","eu","us"]);A.sanc.setYear(2026)}''')
    shared.evaluate('d=>__atlas.sanc._setData(d)', FIX)
    return shared


def arcs(pg):
    return sorted(pg.evaluate('__atlas.ARC.list.map(a=>a.lbl)'))


def test_state_by_year(page):
    st = lambda n, y: page.evaluate('([n,y])=>__atlas.sanc.state(n,y)', [n, y])
    assert st('Iran', 2026) == ['un', 'eu', 'us']
    assert st('Iran', 2020) == ['eu', 'us']
    assert st('Iran', 1990) == ['us']
    assert st('South Africa', 1993) == ['un'] and st('South Africa', 1994) == []
    assert st('France', 2026) == []


def test_territories_do_not_inherit(page):
    assert page.evaluate('__atlas.sanc.state("Puerto Rico",2026)') == []


def test_list_and_legend(page):
    assert page.eval_on_selector_all('#list .grp small', 'a=>a.map(e=>e.textContent)') == ['2', '2', '3']
    assert page.eval_on_selector_all('#list .sctry', 'a=>a.map(e=>e.dataset.country)') == ['Iran', 'Belarus', 'Cuba', 'North Korea', 'Russia']
    assert page.inner_text('#briefhead').startswith('SANCTIONS')
    assert page.get_attribute('#sancYear', 'min') == '1990'


def test_arcs_from_seats(page):
    assert arcs(page) == ['EU → Belarus', 'EU → Iran', 'UN → Iran', 'UN → North Korea', 'US → Cuba', 'US → Iran', 'US → Russia']
    a = page.evaluate('__atlas.ARC.list.find(a=>a.lbl==="EU → Iran")')
    assert (round(a['startLat']), round(a['startLng'])) == (51, 4)


def test_toggle_hides_list(page):
    page.click('[data-sanc-t="us"]')
    assert page.evaluate('__atlas.sanc.state("Cuba",2026)') == []
    assert not any(x.startswith('US') for x in arcs(page))
    assert json.loads(page.evaluate('localStorage.getItem("atlas-sanc")')) == ['un', 'eu']


def test_country_selection_filters_arcs(page):
    page.evaluate('__atlas.openCountry("Iran",false)')
    assert arcs(page) == ['EU → Iran', 'UN → Iran', 'US → Iran']
    t = page.inner_text('.sanctab')
    assert t.count('Iran programme') == 4 and 'ENDED' in t and 'since\n28 SEP 2025' in t and 'Disputed.' in t
    page.evaluate('__atlas.closeSide()')
    assert len(arcs(page)) == 7


def test_country_without_programme(page):
    page.evaluate('__atlas.openCountry("France",false)')
    assert 'No UN, EU or US country programme.' in page.inner_text('.sanctab')
    assert arcs(page) == []


def test_sender_dashboard(page):
    page.click('[data-sanc-g="us"]')
    t = page.inner_text('#card')
    assert 'US Treasury' in t and 'Terrorism' in t and 'Broad trade embargo' in t
    assert arcs(page) == ['US → Cuba', 'US → Iran', 'US → Russia']
    page.click('#card .lnk[data-country="Cuba"]')
    assert page.evaluate('__atlas.S.country') == 'Cuba' and arcs(page) == ['US → Cuba']


def test_sender_link_from_country_tab(page):
    page.evaluate('__atlas.openCountry("United States",false)')
    page.click('#card [data-sanc-g="us"]')
    assert page.evaluate('__atlas.S.sanc.sel') == 'us'


def test_year_step_patches_only_changes(page):
    page.evaluate('__atlas.sanc.setYear(2024)')
    full = page.evaluate('__atlas.sanc._stats.full')
    page.evaluate('__atlas.sanc.setYear(2025)')
    assert page.evaluate('__atlas.sanc._stats.last') == ['Iran']
    assert page.evaluate('__atlas.sanc._stats.full') == full
    assert page.inner_text('#sancYr') == '2025'


def test_play_runs_to_now(page):
    page.evaluate('__atlas.sanc.setYear(2022)')
    page.click('#sancPlay')
    page.wait_for_function('__atlas.S.sanc.year===new Date().getFullYear()&&!__atlas.S.sanc.playing', timeout=20000)


def test_leaving_the_mode(page):
    page.click('[data-sanc-g="un"]')
    page.select_option('#mode', 'ally')
    assert page.evaluate('[__atlas.S.sanc.sel,document.body.className.includes("sanc"),document.querySelector("#side").classList.contains("open")]') == [None, False, False]
    page.select_option('#mode', 'news')
    assert page.evaluate('__atlas.S.ctab') == 'news'
    page.select_option('#mode', 'sanc')
    assert len(arcs(page)) == 7


def test_missing_file_says_no_information(browser):
    pg = boot(browser, status=404)
    assert 'no information' in pg.inner_text('#list').lower() and arcs(pg) == []
    pg.evaluate('__atlas.openCountry("Iran",false)')
    assert 'no information' in pg.inner_text('#card').lower()
    assert pg.errors == []
    pg.context.close()


def test_phone_layout(browser):
    pg = boot(browser, vp={'width': 390, 'height': 844})
    assert pg.is_visible('#sancYear')
    pg.evaluate('__atlas.openCountry("Iran",false)')
    pg.wait_for_timeout(500)
    assert pg.evaluate('document.documentElement.scrollWidth<=innerWidth')
    over = pg.evaluate('''(()=>{const r=document.querySelector("#card .tabs").getBoundingClientRect().right;
      return [...document.querySelectorAll("#card .tab")].filter(b=>{const g=document.createRange();g.selectNodeContents(b);const t=g.getBoundingClientRect(),q=b.getBoundingClientRect();return t.right>q.right+1||t.right>r+1}).map(b=>b.textContent)})()''')
    assert over == [], over
    assert pg.errors == []
    pg.context.close()


def test_hover_arcs_are_handed_over_when_the_year_rests(page):
    page.evaluate('__atlas.sanc.setYear(1995)')
    assert page.evaluate('__atlas.world.arcsData().length') == 0
    page.wait_for_function('__atlas.sanc.arcs().length>0&&__atlas.world.arcsData().length===__atlas.sanc.arcs().length', timeout=8000)


def test_shipped_data_draws_every_programme(browser):
    data = json.loads((pathlib.Path(__file__).resolve().parents[1] / 'site/data/sanctions.json').read_text(encoding='utf-8'))
    pg = boot(browser, data=data)
    now = {(r['by'], r['n']) for r in data['regimes'] if not r['to']}
    assert len(pg.evaluate('__atlas.sanc.arcs()')) == len(now)
    for n in ('Russia', 'Syria', 'Ukraine'):
        pg.evaluate(f'__atlas.openCountry("{n}",true);document.querySelector(\'#card [data-tab="sanctions"]\')?.click()')
        t = pg.inner_text('#card')
        assert all(r['title'] in t for r in data['regimes'] if r['n'] == n and not r['to']), n
        assert 'undefined' not in t and 'null' not in t
    assert pg.errors == [], pg.errors
    pg.context.close()


def test_switching_with_the_other_arc_modes(browser):
    pg = boot(browser)
    pg.evaluate('__atlas.sanc.open("us")')
    for m, cls in (('res', 'res'), ('sanc', 'sanc'), ('ally', 'ally'), ('sanc', 'sanc'), ('trade', 'trade'), ('rel', 'rel'), ('sanc', 'sanc')):
        pg.select_option('#mode', m)
        pg.wait_for_function(f'document.body.classList.contains("{cls}")')
        pg.wait_for_timeout(600)
        assert pg.evaluate('__atlas.S.sanc.sel') is None
        a = pg.evaluate('__atlas.world.arcsData().map(a=>!!a.sanc)')
        assert all(a) and len(a) == pg.evaluate('__atlas.sanc.arcs().length') if m == 'sanc' else not any(a), (m, a[:5])
    pg.evaluate('__atlas.openCountry("Iran",true)')
    tabs = pg.eval_on_selector_all('#card [data-tab]', 'e=>e.map(x=>[x.dataset.tab,x.scrollWidth<=x.clientWidth+1])')
    assert len(tabs) >= 10 and all(ok for _, ok in tabs), tabs
    assert pg.errors == [], pg.errors
    pg.context.close()
