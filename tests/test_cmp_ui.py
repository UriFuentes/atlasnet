"""Compare countries: pinning, tray, the wide panel, charts, chambers, alliances, on desktop and phone.
Needs the local server: python -m http.server 8765 --directory site. `-k desktop` and `-k phone` can run as separate processes."""
import json
import pathlib
import pytest
from playwright.sync_api import sync_playwright

URL = 'http://localhost:8765/index.html'
ARGS = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']
SITE = pathlib.Path(__file__).resolve().parent.parent / 'site' / 'data'
ECO = json.loads((SITE / 'economy.json').read_text(encoding='utf-8'))
BOOT = 'document.querySelector("#boot").classList.contains("gone") && !!__atlas.S.news'


def launch(p, **ctx):
    b = p.chromium.launch(args=ARGS)
    pg = b.new_context(**ctx).new_page()
    pg.errors = []
    pg.on('pageerror', lambda e: pg.errors.append(str(e)))
    pg.goto(URL)
    pg.wait_for_function(BOOT, timeout=90000)
    pg.wait_for_function('!!__atlas.MAP.base', timeout=30000)
    return b, pg


@pytest.fixture(scope='module')
def desk():
    with sync_playwright() as p:
        b, pg = launch(p, viewport={'width': 1440, 'height': 900})
        yield pg
        assert pg.errors == []
        b.close()


@pytest.fixture(scope='module')
def phone():
    with sync_playwright() as p:
        b, pg = launch(p, viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
        yield pg
        assert pg.errors == []
        b.close()


def pin(pg, *names, open=True):
    """start from exactly these pins; open the comparison and wait for all three data files"""
    pg.evaluate('''ns=>{const A=__atlas;if(A.sideOn())A.closeSide();for(const p of [...A.S.cmp.pins])A.cmp.remove(p.n);for(const n of ns)A.cmp.add(n)}''', list(names))
    if open:
        pg.click('#cmptray [data-cmpo]')
        pg.wait_for_function('!document.querySelector("#cmpp .empty") || document.querySelector("#cmp-ally .empty")?.textContent.startsWith("None")', timeout=20000)
        pg.wait_for_function('!document.querySelector("[data-cell]:empty")', timeout=20000)


def layer(pg, name):
    """colour-layer pixel at the country's centre [r, g, b, a]"""
    pg.wait_for_timeout(60)
    return pg.evaluate('''n=>{const A=__atlas,[g,l]=A.S.byName[n].properties.c,W=A.MAP.W,H=A.MAP.H;
      return [...A.MAP.ctx.getImageData(Math.round((g+180)/360*W),Math.round((90-l)/180*H),1,1).data]}''', name)


def test_desktop_button_and_tray(desk):
    pg = desk
    pin(pg, open=False)
    assert pg.is_hidden('#cmptray')
    pg.evaluate('()=>__atlas.openCountry("Germany",true)')
    pg.click('#card .cmpb')
    assert pg.inner_text('#card .cmpb') == '✓ Pinned'
    assert pg.is_disabled('#cmptray [data-cmpo]')
    pg.evaluate('()=>__atlas.openCountry("France",true)')
    pg.click('#card .cmpb')
    assert pg.is_enabled('#cmptray [data-cmpo]')
    pg.click('#card .cmpb')
    assert pg.evaluate('()=>__atlas.S.cmp.pins.map(p=>p.n)') == ['Germany']


def test_desktop_limit_and_colour_slots(desk):
    pg = desk
    pin(pg, 'Germany', 'France', 'Japan', 'Brazil', 'India', open=False)
    cols = lambda: pg.evaluate('()=>Object.fromEntries(__atlas.S.cmp.pins.map(p=>[p.n,p.c]))')
    assert cols() == {'Germany': 0, 'France': 1, 'Japan': 2, 'Brazil': 3}
    pg.evaluate('()=>__atlas.openCountry("India",true)')
    assert pg.is_disabled('#card .cmpb')
    pg.evaluate('()=>{__atlas.cmp.remove("France")}')
    assert cols() == {'Germany': 0, 'Japan': 2, 'Brazil': 3}
    pg.evaluate('()=>{__atlas.cmp.add("India")}')
    assert cols()['India'] == 1


def test_desktop_panel_and_globe(desk):
    pg = desk
    pin(pg, 'Germany', 'Brazil')
    pg.wait_for_timeout(500)
    side = pg.locator('#side').bounding_box()
    assert 0.57 < side['width'] / 1440 < 0.63
    assert not pg.is_visible('#brief') and pg.is_hidden('#cmptray')
    assert layer(pg, 'Germany')[3] > 100 and layer(pg, 'Brazil')[3] > 100 and layer(pg, 'India')[3] == 0
    pg.click('#cmpks [data-cmpx="Brazil"]')
    assert layer(pg, 'Brazil')[3] == 0
    pg.keyboard.press('Escape')
    pg.wait_for_function('()=>!__atlas.S.cmp.open')
    pg.wait_for_timeout(500)
    pg.wait_for_selector('#brief', state='visible', timeout=5000)  # it slides back in over 0.35 s
    assert not pg.evaluate('()=>__atlas.S.cmp.open') and pg.is_visible('#brief') and pg.is_visible('#cmptray')
    assert layer(pg, 'Germany')[3] == 0


def test_desktop_other_cards_and_modes_leave_it(desk):
    pg = desk
    for mode in ('econ', 'ally', 'conf', 'wp', 'news'):
        pin(pg, 'Germany', 'Brazil')
        pg.select_option('#mode', mode)
        assert not pg.evaluate('()=>__atlas.S.cmp.open'), mode
        assert pg.evaluate('()=>document.querySelector("#card").className') == 'card'
    pin(pg, 'Germany', 'Brazil')
    pg.click('#cmpks [data-country="Brazil"]')
    assert pg.inner_text('#sidehead') == 'COUNTRY' and pg.inner_text('#card h2') == 'Brazil'
    pg.wait_for_timeout(500)
    assert pg.locator('#side').bounding_box()['width'] == 400


def test_desktop_charts_share_one_axis_and_match_the_data(desk):
    pg = desk
    pin(pg, 'Portugal', 'United States')
    assert pg.locator('#cmp-eco [data-cmpch]').count() == 7
    assert pg.locator('#cmp-mil [data-cmpch]').count() == 2
    ys = pg.evaluate('''()=>{const s=document.querySelector('[data-cmpch=gdp] svg'),o={};for(const c of s.querySelectorAll('circle'))if(c.getAttribute('r')==='2.6')o[c.getAttribute('fill')]=+c.getAttribute('cy');
      const t=[...s.querySelectorAll('text.ax[text-anchor=end]')].filter(x=>x.textContent==='$0')[0];return [o,+t.getAttribute('y')-3]}''')
    i = ECO['years'][1] - ECO['years'][0]
    pt, us = (ECO['countries'][n]['s']['gdp']['v'][i] for n in ('Portugal', 'United States'))
    h = {k: ys[1] - v for k, v in ys[0].items()}
    assert h['#24aad7'] / h['#d08518'] == pytest.approx(pt / us, abs=0.01)


def test_desktop_tooltip_lists_every_country(desk):
    pg = desk
    pin(pg, 'Germany', 'United States')
    svg = pg.locator('[data-cmpch=gdppc] svg')
    svg.scroll_into_view_if_needed()
    pg.wait_for_timeout(200)
    b = svg.bounding_box()
    pg.mouse.move(b['x'] + b['width'] * 44 / 320 + 1, b['y'] + 40)
    t = pg.inner_text('#eltip')
    assert str(ECO['years'][0]) in t and 'Germany' in t and f"${ECO['countries']['Germany']['s']['gdppc']['v'][0]:,.0f}" in t
    assert f"${ECO['countries']['United States']['s']['gdppc']['v'][0]:,.0f}" in t
    pg.mouse.move(300, 450)
    assert pg.is_hidden('#eltip')


def test_desktop_gaps_say_no_information(desk):
    pg = desk
    pin(pg, 'Germany', 'Greenland')
    assert 'No information: Greenland' in pg.inner_text('#cmp-mil')
    pg.evaluate('()=>__atlas.cmp.remove("Germany")')
    assert pg.locator('#cmp-mil .noinfo').count() == 2


def test_desktop_chambers(desk):
    pg = desk
    pin(pg, 'United Kingdom', 'Denmark')
    t = pg.inner_text('#cmp-pol')
    assert 'House of Commons' in t and 'House of Lords' in t and 'SINGLE CHAMBER' in t.upper()
    before = pg.evaluate('()=>__atlas.S.polMode')
    pg.click('#cmp-pol [data-polmode="party"]')
    pg.wait_for_timeout(1300)
    assert pg.locator('#cmp-pol canvas').count() == 0
    assert pg.get_attribute('#cmp-pol [data-polmode="party"]', 'aria-pressed') == 'true'
    pg.click(f'#cmp-pol [data-polmode="{"bloc" if before in ("bloc", "overlay") else "party"}"]')


def test_desktop_chambers_keep_the_cells_already_shown(desk):
    pg = desk
    pin(pg, 'Germany', 'France')
    pg.evaluate('()=>{document.querySelector(\'[data-cell="Germany|lo"]\').mark=1}')
    pg.evaluate('()=>__atlas.cmp.add("Italy")')
    pg.wait_for_function('!document.querySelector("[data-cell]:empty")', timeout=20000)
    assert pg.evaluate('()=>document.querySelector(\'[data-cell="Germany|lo"]\').mark') == 1
    assert pg.locator('[data-cell="Italy|lo"] svg.hemi').count() == 1


def test_desktop_alliances_shared_first(desk):
    pg = desk
    pin(pg, 'Germany', 'France', 'United States', 'Japan')
    r = pg.evaluate('()=>{const r=__atlas.cmp.rows();return Object.fromEntries(Object.entries(r).map(([k,v])=>[k,v.map(x=>x.g.id)]))}')
    assert r['all'] == [] and r['some'][0] == 'nato' and {'quad', 'usbi', 'eu427'} <= set(r['some']) and 'aukus' in r['rest']
    pin(pg, 'Turkey', 'China')  # a partner and a member is not a shared membership
    r = pg.evaluate('()=>{const r=__atlas.cmp.rows();return [r.all.map(x=>x.g.id),r.rest.map(x=>x.g.id)]}')
    assert 'sco' not in r[0] and 'sco' in r[1]
    pin(pg, 'Greenland', 'Denmark')
    assert 'Greenland is shown through Denmark' in pg.inner_text('#cmp-ally')
    pg.click('#cmp-ally [data-ally-g="nato"]')
    assert pg.inner_text('#sidehead') == 'GROUP'
    pg.evaluate('()=>{__atlas.closeSide();__atlas.setMode("news")}')


def test_desktop_search_adds(desk):
    pg = desk
    pin(pg, 'Germany', 'France')
    pg.fill('#cmpq', 'cote d')
    pg.keyboard.press('Enter')
    assert pg.evaluate('()=>__atlas.S.cmp.pins.map(p=>p.n)')[-1] == "Côte d'Ivoire"
    pg.fill('#cmpq', 'usa')
    pg.click('#cmpl [data-cmpp="United States"]')
    assert pg.evaluate('()=>__atlas.S.cmp.pins.length') == 4 and pg.is_hidden('#cmpa')


def test_desktop_election_map_and_story_step_aside(desk):
    pg = desk
    pin(pg, 'Germany', 'Brazil', open=False)
    pg.evaluate('()=>{const A=__atlas;A.openStory(A.S.news.days[0].stories[0],false)}')
    pg.click('#cmptray [data-cmpo]')
    assert pg.evaluate('()=>[__atlas.S.story,__atlas.MK.L.length]') == [None, 0]
    pg.click('#close')
    assert pg.evaluate('()=>__atlas.MK.L.length') > 0


def test_desktop_pins_survive_a_reload(desk):
    pg = desk
    pin(pg, 'Germany', 'Japan', open=False)
    pg.evaluate('()=>__atlas.cmp.remove("Germany")')
    pg.evaluate('()=>__atlas.cmp.add("Kenya")')
    pg.reload()
    pg.wait_for_function(BOOT, timeout=90000)
    assert pg.evaluate('()=>__atlas.S.cmp.pins.map(p=>[p.n,p.c])') == [['Japan', 1], ['Kenya', 0]]
    assert pg.is_visible('#cmptray')


def test_phone_tray_fits(phone):
    pg = phone
    pin(pg, 'United Arab Emirates', 'France', 'United States', 'Japan', open=False)
    pg.wait_for_function('__atlas.S.cmp.pins.every(p=>p.i)', timeout=20000)
    for step in ('map', 'card'):
        if step == 'card':
            pg.evaluate('()=>__atlas.openCountry("Germany",true)')
            pg.wait_for_timeout(600)
        cut = pg.evaluate('()=>[...document.querySelectorAll("#cmptray .cmpkn")].filter(b=>b.scrollWidth>b.clientWidth).length')
        b = pg.locator('#cmptray').bounding_box()
        o = pg.locator('#cmptray [data-cmpo]').bounding_box()
        assert cut == 0 and o['x'] + o['width'] <= 390 and b['y'] > 48, step
        if step == 'card':
            assert b['y'] + b['height'] <= pg.locator('#side').bounding_box()['y'] + 1


def test_phone_swipe_sections(phone):
    pg = phone
    pin(pg, 'Germany', 'France', 'United States', 'Japan')
    pg.wait_for_timeout(500)
    s = pg.locator('#side').bounding_box()
    assert s['x'] == 0 and s['width'] == 390 and s['height'] > 650
    for k in ('mil', 'pol', 'ally', 'eco'):
        pg.click(f'[data-cmps={k}]')
        pg.wait_for_function('k=>{const s=document.querySelector("#cmp-"+k).getBoundingClientRect();return Math.abs(s.x)<2}', arg=k, timeout=8000)
        pg.wait_for_timeout(80)
        assert pg.get_attribute(f'[data-cmps={k}]', 'aria-current') == 'true'
    assert pg.evaluate('()=>[...document.querySelectorAll(".cmpp section")].filter(s=>s.scrollWidth>s.clientWidth).length') == 0
    pg.click('#close')
    pg.wait_for_timeout(500)
    assert pg.is_visible('#cmptray')


def test_desktop_relations_pair_returns_after_compare(desk):
    """Compare opened over a Relations pair hides the pair's arc and tags, and closing it brings the pair back"""
    pin(desk, 'France', 'Brazil', open=False)
    desk.evaluate("()=>{__atlas.setMode('rel');__atlas.rel.set('Germany','Italy')}")
    desk.wait_for_function('document.querySelector("#sidehead").textContent==="RELATIONS"')
    desk.click('#cmptray [data-cmpo]')
    st = '''()=>({open:__atlas.S.cmp.open,head:document.querySelector('#sidehead').textContent,b:__atlas.S.rel.b,tags:__atlas.world.htmlElementsData().length,arcs:__atlas.world.arcsData().length})'''
    s = desk.evaluate(st)
    assert s['open'] and s['head'] == 'COMPARE' and s['b'] == 'Italy' and s['arcs'] == 0 and s['tags'] == 2
    desk.click('#close')
    s = desk.evaluate(st)
    assert not s['open'] and s['head'] == 'RELATIONS' and s['b'] == 'Italy' and s['tags'] == 2 and s['arcs'] == 1
    assert desk.evaluate("document.querySelector('#side').offsetWidth") < 600


def test_desktop_relations_pick_leaves_compare(desk):
    pin(desk, 'France', 'Brazil', open=False)
    desk.evaluate("()=>{__atlas.setMode('rel');__atlas.rel.set('Germany',null)}")
    desk.click('#cmptray [data-cmpo]')
    desk.evaluate("()=>__atlas.rel.pick('Spain')")
    assert desk.evaluate("()=>[__atlas.S.cmp.open,__atlas.S.rel.a,__atlas.S.rel.b,document.querySelector('#sidehead').textContent,document.body.classList.contains('cmp')]") == [False, 'Germany', 'Spain', 'RELATIONS', False]
    desk.evaluate("()=>{__atlas.rel.set(null,null);__atlas.setMode('news')}")
    assert desk.evaluate("()=>__atlas.sideOn()") is False


def test_desktop_neighbour_tags_do_not_overlap(desk):
    for names in (('Portugal', 'Spain', 'China'), ('Belgium', 'Netherlands', 'Luxembourg', 'France')):
        pin(desk, *names)
        desk.wait_for_timeout(2500)
        r = desk.evaluate("()=>__atlas.world.htmlElementsData().map(d=>{const q=d.el.querySelector('.n').getBoundingClientRect();return [q.left,q.top,q.right,q.bottom]})")
        assert len(r) == len(names)
        for i, a in enumerate(r):
            for b in r[i + 1:]:
                assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1], (names, r)


def test_desktop_trade_routes_step_aside(desk):
    """Trade routes mode: lanes, markers and a selected chokepoint make way for the comparison and come back after it"""
    pin(desk, 'France', 'Brazil', open=False)
    desk.evaluate("()=>__atlas.setMode('trade')")
    desk.wait_for_function('__atlas.trade.TR.meshes.length>0', timeout=20000)
    desk.evaluate("()=>__atlas.trade.open(__atlas.trade.TR.P[0].id)")
    desk.wait_for_function('!!__atlas.S.trade.sel')
    st = "()=>[__atlas.S.cmp.open,__atlas.S.trade.sel,__atlas.trade.TR.meshes.map(m=>m.visible),document.querySelector('#sidehead').textContent]"
    desk.evaluate('()=>__atlas.world.pointOfView({altitude:2.4},0)')
    desk.click('#cmptray [data-cmpo]')
    assert desk.evaluate(st) == [True, None, [False, False], 'COMPARE']
    desk.evaluate("()=>__atlas.world.pointOfView({altitude:2.4},0)")
    desk.wait_for_timeout(2500)  # the chokepoint names are gone too (none are drawn when zoomed out)
    assert desk.evaluate("()=>{const c=document.querySelector('#labels');return c.getContext('2d').getImageData(0,0,c.width,c.height).data.some(v=>v)}") is False
    desk.click('#close')
    s = desk.evaluate(st)
    assert s[:3] == [False, None, [True, True]]
    desk.evaluate("()=>document.querySelector('#cmptray [data-cmpo]').click()")
    desk.evaluate("()=>__atlas.trade.open(__atlas.trade.TR.P[1].id)")
    desk.wait_for_function("document.querySelector('#sidehead').textContent==='CHOKEPOINT'")
    s = desk.evaluate(st)
    assert s[0] is False and s[1] and s[2] == [True, True]
    desk.evaluate("()=>{__atlas.closeSide();__atlas.setMode('news')}")


def test_desktop_leaving_trade_routes_clears_names(desk):
    pin(desk, open=False)
    ink = "()=>{const c=document.querySelector('#labels');return c.getContext('2d').getImageData(0,0,c.width,c.height).data.some(v=>v)}"
    desk.evaluate("()=>{__atlas.world.pointOfView({altitude:2.4},0);__atlas.setMode('trade')}")
    desk.wait_for_function('__atlas.trade.TR.meshes.length>0', timeout=20000)
    desk.wait_for_function(ink, timeout=10000)
    desk.evaluate("()=>__atlas.setMode('news')")
    desk.wait_for_function('!(' + ink + ')()', timeout=10000)
