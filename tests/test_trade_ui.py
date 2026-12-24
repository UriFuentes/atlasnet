"""Trade routes mode tests, with the shipped data and made-up news. Needs the local server: python -m http.server 8765 --directory site.
GLOBE_GL=<globe.gl.min.js> serves globe.gl from a file where jsDelivr is blocked. `-k desktop` and `-k phone` can run as separate processes."""
import json
import os
import pytest
from playwright.sync_api import sync_playwright

URL = 'http://localhost:8765/index.html'
ARGS = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']
story = lambda i, h, **k: {'id': i, 'cat': 'trade', 'level': 2, 'place': 'Muscat, Oman', 'lat': 23.6, 'lng': 58.4, 'countries': ['Oman'], 'headline': h,
                           'summary': 's', 'why': 'w', 'sources': [], 'space': False, 'thread': [], **k}
NEWS = {'updated': '2026-12-23T20:00:00-04:00', 'note': '', 'days': [
    {'date': '2026-12-23', 'stories': [story('a', 'Tankers wait near the Strait of Hormuz'), story('b', 'Suezmax orders rise'),
                                       story('c', 'Ministers meet', summary='They call for safe passage through Bab al-Mandab.')]},
    {'date': '2026-12-10', 'stories': [story('d', 'Panama Canal draft limits')]}]}


def boot(p, **ctx):
    b = p.chromium.launch(args=ARGS)
    pg = b.new_context(**ctx).new_page()
    if os.environ.get('GLOBE_GL'):
        pg.route('**/globe.gl.min.js', lambda r: r.fulfill(path=os.environ['GLOBE_GL'], content_type='application/javascript'))
        pg.route('**/fonts.g*/**', lambda r: r.abort())
    pg.route('**/data/news.json', lambda r: r.fulfill(body=json.dumps(NEWS), content_type='application/json'))
    pg.errors = []
    pg.on('pageerror', lambda e: pg.errors.append(str(e)))
    pg.goto(URL)
    pg.wait_for_function('__atlas.S.booted', timeout=90000)
    pg.select_option('#mode', 'trade')
    pg.wait_for_function('__atlas.trade.loaded()&&__atlas.trade.TR.meshes.length===2', timeout=30000)
    return b, pg


@pytest.fixture(scope='module')
def desk():
    with sync_playwright() as p:
        b, pg = boot(p, viewport={'width': 1440, 'height': 900})
        yield pg
        assert pg.errors == []
        b.close()


@pytest.fixture(scope='module')
def phone():
    with sync_playwright() as p:
        b, pg = boot(p, **p.devices['iPhone 13'])
        yield pg
        assert pg.errors == []
        b.close()


def openg(pg, g):
    pg.evaluate('g=>__atlas.trade.open(g)', g)
    pg.wait_for_function('g=>__atlas.S.trade.sel===g', arg=g)


def still(pg):
    """wait until the camera has stopped"""
    pg.evaluate('__atlas.world.controls().autoRotate=false')
    pg.wait_for_function('()=>{const c=__atlas.world.camera().position,k=[c.x,c.y,c.z].map(v=>v.toFixed(3)).join();const s=window._k===k;window._k=k;return s}', polling=300)


def lit(pg):
    return pg.evaluate('()=>{const a=__atlas.trade.TR.meshes[0].geometry.attributes.aS.array;let n=0;for(let i=0;i<a.length;i+=2)n+=a[i];return n}')


def at(pg, g):
    return pg.evaluate('g=>__atlas.trade.TR.scr(__atlas.trade.TR.byId[g])', g)


def test_desktop_list(desk):
    assert desk.locator('#list .trg').count() == 24
    assert 'Strait of Malacca' in desk.locator('#list .trg').first.inner_text()
    assert '24 CHOKEPOINTS' in desk.inner_text('#briefhead')


def test_desktop_select_lights_lanes_and_card(desk):
    openg(desk, 'hormuz')
    n = lit(desk)
    t = desk.inner_text('#card')
    assert n > 0 and '92.3 a day in 2023' in t and '20.9m barrels a day' in t and 'Qatar' in t
    assert 'traffic can be higher' in t  # the AIS caveat
    openg(desk, 'magellan')
    assert 0 < lit(desk) != n and 'traffic can be higher' not in desk.inner_text('#card')


def test_desktop_related_news(desk):
    names = lambda g: desk.evaluate('g=>__atlas.trade.TR.stories(__atlas.trade.TR.byId[g]).map(o=>o.story.id)', g)
    assert names('hormuz') == ['a'] and names('mandeb') == ['c'] and names('panama') == ['d']
    assert names('suez') == []  # "Suezmax" is not the canal


def test_desktop_flow_switch(desk):
    openg(desk, 'hormuz')
    top = desk.locator('#trdep .trd').first.inner_text
    a = top()
    desk.click('#legend [data-trflow=imp]')
    assert desk.evaluate('__atlas.S.trade.flow') == 'imp' and top() != a and 'sea imports' in desk.inner_text('#legend')
    desk.click('#card [data-trflow=all]')
    assert top() == a
    desk.click('[data-trall]')
    assert desk.locator('#trdep .trd').count() > 50
    desk.click('[data-trall]')


def test_desktop_hover_and_click_marker(desk):
    openg(desk, 'suez')
    still(desk)
    x, y = at(desk, 'mandeb')
    desk.mouse.move(x, y - 40)
    desk.mouse.move(x, y)
    desk.wait_for_function('()=>!document.querySelector("#eltip").hidden&&/Bab el-Mandeb/.test(document.querySelector("#eltip").textContent)')
    desk.mouse.click(x, y)
    desk.wait_for_function('()=>__atlas.S.trade.sel==="mandeb"')


def test_desktop_country_tip(desk):
    openg(desk, 'hormuz')
    v = desk.evaluate('()=>__atlas.trade.TR.byId.hormuz.dep.Qatar[0]')
    assert v > 50 and f'{int(v + .5)}%' in desk.evaluate('()=>__atlas.trade.tipHTML("Qatar")')
    assert 'No information' in desk.evaluate('()=>__atlas.trade.tipHTML("Greenland")')


def test_desktop_country_tab_and_back(desk):
    openg(desk, 'hormuz')
    desk.click('#trdep .trd[data-country=Qatar]')
    assert desk.evaluate('[__atlas.S.country,__atlas.S.ctab,__atlas.S.trade.sel]') == ['Qatar', 'trade', None]
    assert lit(desk) == 0 and 'Strait of Hormuz' in desk.locator('#card .trd').first.inner_text()
    desk.locator('#card .trd').first.click()
    desk.wait_for_function('()=>__atlas.S.trade.sel==="hormuz"&&!__atlas.S.country')


def test_desktop_close_and_mode_change(desk):
    openg(desk, 'hormuz')
    desk.click('#close')
    assert desk.evaluate('[__atlas.S.trade.sel,__atlas.sideOn()]') == [None, False]
    openg(desk, 'hormuz')
    desk.select_option('#mode', 'news')
    assert desk.evaluate('[__atlas.S.trade.sel,__atlas.sideOn(),__atlas.trade.TR.meshes.some(m=>m.visible)]') == [None, False, False]
    desk.evaluate('()=>__atlas.openStory(__atlas.S.news.days[0].stories[0],false)')
    b = desk.locator('#card [data-gate]')
    assert b.count() == 1 and 'Strait of Hormuz' in b.inner_text()
    b.click()
    desk.wait_for_function('()=>__atlas.S.mode==="trade"&&__atlas.S.trade.sel==="hormuz"&&!__atlas.S.story')
    desk.click('#card [data-conf-story]')
    assert desk.evaluate('[__atlas.S.mode,__atlas.S.story.id,__atlas.S.trade.sel]') == ['news', 'a', None]
    desk.select_option('#mode', 'trade')


def test_desktop_relations_and_back(desk):
    """a chosen chokepoint is dropped on the way to Relations, and a chosen pair on the way back"""
    openg(desk, 'suez')
    desk.select_option('#mode', 'rel')
    desk.wait_for_function('__atlas.rel.ready()', timeout=30000)
    assert desk.evaluate('__atlas.S.trade.sel') is None and desk.evaluate('__atlas.trade.TR.meshes.every(m=>!m.visible)')
    desk.evaluate("__atlas.rel.set('Japan','France')")
    assert desk.inner_text('#sidehead') == 'RELATIONS' and desk.locator('#relslots').count() == 1
    desk.select_option('#mode', 'trade')
    assert desk.locator('#relslots').count() == 0 and desk.locator('#list .trg').count() == 24
    assert desk.evaluate('__atlas.trade.TR.meshes.every(m=>m.visible)') and desk.locator('#side.open').count() == 0


def test_phone_legend_tap_and_tabs(phone):
    assert phone.is_visible('#legend .trk') and phone.evaluate('document.documentElement.scrollWidth<=innerWidth')
    still(phone)
    x, y = at(phone, 'suez')
    phone.touchscreen.tap(x, y)
    phone.wait_for_function('()=>__atlas.S.trade.sel==="suez"')
    phone.evaluate('()=>__atlas.openCountry("Egypt",false)')
    assert phone.evaluate('()=>{const t=document.querySelector("#card .tabs"),b=t.lastElementChild.getBoundingClientRect();return b.right<=innerWidth+1}')
