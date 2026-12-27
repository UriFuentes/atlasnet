"""Coat of arms on direct country selection (ARMS in index.html): decode entrance, scale 0.65 (0.5 for China, India, Russia), 60% opacity.
Needs the local server: python -m http.server 8765 --directory site (preview 'atlas')."""
import math
import pathlib
import pytest
from playwright.sync_api import sync_playwright

URL = 'http://localhost:8765/index.html'
ARGS = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']
SHOTS = pathlib.Path(__file__).resolve().parent / 'shots'


@pytest.fixture(scope='module')
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(args=ARGS)
        yield b
        b.close()


@pytest.fixture(autouse=True)
def close_pages(request):
    """pages left open keep drawing their globe and slow the next ones down until they time out"""
    yield
    if 'browser' in request.fixturenames:
        for c in request.getfixturevalue('browser').contexts:
            c.close()


def boot(browser):
    ctx = browser.new_context(viewport={'width': 1440, 'height': 900})
    pg = ctx.new_page()
    pg.errors = []
    pg.on('pageerror', lambda e: pg.errors.append(str(e)))
    pg.goto(URL)
    pg.wait_for_function('document.querySelector("#boot")&&document.querySelector("#boot").classList.contains("gone")', timeout=90000)
    pg.wait_for_timeout(2800)
    pg.evaluate('()=>{__atlas.world.controls().autoRotate=false}')
    return pg


def select(pg, name):
    """a direct selection, as a click on the globe does"""
    pg.evaluate('n=>{const b=document.createElement("button");b.dataset.country=n;document.body.append(b);b.click();b.remove()}', name)


def shown(pg, name, timeout=30000):
    pg.wait_for_function('n=>__atlas.ARMS.vis&&__atlas.ARMS.cur===n&&__atlas.ARMS.mesh.visible', arg=name, timeout=timeout)


def state(pg):
    return pg.evaluate('()=>{const A=__atlas.ARMS;return {vis:A.vis,cur:A.cur,mesh:!!(A.mesh&&A.mesh.visible),t0:A.U.uT0.value,'
                       'out:A.U.uOut.value}}')


def test_select_shows_and_close_hides(browser):
    pg = boot(browser)
    select(pg, 'United States')
    shown(pg, 'United States')
    assert pg.evaluate('()=>__atlas.ARMS.U.uMap.value===__atlas.ARMS.tex.get("United States")')
    assert 'Wikimedia Commons' in pg.inner_text('#card .armscr')
    pg.click('#close')
    pg.wait_for_function('()=>!__atlas.ARMS.mesh.visible', timeout=15000)
    s = state(pg)
    assert not s['vis'] and not s['mesh']
    assert not pg.errors


def test_decode_renders(browser):
    pg = boot(browser)
    select(pg, 'United States')
    shown(pg, 'United States')
    SHOTS.mkdir(exist_ok=True)
    pg.wait_for_timeout(350)
    pg.screenshot(path=str(SHOTS / 'arms_decode_in.png'))
    pg.wait_for_timeout(1600)
    pg.screenshot(path=str(SHOTS / 'arms_decode_hold.png'))
    assert pg.query_selector('#armsdev') is None
    assert not pg.errors


def test_chosen_scale_and_opacity(browser):
    pg = boot(browser)
    width = 'n=>{const a=__atlas.ARMS.D[n];return [__atlas.ARMS.U.uW.value/(a.w*Math.PI/180*100*.45),__atlas.ARMS.U.uMin.value,__atlas.ARMS.U.uOp.value]}'
    for name, k in [('Brazil', .65), ('Russia', .5), ('China', .5), ('India', .5)]:
        select(pg, name)
        shown(pg, name)
        pg.wait_for_function('n=>__atlas.ARMS.U.uMap.value===__atlas.ARMS.tex.get(n)', arg=name, timeout=30000)
        r = pg.evaluate(width, name)
        assert math.isclose(r[0], k, rel_tol=1e-6) and math.isclose(r[1], 90 * k) and math.isclose(r[2], .6, rel_tol=1e-6), (name, r)


def test_story_and_group_hide(browser):
    pg = boot(browser)
    select(pg, 'France')
    shown(pg, 'France')
    pg.evaluate('()=>document.querySelector("#list .item[data-id]").click()')
    pg.wait_for_function('()=>!__atlas.ARMS.vis&&!__atlas.ARMS.mesh.visible', timeout=15000)  # 0.45 s fade, slow frames headless
    assert pg.evaluate('()=>!!__atlas.S.story')


def test_no_arms_shows_nothing(browser):
    pg = boot(browser)
    select(pg, 'Antarctica')
    pg.wait_for_timeout(1500)
    s = state(pg)
    assert not s['vis'] and not s['mesh'] and pg.query_selector('#card .armscr') is None


def test_antimeridian_centre(browser):
    pg = boot(browser)
    select(pg, 'Fiji')
    shown(pg, 'Fiji')
    lat, lng = pg.evaluate('()=>{const c=__atlas.ARMS.U.uC.value,g=__atlas.world.toGeoCoords({x:c.x*100,y:c.y*100,z:c.z*100});return [g.lat,g.lng]}')
    want = pg.evaluate('()=>__atlas.ARMS.D.Fiji.c')
    assert abs(lat - want[1]) < 1 and abs(((lng - want[0]) + 180) % 360 - 180) < 1


def test_rapid_reselect_ends_on_last(browser):
    pg = boot(browser)
    select(pg, 'Germany')
    pg.wait_for_timeout(100)
    select(pg, 'Japan')
    shown(pg, 'Japan')
    pg.wait_for_timeout(1500)
    s = state(pg)
    assert s['cur'] == 'Japan' and pg.evaluate('()=>__atlas.ARMS.U.uMap.value===__atlas.ARMS.tex.get("Japan")')


def test_tab_switch_keeps_without_replay(browser):
    pg = boot(browser)
    select(pg, 'Brazil')
    shown(pg, 'Brazil')
    t0 = state(pg)['t0']
    pg.click('#card .tab[data-tab=economy]')
    pg.wait_for_timeout(400)
    s = state(pg)
    assert s['mesh'] and s['t0'] == t0


def test_results_map_suspends(browser):
    pg = boot(browser)
    select(pg, 'United States')
    shown(pg, 'United States')
    pg.evaluate('()=>__atlas.ARMS.suspend(true)')
    assert not state(pg)['mesh'] and state(pg)['vis']
    pg.evaluate('()=>__atlas.ARMS.suspend(false)')
    assert state(pg)['mesh']


def test_tag_on_capital_and_emblem_on_centre(browser):
    pg = boot(browser)
    select(pg, 'United States')
    shown(pg, 'United States')
    pg.wait_for_function('()=>!__atlas.TAG.el', timeout=30000)  # the tag's digits have locked
    assert pg.inner_text('.tag .c') == '38.90°N 77.04°W'  # Washington, D.C.
    assert pg.inner_text('#card .coord') == '38.90°N 77.04°W'
    lat, lng = pg.evaluate('()=>{const c=__atlas.ARMS.U.uC.value,g=__atlas.world.toGeoCoords({x:c.x*100,y:c.y*100,z:c.z*100});return [g.lat,g.lng]}')
    assert abs(lat - 39.525) < .2 and abs(lng + 99.146) < .2  # main-landmass centre (Kansas)
    select(pg, 'Antarctica')  # no capital: the tag falls back to the centre
    pg.wait_for_function('()=>{const e=document.querySelector(".tag .n");return !!e&&e.textContent==="ANTARCTICA"}', timeout=15000)
    pg.wait_for_function('()=>!__atlas.TAG.el', timeout=30000)
    assert pg.inner_text('.tag .c') == '74.50°S 75.05°W'
