"""Resources mode tests with made-up trade links. Needs the local server: python -m http.server 8765 --directory site.
GLOBE_GL=<globe.gl.min.js> serves globe.gl from a local file where jsDelivr is blocked; SHOTS=<dir> also saves screenshots."""
import json
import os
import pathlib
import pytest
from playwright.sync_api import sync_playwright

URL = 'http://localhost:8765/index.html'
ARGS = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']
ROOT = pathlib.Path(__file__).resolve().parent.parent
D = json.loads((ROOT / 'site/data/resources.json').read_text(encoding='utf-8'))
for c in D['commodities']:
    c.pop('t', None)
COBALT = next(c for c in D['commodities'] if c['id'] == 'cobalt')
COBALT['t'] = {'China': [4000, 80, 2025, [['DR Congo', 90], ['Indonesia', 6]]], 'Finland': [600, 12, 2025, [['DR Congo', 40], ['Russia', 30]]],
               'Japan': [400, 8, 2024, [['Philippines', 55], ['Finland', 20], ['DR Congo', 3]]], 'Germany': [90, 1.8, 2024, [], 100]}


def new_page(b, vp, **k):
    pg = b.new_context(viewport=vp, **k).new_page()
    pg.errors = []
    pg.on('pageerror', lambda e: pg.errors.append(str(e)))
    if os.environ.get('GLOBE_GL'):
        pg.route('**/globe.gl.min.js', lambda r: r.fulfill(path=os.environ['GLOBE_GL'], content_type='application/javascript'))
    pg.route('**/fonts.g*/**', lambda r: r.abort())
    pg.route('**/data/resources.json', lambda r: r.fulfill(body=json.dumps(D), content_type='application/json'))
    pg.goto(URL)
    pg.wait_for_function('document.querySelector("#boot").classList.contains("gone")', timeout=90000)
    pg.select_option('#mode', 'res')
    pg.wait_for_function('__atlas.res.loaded()', timeout=30000)
    return pg


@pytest.fixture(scope='module')
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(args=ARGS)
        yield b
        b.close()


@pytest.fixture(scope='module')
def page(browser):
    pg = new_page(browser, {'width': 1440, 'height': 900})
    yield pg
    assert pg.errors == []


def shot(pg, name):
    if os.environ.get('SHOTS'):
        pg.wait_for_timeout(2500)
        pg.screenshot(path=f"{os.environ['SHOTS']}/{name}.png")


def reset(pg, i='cobalt', v='prod'):
    pg.evaluate('([i,v])=>{__atlas.closeSide();__atlas.res.set(i,v)}', [i, v])


def settled(pg):
    pg.wait_for_function('!__atlas.res._q.q.length&&!__atlas.res._q.raf')


def test_picker_lists_every_commodity(page):
    assert page.eval_on_selector_all('#resc option', 'o=>o.length') == 31
    assert page.eval_on_selector_all('#resc optgroup', 'o=>o.length') == 6


def test_producers_view(page):
    reset(page)
    m = page.evaluate('__atlas.res.map()')
    assert set(m) == set(COBALT['p']) and m['DR Congo'] == '#ffe3a6'
    assert 'DR Congo' in page.inner_text('#list .er >> nth=0')
    assert 'Share of world output' in page.inner_text('#legend')
    assert page.evaluate('__atlas.res.arcs().length') == 0
    shot(page, 'producers')


def test_selecting_a_producer_shows_its_buyers(page):
    reset(page)
    page.evaluate("__atlas.openCountry('DR Congo',true)")
    m = page.evaluate('__atlas.res.map()')
    assert set(m) == {'DR Congo', 'China', 'Finland', 'Japan'}
    assert m['China'] == '#bdf3fb' and m['Japan'] == '#17596a'
    a = page.evaluate('__atlas.res.arcs()')
    assert [x['to'] for x in a] == ['China', 'Finland', 'Japan']  # by value
    assert a[0]['lbl'] == 'DR Congo → China: 90% of China’s cobalt imports'
    assert 'DR Congo’s buyers' in page.inner_text('#legend')
    shot(page, 'buyers')


def test_selecting_an_importer_shows_its_suppliers(page):
    reset(page, v='imp')
    assert set(page.evaluate('__atlas.res.map()')) == {'China', 'Finland', 'Japan', 'Germany'}
    page.evaluate("__atlas.openCountry('Germany',false)")  # keeps its suppliers confidential
    assert 'Germany doesn’t state' in page.inner_text('#legend') and 'origin not stated 100%' in page.inner_text('#card')
    page.evaluate("__atlas.openCountry('Japan',false)")
    assert set(page.evaluate('__atlas.res.map()')) == {'Japan', 'Philippines', 'Finland', 'DR Congo'}
    assert [x['to'] for x in page.evaluate('__atlas.res.arcs()')] == ['Philippines', 'Finland', 'DR Congo']
    page.evaluate('__atlas.closeSide()')
    assert set(page.evaluate('__atlas.res.map()')) == {'China', 'Finland', 'Japan', 'Germany'}
    assert page.evaluate('__atlas.ARC.list.length') == 0


def test_selection_patches_the_layer(page):  # no full repaint: the colour texture is never re-uploaded whole
    reset(page)
    settled(page)
    v0, f0 = page.evaluate('[__atlas.MAP.tex.version,__atlas.res._q.stats.full]')
    page.evaluate("__atlas.openCountry('DR Congo',false)")
    settled(page)
    page.evaluate('__atlas.closeSide()')
    settled(page)
    assert page.evaluate('[__atlas.MAP.tex.version,__atlas.res._q.stats.full]') == [v0, f0]


SUM = "()=>{const M=__atlas.MAP,p=M.ctx.getImageData(0,0,M.W,M.H).data;let s=0;for(let i=0;i<p.length;i+=4)s+=p[i]+p[i+1]+p[i+2];return s}"


def same_as_full(pg):
    settled(pg)
    pg.wait_for_timeout(200)
    a = pg.evaluate(SUM)
    pg.evaluate('drawPolys()')
    pg.wait_for_timeout(200)
    b = pg.evaluate(SUM)
    assert abs(a - b) / b < 0.0005, (a, b)


def test_patches_end_up_like_a_full_repaint(page):
    reset(page)
    for i in ('gold', 'niobium'):
        page.evaluate("i=>__atlas.res.set(i,'prod')", i)
        same_as_full(page)
    page.evaluate("()=>{const R=__atlas.res;R.set('oil');R.set('cobalt');__atlas.openCountry('DR Congo',false);R.set('zinc')}")  # changes on top of each other
    same_as_full(page)


def test_importers_without_trade_data(page):
    reset(page, 'gallium', 'imp')
    assert 'No information' in page.inner_text('#legend') or 'NO INFORMATION' in page.inner_text('#legend')
    assert 'mixed' in page.inner_text('#list') or 'shared' in page.inner_text('#list')
    assert page.evaluate('Object.keys(__atlas.res.map()).length') == 0


def test_overview(page):
    reset(page)
    page.click('[data-resdash]')
    t = page.inner_text('#card')
    for s in ('World output', 'DR Congo', 'LARGEST IMPORTERS', 'REFINED OUTPUT', 'RESERVES', 'SOURCES'):
        assert s.lower() in t.lower()
    shot(page, 'overview')
    assert page.evaluate('__atlas.sideOn()') is True  # Escape closes it and the globe makes room
    page.evaluate("__atlas.res.set('oil')")  # the open overview follows the picker
    assert 'LARGEST CONSUMERS' in page.inner_text('#card')
    shot(page, 'overview-oil')


def test_country_tab_and_map_links(page):
    reset(page, 'oil')
    page.evaluate("__atlas.openCountry('Finland',false)")
    t = page.inner_text('#card')
    assert 'WHO SUPPLIES THEM' in t and 'DR Congo 40%' in t and 'OWN OUTPUT AS A SHARE OF USE' in t
    shot(page, 'country')
    page.click('#card [data-resgo=cobalt][data-resgov=imp]')
    page.wait_for_function("__atlas.S.res.id==='cobalt'&&__atlas.S.res.view==='imp'")
    assert page.input_value('#resc') == 'cobalt'


def test_tooltip(page):
    reset(page)
    h = page.evaluate("__atlas.res.tip('China')")
    assert 'from DR Congo' in h and 'Output 2025' in h
    assert 'No output reported' in page.evaluate("__atlas.res.tip('Iceland')")
    page.evaluate("__atlas.res.set('lithium')")
    assert 'withholds' in page.evaluate("__atlas.res.tip('United States')")  # not shown as a non-producer


def test_leaving_the_mode(page):
    reset(page)
    page.click('[data-resdash]')
    page.select_option('#mode', 'news')
    assert page.evaluate('__atlas.sideOn()') is False
    assert page.is_hidden('#resc') and page.evaluate('__atlas.S.res.dash') is False
    page.evaluate("__atlas.openCountry('Chile',false)")
    page.click('[data-tab=resources]')
    assert 'Copper' in page.inner_text('#card')
    page.evaluate('__atlas.closeSide()')
    page.select_option('#mode', 'res')


def test_overview_replaces_a_conflict_and_leaves_for_other_modes(page):
    reset(page)
    head = '()=>document.querySelector("#sidehead").textContent'
    page.evaluate("async()=>{setMode('conf');while(!__atlas.conf.loaded())await new Promise(r=>setTimeout(r,50));setMode('res');await __atlas.conf.open(__atlas.conf.data().conflicts[0].id,false);__atlas.res.open()}")
    assert page.evaluate('()=>__atlas.conf.state().sel') is None
    assert page.evaluate(head) == 'COMMODITY'
    for m in ('trade', 'rel', 'conf', 'econ'):
        page.evaluate("m=>{setMode('res');__atlas.res.open();setMode(m)}", m)
        assert page.evaluate('()=>[__atlas.S.mode,__atlas.S.res.dash,document.querySelector("#sidehead").textContent==="COMMODITY"&&document.body.classList.contains("sideopen")]') == [m, False, False]
    page.evaluate("()=>{setMode('trade');openCountry('Japan',false)}")
    assert page.eval_on_selector('#card [data-tab][aria-selected=true]', 'e=>e.dataset.tab') == 'trade'
    page.evaluate("()=>setMode('res')")
    assert page.eval_on_selector('#card [data-tab][aria-selected=true]', 'e=>e.dataset.tab') == 'resources'
    assert page.errors == []


def test_comparison_takes_over_the_globe_and_gives_it_back(page):
    reset(page)
    page.evaluate("()=>{for(const n of ['DR Congo','China'])__atlas.cmp.add(n);openCountry('DR Congo',true)}")
    settled(page)
    assert page.evaluate('()=>__atlas.res.arcs().length') > 0
    page.evaluate('()=>__atlas.cmp.open()')
    assert page.evaluate('()=>[__atlas.S.cmp.open,__atlas.res.arcs().length,__atlas.world.arcsData().length]') == [True, 0, 0]
    page.evaluate("()=>openCountry('DR Congo',false)")
    settled(page)
    assert page.evaluate('()=>[__atlas.S.cmp.open,__atlas.res.arcs().length===__atlas.world.arcsData().length,__atlas.world.arcsData().length>0]') == [False, True, True]
    page.evaluate("()=>{__atlas.closeSide();__atlas.cmp.open()}")
    page.select_option('#resc', 'oil')
    settled(page)
    assert page.evaluate('()=>[__atlas.S.cmp.open,__atlas.S.res.id]') == [False, 'oil']
    page.evaluate("()=>{for(const n of ['DR Congo','China'])__atlas.cmp.remove(n)}")
    assert page.errors == []


def test_every_commodity_and_country_renders(page):
    bad = page.evaluate("""()=>{const out=[],R=__atlas.res;for(const c of R.data().commodities){R.set(c.id,'prod');R.open();if(/undefined|NaN|null/.test(document.querySelector('#card').innerText))out.push(c.id)}
      for(const n in __atlas.S.byName){const h=resCountryHTML(n);if(/undefined|NaN|>null/.test(h))out.push(n)}return out}""")
    assert bad == []


def test_phone(browser):
    pg = new_page(browser, {'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
    pg.evaluate("__atlas.res.set('cobalt','prod')")
    same_as_full(pg)  # the first change after the file arrived
    assert pg.evaluate('document.documentElement.scrollWidth') <= 390
    for s in ('#mode', '#resc', '#legend'):
        r = pg.eval_on_selector(s, 'e=>{const r=e.getBoundingClientRect();return [r.left,r.right,r.width]}')
        assert r[0] >= 0 and r[1] <= 390 and r[2] > 60, (s, r)
    shot(pg, 'phone')
    pg.evaluate("__atlas.openCountry('DR Congo',true)")
    shot(pg, 'phone-country')
    assert pg.errors == []
    pg.context.close()


def test_shipped_data(browser):  # the real file: every country's tab and every overview, both views
    d = json.loads((ROOT / 'site/data/resources.json').read_text(encoding='utf-8'))
    pg = new_page(browser, {'width': 1440, 'height': 900})
    pg.evaluate('d=>__atlas.res._setData(d)', d)
    bad = pg.evaluate("""()=>{const out=[],R=__atlas.res,X=/undefined|NaN|>null/;for(const c of R.data().commodities)for(const v of ['prod','imp']){R.set(c.id,v);R.open();
      if(X.test(document.querySelector('#card').innerHTML+document.querySelector('#list').innerHTML+document.querySelector('#legend').innerHTML))out.push(c.id+v)}
      for(const n in __atlas.S.byName)if(X.test(resCountryHTML(n)))out.push(n);return out}""")
    assert bad == []
    for i, v, n, name in (('cobalt', 'prod', 'DR Congo', 'real-cobalt'), ('gas', 'imp', 'Japan', 'real-gas-japan'), ('gas', 'imp', 'Germany', 'real-gas-germany'), ('oil', 'prod', 'Russia', 'real-oil-russia')):
        pg.evaluate('([i,v,n])=>{__atlas.closeSide();__atlas.res.set(i,v);__atlas.openCountry(n,true)}', [i, v, n])
        shot(pg, name)
    pg.evaluate("()=>{__atlas.closeSide();__atlas.res.set('oil','imp')}")
    shot(pg, 'real-importers')
    assert pg.errors == []
    pg.context.close()
