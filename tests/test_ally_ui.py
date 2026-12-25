"""Alliances mode tests. Needs the local server: python -m http.server 8765 --directory site (preview 'atlas')."""
import json
import pytest
from playwright.sync_api import sync_playwright

URL = 'http://localhost:8765/index.html'
ARGS = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']

FIX = {'updated': '2026-12-05', 'statusDefs': {'member': 'Default member meaning.', 'observer': 'Default observer meaning.', 'partner': 'Default partner meaning.',
                      'suspended': 'Default suspended meaning.'},
       'territories': {'Greenland': 'Denmark'},
       'groups': [
           {'id': 'nato', 'set': 'western', 'name': 'NATO', 'full': 'North Atlantic Treaty Organization', 'colour': '#3d7dff', 'hub': None,
            'founded': '1949', 'members': [
                {'n': 'Denmark', 'status': 'member', 'from': '1949-04-04', 'to': None, 'src': 'https://a'},
                {'n': 'Poland', 'status': 'member', 'from': '1999-03-12', 'to': None, 'src': 'https://a'},
                {'n': 'Sweden', 'status': 'member', 'from': '2024-03-07', 'to': None, 'src': 'https://a'},
                {'n': 'Turkey', 'status': 'member', 'from': '1952-02-18', 'to': None, 'src': 'https://a'}]},
           {'id': 'csto', 'set': 'eurasian', 'name': 'CSTO', 'full': 'Collective Security Treaty Organization', 'colour': '#ff4f5e', 'hub': None,
            'founded': '1992', 'members': [
                {'n': 'Uzbekistan', 'status': 'member', 'from': '1992-05-15', 'to': '1999-04-02', 'src': 'https://a'},
                {'n': 'Russia', 'status': 'member', 'from': '1992-05-15', 'to': None, 'src': 'https://a'},
                {'n': 'Kazakhstan', 'status': 'member', 'from': '1992-05-15', 'to': None, 'src': 'https://a'}]},
           {'id': 'sco', 'set': 'eurasian', 'name': 'SCO', 'full': 'Shanghai Cooperation Organisation', 'colour': '#ff9a2e', 'hub': None,
            'founded': '2001', 'statusDefs': {'partner': {'text': 'SCO dialogue partner meaning.', 'src': 'https://b'}}, 'members': [
                {'n': 'India', 'status': 'observer', 'from': '2005', 'to': None, 'src': 'https://a'},
                {'n': 'India', 'status': 'member', 'from': '2017-06-09', 'to': None, 'src': 'https://a'},
                {'n': 'Kazakhstan', 'status': 'member', 'from': '2001-06-15', 'to': None, 'src': 'https://a'},
                {'n': 'Turkey', 'status': 'partner', 'from': '2012', 'to': None, 'src': 'https://a'}]},
           {'id': 'usbi', 'set': 'western', 'name': 'US bilateral treaties', 'full': 'US treaties', 'colour': '#6fc3ff', 'hub': 'United States',
            'founded': '1951', 'treaties': [
                {'name': 'Treaty A', 'signed': '1951-08-30', 'partners': ['Philippines'], 'src': 'https://t'},
                {'name': 'Treaty B', 'signed': '1960-01-19', 'partners': ['Japan'], 'src': 'https://t'}], 'members': [
                {'n': 'United States', 'status': 'member', 'from': '1951', 'to': None, 'src': 'https://a'},
                {'n': 'Japan', 'status': 'member', 'from': '1951', 'to': None, 'src': 'https://a'},
                {'n': 'Philippines', 'status': 'member', 'from': '1951', 'to': None, 'src': 'https://a'},
                {'n': 'New Zealand', 'status': 'member', 'from': '1951', 'to': '1986', 'src': 'https://a'},
                {'n': 'New Zealand', 'status': 'suspended', 'from': '1986', 'to': None, 'src': 'https://a'}]},
           {'id': 'aukus', 'set': 'western', 'name': 'AUKUS', 'full': 'AUKUS', 'colour': '#9b7bff', 'hub': None,
            'founded': '2021', 'members': [
                {'n': 'Australia', 'status': 'member', 'from': '2021-09-15', 'to': None, 'src': 'https://a'}]},
           {'id': 'au', 'set': 'regional', 'name': 'African Union', 'full': 'African Union', 'colour': '#ffc89a', 'hub': None,
            'founded': '2002-07-09', 'psc': [{'n': n, 'term': '2026–2028', 'src': 'https://p'} for n in
                ['Benin', 'Gabon', 'Ghana', 'Kenya', 'Nigeria', 'Egypt', 'Morocco', 'Tunisia', 'Angola', 'Zambia', 'Uganda', 'Cameroon']],
            'members': [{'n': 'Ghana', 'status': 'member', 'from': '2002-07-09', 'to': None, 'src': 'https://a'}]}]}


@pytest.fixture(scope='module')
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(args=ARGS)
        yield b
        b.close()


def boot(browser, vp=None, storage=None, data=FIX, ctx=None):
    ctx = ctx or browser.new_context(viewport=vp or {'width': 1440, 'height': 900})
    pg = ctx.new_page()
    if data is not None:
        pg.route('**/data/alliances.json', lambda r: r.fulfill(body=json.dumps(data), content_type='application/json'))
    pg.errors = []
    pg.on('pageerror', lambda e: pg.errors.append(str(e)))
    if storage:
        pg.add_init_script('(' + json.dumps(storage) + ').forEach(([k,v])=>localStorage.setItem(k,v))')
    pg.goto(URL)
    pg.wait_for_function('document.querySelector("#boot")&&document.querySelector("#boot").classList.contains("gone")', timeout=90000)
    return pg


@pytest.fixture(scope='module')
def page(browser):
    pg = boot(browser)
    yield pg
    assert pg.errors == [], pg.errors
    pg.context.close()


def fix(page, data=None):
    page.evaluate('d=>__atlas.ally._setData(d)', data or FIX)


def status(page, gid, n, y):
    return page.evaluate('([g,n,y])=>{const r=__atlas.ally.allyStatus(__atlas.ally.allyGroup(g),n,y);return r&&r.status}', [gid, n, y])


# ---------- Task 5: state logic ----------
def test_member_beats_observer(page):
    fix(page)
    assert status(page, 'sco', 'India', 2020) == 'member'
    assert status(page, 'sco', 'India', 2010) == 'observer'


def test_territory_inherits(page):
    fix(page)
    assert status(page, 'nato', 'Greenland', 2020) == 'member'


def test_territory_own_row_wins(page):
    d = json.loads(json.dumps(FIX))
    d['groups'][0]['members'].append({'n': 'Greenland', 'status': 'observer', 'from': '2000', 'to': None, 'src': 'https://a'})
    fix(page, d)
    assert status(page, 'nato', 'Greenland', 2020) == 'observer'


def test_left_member_inactive(page):
    fix(page)
    assert status(page, 'csto', 'Uzbekistan', 1995) == 'member'
    assert status(page, 'csto', 'Uzbekistan', 2000) is None


def test_no_members_year(page):
    fix(page)
    assert page.evaluate('()=>__atlas.ally.allyMembers(__atlas.ally.allyGroup("nato"),1946)') == []
    assert sorted(page.evaluate('()=>__atlas.ally.allyMembers(__atlas.ally.allyGroup("nato"),2026)')) == ['Denmark', 'Poland', 'Sweden', 'Turkey']


def test_state_lists_shown_groups_in_order(page):
    fix(page)
    page.evaluate('()=>{const s=__atlas.S.ally.shown;s.clear();["nato","sco"].forEach(x=>s.add(x))}')
    assert page.evaluate('()=>__atlas.ally.allyState("India",2010)') == {'full': [], 'dim': ['sco']}
    assert page.evaluate('()=>__atlas.ally.allyState("Greenland",2010)') == {'full': ['nato'], 'dim': []}


# ---------- Task 6: mode, panel, timeline ----------
def ally_mode(pg):
    pg.select_option('#mode', 'ally')
    pg.wait_for_function('()=>document.querySelectorAll("#list [data-ally-t]").length>0', timeout=20000)


def test_mode_option(browser):
    pg = boot(browser)
    ally_mode(pg)
    assert pg.evaluate('()=>document.body.classList.contains("ally")')
    assert pg.evaluate('()=>document.querySelector("#day").hidden && document.querySelector("#ind").hidden')
    assert pg.evaluate('()=>__atlas.S.ctab') == 'alliances'
    assert pg.errors == []
    pg.context.close()


def test_default_shown(browser):
    pg = boot(browser)
    ally_mode(pg)
    on = pg.evaluate('()=>[...document.querySelectorAll("#list [data-ally-t][aria-pressed=true]")].map(b=>b.dataset.allyT)')
    assert sorted(on) == ['csto', 'nato', 'sco']
    pg.context.close()


def test_toggle_persists(browser):
    pg = boot(browser)
    ally_mode(pg)
    pg.click('#list [data-ally-t=aukus]')
    pg.reload()
    pg.wait_for_function('window.__atlas&&__atlas.S.booted', timeout=90000)
    assert pg.evaluate('()=>__atlas.S.mode') == 'news'  # the page always starts on News; the shown groups are kept
    ally_mode(pg)
    pg.wait_for_function('()=>document.querySelectorAll("#list [data-ally-t]").length>0', timeout=60000)
    assert pg.evaluate('()=>document.querySelector("#list [data-ally-t=aukus]").getAttribute("aria-pressed")') == 'true'
    assert pg.evaluate('()=>__atlas.S.mode') == 'ally'
    pg.context.close()


def test_clear_all_no_error(browser):
    pg = boot(browser)
    ally_mode(pg)
    pg.click('#list [data-ally-clear]')
    pg.wait_for_timeout(300)
    assert 'No groups shown' in pg.inner_text('#allyCounts')
    assert pg.evaluate('()=>!!document.querySelector("#legend .sw.stripe")')
    assert pg.errors == []
    pg.context.close()


def test_leave_mode_while_playing(browser):
    pg = boot(browser)
    # News draws arcs only for a selected story or with COUNTRY OVERLAY on (since d9700ba): turn the overlay on
    pg.wait_for_selector('[data-ov]', state='attached')
    pg.evaluate('()=>document.querySelector("[data-ov]").click()')
    pg.wait_for_function('()=>{const n=__atlas.world.arcsData().length,o=window.__n;window.__n=n;return n>0&&n===o}', polling=600, timeout=30000)
    news_arcs = pg.evaluate('()=>__atlas.world.arcsData().length')
    news_mk = pg.evaluate('()=>!!(__atlas.MK.br&&__atlas.MK.br.visible)')
    ally_mode(pg)
    pg.click('#allyPlay')
    pg.wait_for_timeout(400)
    assert pg.evaluate('()=>__atlas.S.ally.playing') is not None
    pg.select_option('#mode', 'news')
    pg.wait_for_timeout(300)
    assert pg.evaluate('()=>__atlas.S.ally.playing') is None
    assert pg.evaluate('()=>__atlas.world.arcsData().length') == news_arcs
    assert pg.evaluate('()=>!!(__atlas.MK.br&&__atlas.MK.br.visible)') == news_mk
    assert pg.evaluate('()=>__atlas.S.ctab') == 'news'
    assert pg.errors == []
    pg.context.close()


def test_year_slider_updates_counts(browser):
    pg = boot(browser)
    ally_mode(pg)
    pg.evaluate('()=>__atlas.ally.allySetYear(1950)')
    assert pg.inner_text('#allyYr') == '1950'
    assert 'NATO 1' in pg.inner_text('#allyCounts').replace(chr(10), ' ')
    assert 'SCO —' in pg.inner_text('#allyCounts').replace(chr(10), ' ')
    pg.context.close()


# ---------- Task 7: painting ----------
FRAME = '()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))'


def show(pg, ids, year=2026):
    pg.evaluate('([ids,y])=>{const s=__atlas.S.ally.shown;s.clear();ids.forEach(i=>s.add(i));__atlas.ally._refresh();__atlas.ally.allySetYear(y)}', [ids, year])
    pg.evaluate(FRAME)


def pixels(pg, name, half=20):
    return pg.evaluate("""([n,h])=>{const f=__atlas.S.byName[n],[lng,lat]=f.properties.c,M=__atlas.MAP,
      x=Math.round((lng+180)/360*M.W),y=Math.round((90-lat)/180*M.H),d=M.ctx.getImageData(x-h,y-h,2*h,2*h).data,o=[];
      for(let i=0;i<d.length;i+=4)o.push([d[i],d[i+1],d[i+2],d[i+3]]);return o}""", [name, half])


@pytest.fixture(scope='module')
def apage(browser):
    pg = boot(browser)
    ally_mode(pg)
    yield pg
    assert pg.errors == [], pg.errors
    pg.context.close()


def test_stripe_pixels(apage):
    show(apage, ['csto', 'sco'])
    px = [p for p in pixels(apage, 'Kazakhstan') if p[3] > 100]
    red = [p for p in px if p[0] > 200 and p[1] < 115]
    orange = [p for p in px if p[0] > 200 and p[1] > 125]
    assert len(red) > 50 and len(orange) > 50, (len(red), len(orange))


def test_single_fill_colour(apage):
    show(apage, ['nato'])
    p = pixels(apage, 'Poland', 2)[0]
    assert p[2] > p[0] and p[3] > 90, p


def test_partner_outline_only(apage):
    show(apage, ['sco'])
    p = pixels(apage, 'Turkey', 2)[0]
    assert p[3] <= 30, p


def test_hub_arcs(apage):
    show(apage, ['usbi'])
    arcs = apage.evaluate('()=>__atlas.world.arcsData().filter(a=>a.ally).map(a=>a.alpha)')
    assert sorted(arcs) == [.35, .9, .9]
    show(apage, ['nato'])
    assert apage.evaluate('()=>__atlas.world.arcsData().filter(a=>a.ally).length') == 0


def test_year_patch_wrap_fallback(apage):
    show(apage, ['nato'], 2023)
    apage.evaluate('()=>{const s=__atlas.ally._stats;s.full=0;s.region=0}')
    apage.evaluate('()=>__atlas.ally.allySetYear(2024)')
    st = apage.evaluate('()=>__atlas.ally._stats')
    assert st['region'] == 1 and st['full'] == 0 and st['last'] == ['Sweden'], st
    show(apage, ['csto'], 1991)
    apage.evaluate('()=>{const s=__atlas.ally._stats;s.full=0;s.region=0}')
    apage.evaluate('()=>__atlas.ally.allySetYear(1992)')
    apage.evaluate(FRAME)
    st = apage.evaluate('()=>__atlas.ally._stats')
    # Russia crosses the antimeridian: both of its copies are patched instead of the whole layer
    assert st['full'] == 0 and st['region'] >= 2, st
    p = apage.evaluate("""()=>{const M=__atlas.MAP,x=Math.round((-174+180)/360*M.W),y=Math.round((90-66)/180*M.H);
      return [...M.ctx.getImageData(x,y,1,1).data]}""")  # Chukotka, east of 180
    assert p[0] > 150 and p[3] > 90, p


def test_one_mipmap_per_flush(apage):
    show(apage, ['nato', 'sco'], 2016)
    n = apage.evaluate("""async()=>{const gl=__atlas.world.renderer().getContext(),o=gl.generateMipmap;let n=0;
      gl.generateMipmap=function(...a){n++;return o.apply(this,a)};
      try{__atlas.ally.allySetYear(2024);for(let i=0;i<4;i++)await Promise.resolve()}finally{gl.generateMipmap=o}
      return [n,__atlas.ally._stats.last.length]}""")
    assert n[1] == 2 and n[0] <= 1, n


def test_arcs_kept_when_unchanged(apage):
    show(apage, ['usbi'], 2000)
    same = apage.evaluate('()=>{const a=__atlas.world.arcsData();__atlas.ally.allySetYear(2001);return __atlas.world.arcsData()===a}')
    assert same


# ---------- Task 8: group dashboard ----------
def card(pg):
    return pg.inner_text('#card')


def test_dashboard_sections(apage):
    apage.evaluate('()=>openGroup("nato")')
    t = card(apage)
    for h in ['COMBINED', 'WHAT THE STATUSES MEAN', 'MEMBERSHIP OVER TIME', 'SOURCES', 'FOUNDED 1949']:
        assert h in t, h
    assert apage.inner_text('#sidehead') == 'GROUP'
    assert apage.evaluate('()=>__atlas.S.ally.sel') == 'nato'


def test_status_section_only_used(apage):
    apage.evaluate('()=>openGroup("nato")')
    assert apage.eval_on_selector_all('#card .ast b', 'e=>e.map(x=>x.textContent)') == ['Member']
    apage.evaluate('()=>openGroup("sco")')
    rows = apage.eval_on_selector_all('#card .ast', 'e=>e.map(x=>x.innerText)')
    assert [r.split(chr(10))[0] for r in rows] == ['Member', 'Observer', 'Dialogue partner'], rows
    assert 'SCO dialogue partner meaning.' in rows[2] and 'Default observer meaning.' in rows[1]


def test_totals_no_nan_and_missing_listed(apage):
    d = json.loads(json.dumps(FIX))
    d['groups'][0]['members'].append({'n': 'Monaco', 'status': 'member', 'from': '2000', 'to': None, 'src': 'https://a'})
    apage.evaluate('d=>__atlas.ally._setData(d)', d)
    apage.evaluate('()=>openGroup("nato")')
    apage.wait_for_function('()=>!document.querySelector("#card").textContent.includes("Loading economy")')
    apage.evaluate('()=>openGroup("nato")')
    t = card(apage)
    assert 'NaN' not in t and 'undefined' not in t
    assert apage.evaluate('()=>allyTotals(__atlas.ally.allyGroup("nato")).missing.mil.includes("Monaco")')
    assert any('Monaco' in x for x in apage.eval_on_selector_all('#card .tl small', 'e=>e.map(x=>x.textContent)') if 'excludes' in x)
    apage.evaluate('d=>__atlas.ally._setData(d)', FIX)


def test_au_psc_and_hub_treaties(apage):
    apage.evaluate('()=>openGroup("au")')
    assert apage.eval_on_selector_all('#card .psc', 'e=>e.length') == 12
    assert '3 of 15 seats' in card(apage)
    apage.evaluate('()=>openGroup("usbi")')
    tr = apage.eval_on_selector_all('#card .trt', 'e=>e.map(x=>x.innerText)')
    assert len(tr) == 2 and '1951' in tr[0] and '1960' in tr[1], tr


def test_chart_follows_global_year(apage):
    apage.evaluate('()=>{__atlas.ally.allySetYear(2026);openGroup("nato");__atlas.ally.allySetYear(1980)}')
    fut = apage.eval_on_selector_all('#card .yrrow', 'e=>e.map(x=>[+x.firstElementChild.textContent,x.classList.contains("fut")])')
    assert fut and all(f == (y > 1980) for y, f in fut), fut
    assert apage.evaluate('()=>document.querySelector("#card canvas.chart").width') > 0


def test_close_clears_group(apage):
    apage.evaluate('()=>openGroup("nato")')
    apage.click('#close')
    assert apage.evaluate('()=>__atlas.S.ally.sel') is None


def test_alliances_failed_load(apage):
    apage.evaluate('()=>__atlas.ally._setData({groups:[],territories:{},failed:true})')
    assert 'No information' in apage.text_content('#list')
    apage.evaluate('d=>__atlas.ally._setData(d)', FIX)


# ---------- Task 9: country panel Alliances tab ----------
def tab(pg, name, year=2026):
    pg.evaluate('([n,y])=>{__atlas.ally.allySetYear(y);__atlas.S.ctab="alliances";openCountry(n,false)}', [name, year])
    pg.wait_for_function('()=>!document.querySelector("#card").textContent.includes("Loading alliances")')
    return pg.inner_text('#card')


def test_tab_present_all_modes(browser):
    pg = boot(browser)
    pg.evaluate('()=>openCountry("Turkey",false)')
    assert pg.eval_on_selector_all('#card [data-tab]', 'e=>e.map(x=>x.dataset.tab)') == ['news', 'economy', 'politics', 'alliances', 'sanctions', 'conflict', 'trade', 'resources', 'demographics', 'un']
    pg.click('#card [data-tab="alliances"]')
    pg.wait_for_function('()=>document.querySelectorAll("#card .amem").length>0', timeout=20000)
    assert pg.errors == []
    pg.context.close()


def test_turkey_rows(apage):
    tab(apage, 'Turkey')
    rows = apage.eval_on_selector_all('#card .amem', 'e=>e.map(x=>x.innerText)')
    nato = [r for r in rows if r.startswith('NATO')]
    sco = [r for r in rows if r.startswith('SCO')]
    assert nato and 'Member' in nato[0] and 'since 1952' in nato[0], rows
    assert sco and 'Dialogue partner' in sco[0] and 'SCO dialogue partner meaning.' in sco[0], rows


def test_former_memberships(apage):
    t = tab(apage, 'Uzbekistan')
    assert 'FORMER' in t
    past = apage.eval_on_selector_all('#card .amem.past', 'e=>e.map(x=>x.innerText)')
    assert any(p.startswith('CSTO') and '1992–1999' in p for p in past), past


def test_territory_note(apage):
    t = tab(apage, 'Greenland')
    assert 'Territory of Denmark' in t
    assert "Territories are shown with their sovereign state; a treaty's coverage of a territory can differ." in t
    assert any(r.startswith('NATO') for r in apage.eval_on_selector_all('#card .amem', 'e=>e.map(x=>x.innerText)'))


def test_no_memberships_copy(apage):
    assert 'Not a member of any group ATLAS tracks.' in tab(apage, 'Switzerland')


def test_tab_follows_year(apage):
    assert 'NATO' in tab(apage, 'Poland', 2026)
    apage.evaluate('()=>__atlas.ally.allySetYear(1990)')
    assert 'Not a member of any group ATLAS tracks.' in apage.inner_text('#card')


def test_group_link_opens_dashboard(apage):
    tab(apage, 'Turkey')
    apage.click('#card [data-ally-g="nato"]')
    assert apage.inner_text('#sidehead') == 'GROUP'
    assert apage.evaluate('()=>__atlas.S.ally.sel') == 'nato'


def test_dashboard_no_sideways_scroll_on_phone(browser):
    d = json.loads(json.dumps(FIX))
    d['groups'][0]['purposeSrc'] = 'https://en.wikipedia.org/wiki/Member_states_of_the_North_Atlantic_Treaty_Organization_and_more'
    pg = boot(browser, vp={'width': 375, 'height': 812}, data=d)
    pg.evaluate('async()=>{await __atlas.ally.loadAlly();openGroup("nato")}')
    assert pg.inner_text('#sidehead') == 'GROUP'
    sw, cw = pg.evaluate('()=>{const c=document.querySelector("#card");return [c.scrollWidth,c.clientWidth]}')
    assert sw <= cw, (sw, cw)
    pg.context.close()


# ---------- final review fixes ----------
def test_click_survives_year_step(apage):
    show(apage, ['nato'], 1960)
    apage.evaluate('()=>__atlas.S.ally.shown.delete("aukus")')
    apage.evaluate('()=>__atlas.ally._refresh()')
    b = apage.locator('#list [data-ally-t="aukus"]').bounding_box()
    apage.mouse.move(b['x'] + b['width'] / 2, b['y'] + b['height'] / 2)
    apage.mouse.down()
    apage.evaluate('()=>__atlas.ally.allySetYear(1961)')  # a step with no membership change
    apage.mouse.up()
    assert apage.evaluate('()=>__atlas.S.ally.shown.has("aukus")')
    assert 'AS OF 1961' in apage.inner_text('#list .allyhd')


def test_tab_click_survives_year_step(apage):
    tab(apage, 'Turkey', 1960)
    b = apage.locator('#card [data-tab="news"]').bounding_box()
    apage.mouse.move(b['x'] + b['width'] / 2, b['y'] + b['height'] / 2)
    apage.mouse.down()
    apage.evaluate('()=>__atlas.ally.allySetYear(1961)')
    apage.mouse.up()
    assert apage.evaluate('()=>__atlas.S.ctab') == 'news'
    apage.evaluate('()=>{__atlas.S.ctab="alliances"}')


def test_psc_none_sourced_shows_no_information(apage):
    d = json.loads(json.dumps(FIX))
    d['groups'][5]['psc'] = []
    apage.evaluate('d=>__atlas.ally._setData(d)', d)
    apage.evaluate('()=>openGroup("au")')
    t = apage.text_content('#card')
    assert 'PEACE AND SECURITY COUNCIL' in t and 'No information' in t
    apage.evaluate('d=>__atlas.ally._setData(d)', FIX)


def test_tab_group_link_switches_to_alliances_with_only_that_group(browser):
    pg = boot(browser)
    pg.evaluate('()=>{__atlas.S.ctab="alliances";openCountry("Turkey",false)}')
    pg.wait_for_function('()=>document.querySelector("#card [data-ally-g=\'sco\']")', timeout=20000)
    pg.click('#card [data-ally-g="sco"]')
    assert pg.evaluate('()=>__atlas.S.mode') == 'ally'
    assert pg.input_value('#mode') == 'ally'
    assert pg.evaluate('()=>[...__atlas.S.ally.shown]') == ['sco']
    assert pg.evaluate('()=>JSON.parse(localStorage.getItem("atlas-ally"))') == ['sco']
    assert pg.inner_text('#sidehead') == 'GROUP' and pg.evaluate('()=>__atlas.S.ally.sel') == 'sco'
    pg.evaluate(FRAME)
    assert [p for p in pixels(pg, 'Poland', 2) if p[3] > 90] == []  # NATO no longer painted
    assert pg.errors == []
    pg.context.close()


def test_tab_group_link_in_alliances_mode_isolates(apage):
    show(apage, ['nato', 'csto', 'sco'])
    tab(apage, 'Turkey')
    apage.click('#card [data-ally-g="nato"]')
    assert apage.evaluate('()=>[...__atlas.S.ally.shown]') == ['nato']
    assert apage.evaluate('()=>[...document.querySelectorAll("#list [data-ally-t][aria-pressed=true]")].map(b=>b.dataset.allyT)') == ['nato']


def test_group_dashboard_keeps_globe_centred(apage):
    apage.evaluate('()=>{__atlas.S.ctab="alliances";openCountry("Turkey",false)}')
    with_country = apage.evaluate('()=>__atlas.world.globeOffset()')
    apage.evaluate('()=>openGroup("nato")')
    assert apage.evaluate('()=>__atlas.world.globeOffset()') == with_country
    apage.click('#close')
    assert apage.evaluate('()=>__atlas.world.globeOffset()') != with_country


def test_country_label_white_unless_news_overlay(browser):
    pg = boot(browser, storage=[['atlas-ovl', '0']])
    pg.wait_for_function('()=>__atlas.S.heat&&Object.keys(__atlas.S.heat).length')
    n = pg.evaluate('()=>Object.keys(__atlas.S.heat)[0]')
    bg = lambda: pg.evaluate('()=>getComputedStyle(document.querySelector(".tag .n")).backgroundColor')
    pg.evaluate('n=>openCountry(n,false)', n)
    pg.wait_for_selector('.tag .n')  # globe.gl attaches the label on its next render
    assert bg() == 'rgb(255, 255, 255)'
    pg.evaluate('()=>document.querySelector("[data-ov]").click()')
    assert bg() != 'rgb(255, 255, 255)'
    pg.evaluate('()=>setMode("econ")')
    assert bg() == 'rgb(255, 255, 255)'
    pg.evaluate('()=>setMode("news")')
    pg.evaluate('()=>document.querySelector("[data-ov]").click()')
    assert bg() == 'rgb(255, 255, 255)'
    assert pg.errors == [], pg.errors
    pg.context.close()
