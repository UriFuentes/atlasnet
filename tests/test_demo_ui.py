"""Demographics mode, with the shipped data. Needs the local server: python -m http.server 8765 --directory site.
   Run -k desktop and -k phone as separate processes if memory is short."""
import pytest
from playwright.sync_api import sync_playwright

URL = 'http://localhost:8765/index.html'
ARGS = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']
SETTLED = '()=>{const d=__atlas.demo;return !d._q.raf&&__atlas.S.countries.every(f=>d.shown(f.properties.n)===(d.cls(f.properties.n)??-1))}'


def open_page(b, **kw):
    pg = b.new_context(**kw).new_page()
    pg.errors = []
    pg.on('pageerror', lambda e: pg.errors.append(str(e)))
    pg.goto(URL)
    pg.wait_for_function('document.querySelector("#boot").classList.contains("gone")', timeout=90000)
    pg.select_option('#mode', 'demo')
    pg.wait_for_function('__atlas.demo.loaded()', timeout=30000)
    return pg


@pytest.fixture(scope='module')
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(args=ARGS)
        yield b
        b.close()


@pytest.fixture(scope='module')
def desktop(browser):
    pg = open_page(browser, viewport={'width': 1440, 'height': 900})
    yield pg
    assert pg.errors == []


@pytest.fixture(scope='module')
def phone(browser):
    pg = open_page(browser, viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True)
    yield pg
    assert pg.errors == []


def reset(pg, ind='age', year=2026):
    pg.evaluate('([k,y])=>{__atlas.closeSide();if(__atlas.S.mode!=="demo")__atlas.setMode("demo");__atlas.demo.set(k);__atlas.demo.setYear(y)}', [ind, year])
    pg.wait_for_function(SETTLED, timeout=60000)


def rows(pg, n=3):
    return pg.evaluate('n=>[...document.querySelectorAll("#list button.dr")].slice(0,n).map(e=>[e.dataset.country,e.children[1].textContent,e.lastElementChild.textContent])', n)


def test_desktop_list_legend_and_labels(desktop):
    pg = desktop
    reset(pg)
    assert pg.locator('#demoi').is_visible() and pg.locator('#day').is_hidden()
    assert rows(pg, 4)[3] == ['Japan', '4', '50.2']
    assert pg.locator('#list div.dr').count() == 7 and 'World' in pg.locator('#list div.dr').first.inner_text()
    assert pg.locator('.dmk div').count() == 8 and pg.locator('.dmk .rl').count() == 0
    assert pg.locator('#legend .dmy').inner_text().split() == ['2026', 'projection']
    pg.evaluate('__atlas.demo.setYear(2023)')
    assert pg.locator('#legend .dmy').inner_text().split() == ['2023', 'estimate']
    assert '2023 · UN ESTIMATE' in pg.locator('#demolh').inner_text()
    pg.evaluate('__atlas.demo.setYear(2024)')
    assert pg.locator('#legend input').get_attribute('aria-valuetext') == '2024, UN projection'


def test_desktop_fertility_splits_at_replacement(desktop):
    pg = desktop
    reset(pg, 'fert')
    assert pg.locator('.dmk .rl em').inner_text() == '2.1'
    K = pg.evaluate('()=>{const d=__atlas.demo;return Object.values(d.data().countries).length&&__atlas.S.countries.map(f=>[d.val("fert",f.properties.n,2026),d.cls(f.properties.n)]).filter(r=>r[0]!=null)}')
    assert len(K) == 228 and all((v >= 2.1) == (c >= 3) for v, c in K)


def test_desktop_urban_stops_at_2050_and_the_year_comes_back(desktop):
    pg = desktop
    reset(pg, 'age', 2080)
    pg.select_option('#demoi', 'urb')
    assert pg.locator('#legend input').get_attribute('max') == '2050'
    assert pg.locator('#legend .dmy b').inner_text() == '2050'
    assert 'stop at 2050' in pg.locator('#legend').inner_text()
    assert pg.evaluate('__atlas.demo.val("urb","Japan",2051)') is None
    pg.select_option('#demoi', 'pop')
    assert pg.locator('#legend .dmy b').inner_text() == '2080'
    assert pg.evaluate('localStorage.getItem("atlas-demo")') == 'pop'


def test_desktop_a_year_repaints_only_what_changes_class(desktop):
    pg = desktop
    reset(pg, 'age', 2026)
    pg.evaluate('()=>{const s=__atlas.demo._q.stats;s.full=s.patches=0}')
    want = pg.evaluate('()=>{const d=__atlas.demo,c=()=>Object.fromEntries(__atlas.S.countries.map(f=>[f.properties.n,d.cls(f.properties.n)])),a=c();d.setYear(2027);const b=c();return Object.keys(a).filter(n=>a[n]!==b[n]).sort()}')
    pg.wait_for_function(SETTLED, timeout=60000)
    st = pg.evaluate('__atlas.demo._q.stats')
    assert sorted(st['last']) == want and 0 < len(want) < 40
    assert st['full'] == 0 and len(want) <= st['patches'] <= len(want) + 6
    # a long jump is spread over frames too, and ends in the same state as a full repaint
    pg.evaluate('__atlas.demo.setYear(1960)')
    pg.wait_for_function(SETTLED, timeout=60000)
    a = pg.evaluate('()=>{const c=__atlas.MAP.cv,x=__atlas.MAP.ctx,o=[];for(const f of __atlas.S.countries){const [l,a]=f.properties.c,p=x.getImageData(Math.round((l+180)/360*c.width),Math.round((90-a)/180*c.height),1,1).data;o.push([...p].join())}return o}')
    pg.evaluate('()=>{__atlas.demo._setData(__atlas.demo.data())}')
    pg.wait_for_function('__atlas.demo._q.stats.full>0')
    pg.wait_for_timeout(800)
    b = pg.evaluate('()=>{const c=__atlas.MAP.cv,x=__atlas.MAP.ctx,o=[];for(const f of __atlas.S.countries){const [l,a]=f.properties.c,p=x.getImageData(Math.round((l+180)/360*c.width),Math.round((90-a)/180*c.height),1,1).data;o.push([...p].join())}return o}')
    far = [i for i, (p, q) in enumerate(zip(a, b)) if max(abs(int(u) - int(v)) for u, v in zip(p.split(','), q.split(','))) > 60]
    assert len(far) <= 3, far  # antialiased outlines may differ by a hair where a patch edge crosses them


def test_desktop_no_information_is_dark_and_never_a_class(desktop):
    pg = desktop
    reset(pg)
    assert pg.evaluate('["Antarctica","Åland","Norfolk Island"].map(n=>[__atlas.demo.val("pop",n,2026),__atlas.demo.shown(n)])') == [[None, -1]] * 3
    assert 'No information' in pg.evaluate('__atlas.demo.tip("Antarctica")')
    assert '#4 of 228' in pg.evaluate('__atlas.demo.tip("Japan")')


def test_desktop_play_and_stop(desktop):
    pg = desktop
    reset(pg, 'pop', 2090)
    pg.click('#demoPlay')
    assert pg.locator('#demoPlay').get_attribute('aria-label') == 'Pause the timeline'
    pg.wait_for_function('__atlas.demo.y()>2091', timeout=30000)
    pg.wait_for_function('!__atlas.S.demo.playing&&__atlas.demo.y()===2100', timeout=60000)
    assert pg.locator('#demoPlay').inner_text() == '▶'
    pg.click('#demoPlay')  # from the end it starts over
    pg.wait_for_function('__atlas.demo.y()<1990', timeout=30000)
    pg.locator('#list button.dr').first.dispatch_event('pointerdown')  # reaching for a row stops it
    assert pg.evaluate('__atlas.S.demo.playing') is None
    pg.click('#demoPlay')
    pg.select_option('#mode', 'news')
    assert pg.evaluate('__atlas.S.demo.playing') is None and pg.locator('#demoi').is_hidden()


def test_desktop_slider_by_keyboard(desktop):
    pg = desktop
    reset(pg, 'age', 2030)
    pg.focus('#legend input')
    pg.keyboard.press('ArrowRight')
    pg.wait_for_function('__atlas.demo.y()===2031')
    pg.keyboard.press('Home')
    pg.wait_for_function('__atlas.demo.y()===1950')
    assert pg.locator('#legend .dmy').inner_text().split() == ['1950', 'estimate']


def test_desktop_hover(desktop):
    pg = desktop
    reset(pg)
    pg.evaluate('()=>{__atlas.world.controls().autoRotate=false;__atlas.world.pointOfView({lat:25,lng:15,altitude:2},0)}')
    pg.wait_for_timeout(1500)
    x, y = pg.evaluate('()=>{const p=__atlas.world.getScreenCoords(27,17,0),r=document.querySelector("#globe").getBoundingClientRect();return [p.x+r.left,p.y+r.top]}')
    pg.mouse.move(x - 5, y)
    pg.wait_for_timeout(300)
    pg.mouse.move(x, y)
    pg.wait_for_function('!document.querySelector("#eltip").hidden', timeout=30000)
    t = pg.locator('#eltip').inner_text()
    assert 'Libya' in t and 'Median age · 2026 · UN projection' in t and 'of 228' in t


def tab(pg, n):
    pg.evaluate('n=>__atlas.openCountry(n,false)', n)
    pg.wait_for_selector('#card .tab')
    return pg.locator('#card').inner_text()


def check_tab(pg):
    reset(pg, 'age', 2060)
    t = tab(pg, 'Japan')
    assert pg.evaluate('__atlas.S.ctab') == 'demographics'
    assert '2009' in t and 'CC BY 3.0 IGO' in t and 'medium variant' in t
    assert pg.locator('.demotab .lc').count() == 4 and pg.locator('.demotab .lc circle').count() == 0
    assert '2060 53.1' in t and '2050 96.0%' in t
    x = float(pg.locator('.demotab .ym').first.get_attribute('x1'))
    pg.evaluate('__atlas.demo.setYear(1950)')
    assert pg.locator('.demotab .ym').first.get_attribute('x1') == '44' and x > 200
    assert '1950' in pg.locator('.demotab [data-dch=age] .chh span').inner_text()
    # the marker drawn with the chart and the one moved by the timeline agree
    pg.evaluate('__atlas.demo.setYear(2060)')
    assert abs(float(pg.locator('.demotab .ym').first.get_attribute('x1')) - x) < .01
    assert 'still growing' in tab(pg, 'Niger')
    t = tab(pg, 'Åland')
    assert 'NO INFORMATION' in t.upper() and pg.locator('.demotab').count() == 0
    assert 'metropolitan France' in tab(pg, 'France')


def check_tabs_fit(pg):
    """no tab is cut off, also with one more tab"""
    tab(pg, 'Japan')
    js = '()=>{const T=[...document.querySelectorAll("#card .tab")],r=document.querySelector("#card .tabs").getBoundingClientRect();return [T.length,T.every(t=>t.scrollWidth<=t.clientWidth+1&&t.getBoundingClientRect().right<=r.right+1),new Set(T.map(t=>Math.round(t.getBoundingClientRect().top))).size]}'
    n, ok, lines = pg.evaluate(js)
    assert n >= 9 and ok and lines <= 3
    pg.evaluate('()=>{const b=document.querySelector("#card .tab").cloneNode();b.textContent="UN votes";document.querySelector("#card .tabs").append(b)}')
    _, ok, lines = pg.evaluate(js)
    assert ok and lines <= 3


def test_desktop_country_tab(desktop):
    check_tab(desktop)
    check_tabs_fit(desktop)


def test_desktop_chart_click_moves_the_year(desktop):
    pg = desktop
    reset(pg)
    tab(pg, 'Japan')
    pg.locator('.demotab .lc').first.scroll_into_view_if_needed()
    bb = pg.locator('.demotab .lc').first.bounding_box()
    pg.mouse.click(bb['x'] + bb['width'] * (44 + 133) / 320, bb['y'] + bb['height'] / 2)
    assert abs(pg.evaluate('__atlas.S.demo.year') - 2025) <= 1


def test_desktop_other_modes_keep_their_charts(desktop):
    pg = desktop
    reset(pg)
    pg.select_option('#mode', 'econ')
    pg.wait_for_function('document.querySelectorAll("#list .er").length>50', timeout=30000)
    tab(pg, 'Japan')
    pg.wait_for_selector('#card .lc circle')
    assert 'FORECAST' in pg.locator('#card .lc').first.inner_html() and pg.locator('#card .ym').count() == 0
    pg.evaluate('__atlas.closeSide()')


def test_phone_legend_list_and_tab(phone):
    pg = phone
    reset(pg)
    L = pg.locator('#legend').bounding_box()
    assert L['x'] >= 8 and L['x'] + L['width'] <= 382 and pg.locator('#demoPlay').is_visible()
    assert pg.evaluate('document.documentElement.scrollWidth<=innerWidth')
    for s in ('#mode', '#demoi', '#gear'):
        b = pg.locator(s).bounding_box()
        assert b['x'] >= 0 and b['x'] + b['width'] <= 390
    pg.evaluate('__atlas.demo.setYear(1950)')
    pg.click('#briefhead')
    pg.wait_for_timeout(700)
    assert '1950 · UN ESTIMATE' in pg.locator('#demolh').inner_text() and rows(pg, 1)[0][2] == pg.evaluate('__atlas.demo.val("age",document.querySelector("#list button.dr").dataset.country,1950).toFixed(1)')
    assert pg.locator('#legend').is_hidden()
    assert pg.locator('#list button.dr').first.is_visible()
    pg.click('#briefhead')
    check_tab(pg)
    check_tabs_fit(pg)
    assert pg.locator('#legend').is_hidden()
    assert pg.locator('.demotab input').is_visible()
