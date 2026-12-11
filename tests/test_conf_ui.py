"""Conflict mode tests. Needs the local server: python -m http.server 8765 --directory site (preview 'atlas')."""
import json

import pytest
from playwright.sync_api import sync_playwright

URL = 'http://localhost:8765/index.html'
ARGS = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']
FRAME = '()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))'
S = 'https://src.example/'


def side(i, role, *parties, basis=True):
    return {'id': i, 'role': role, 'basis': 'Basis text' if basis else None, 'basisSrc': S + 'basis' if basis else None,
            'parties': [{'name': p, 'n': p if p in ('Ukraine', 'Russia') else None, 'kind': 'state' if p in ('Ukraine', 'Russia') else 'armed group', 'src': S} for p in parties]}


def conflict(id_, name, tier, countries, deaths, start, sides, centre, **kw):
    c = {'id': id_, 'name': name, 'tier': tier, 'type': 'intrastate', 'ucdp': None, 'countries': countries, 'centre': centre,
         'tierBasis': {'deaths': deaths, 'period': '2025', 'src': S + 'ucdp'},
         'start': {'date': start, 'label': 'start label', 'src': S}, 'summary': f'{name} summary.', 'summarySrc': [S],
         'sides': sides, 'backers': [], 'support': [], 'casualties': [],
         'control': {'method': 'none', 'rest': None, 'shares': []}, 'sources': [S + 'one']}
    c.update(kw)
    return c


FIX = {'updated': '2026-12-06', 'month': '2026-12', 'tierDefs': {}, 'ended': [], 'conflicts': [
    conflict('russia-ukraine', 'Russia–Ukraine war', 'war', ['Ukraine', 'Russia'], 94741, '2022-02-24',
             [side('a', 'blue', 'Ukraine'), side('b', 'red', 'Russia')], [35.0, 48.5], type='interstate',
             backers=[{'n': 'North Korea', 'side': 'b', 'kind': 'troops', 'from': '2024-10', 'to': None, 'src': S + 'nk'}],
             support=[{'n': 'Iran', 'side': 'b', 'kind': 'arms', 'alleged': True, 'src': S + 'ir'}],
             casualties=[{'type': 'battle_deaths', 'value': 94741, 'low': None, 'high': None, 'period': '2025', 'asOf': None, 'srcName': 'UCDP', 'src': S + 'u'},
                         {'type': 'civilians_killed', 'value': 14000, 'low': None, 'high': None, 'period': 'since 2022-02-24', 'asOf': '2026-11-30', 'srcName': 'UN OHCHR', 'src': S + 'oh'},
                         {'type': 'killed_total', 'value': None, 'low': 7000, 'high': None, 'period': 'since 2017', 'asOf': None, 'srcName': 'Low only', 'src': S + 'lo'}],
             control={'method': 'polygon', 'asOf': '2026-11-30', 'rest': 'a', 'restSrc': S, 'srcName': 'Map source', 'src': S + 'map', 'licence': 'CC BY 4.0',
                      'shares': [{'side': 'b', 'of': 'Ukraine', 'pct': 19.2, 'computed': True}]}),
    conflict('sudan-war', 'Sudan civil war', 'war', ['Sudan'], 12269, '2023-04-15',
             [side('a', 'blue', 'Sudanese Armed Forces'), side('b', 'red', 'Rapid Support Forces')], [30.0, 15.0],
             control={'method': 'admin1', 'asOf': '2026-11-20', 'rest': 'a', 'restSrc': S, 'srcName': 'Admin source', 'src': S + 'adm', 'licence': None, 'shares': []}),
    conflict('nigeria-is', 'Nigeria: Islamic State', 'minor', ['Nigeria'], 600, '2015',
             [side('a', 'grey1', 'Government of Nigeria', basis=False), side('b', 'grey2', 'IS West Africa', basis=False)], [13.0, 12.0]),
    conflict('cyprus', 'Cyprus', 'frozen', ['Cyprus'], None, '1974',
             [side('a', 'blue', 'Cyprus'), side('b', 'red', 'Turkey')], [33.4, 35.2], type='occupation'),
]}
# a box in eastern Ukraine (lng 36-39, lat 47-49.5), rings in 1/100 degree, delta-encoded
CTL = {'q': 100,
       'russia-ukraine': {'asOf': '2026-11-30', 'src': S + 'map', 'areas': [{'side': 'b', 'kind': 'held', 'rings': [[3600, 4700, 300, 0, 0, 250, -300, 0]]}]},
       'sudan-war': {'asOf': '2026-11-20', 'src': S + 'adm', 'regionFiles': ['SDN'], 'areas': [{'side': 'b', 'kind': 'held', 'regions': ['SD-DS']}]}}
NEWS_STORY = {'id': 'kyiv-strikes', 'cat': 'conflict', 'level': 3, 'place': 'Kyiv, Ukraine', 'lat': 50.45, 'lng': 30.52,
              'countries': ['Ukraine', 'Russia'], 'headline': 'Strikes hit Kyiv', 'summary': 's', 'why': 'w',
              'sources': [{'name': 'Src', 'url': S}], 'space': False, 'thread': [], 'conflict': ['russia-ukraine']}
STALE_STORY = dict(NEWS_STORY, id='stale', headline='Stale tag story', conflict=['gone'], lat=10.0, lng=10.0)
NEWS = {'updated': '2026-12-06', 'note': '', 'days': [{'date': '2026-12-03', 'stories': [NEWS_STORY, STALE_STORY]}]}


@pytest.fixture(scope='module')
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(args=ARGS)
        yield b
        b.close()


SDN_REGIONS = {'type': 'FeatureCollection', 'features': [
    {'type': 'Feature', 'properties': {'id': 'SD-DS', 'n': 'South Darfur', 'c': [24.5, 11]},
     'geometry': {'type': 'Polygon', 'coordinates': [[[22.5, 9], [27, 9], [27, 13], [22.5, 13], [22.5, 9]]]}},
    {'type': 'Feature', 'properties': {'id': 'SD-KH', 'n': 'Khartoum', 'c': [32.7, 15.9]},
     'geometry': {'type': 'Polygon', 'coordinates': [[[31.5, 15], [34, 15], [34, 16.8], [31.5, 16.8], [31.5, 15]]]}}]}


def boot(browser, conf=FIX, ctl=CTL, news=NEWS, vp=None):
    ctx = browser.new_context(viewport=vp or {'width': 1440, 'height': 900})
    pg = ctx.new_page()

    def serve(route, body):
        if body is None:
            route.fulfill(status=404, body='')
        else:
            route.fulfill(body=json.dumps(body), content_type='application/json')
    pg.route('**/data/conflicts.json', lambda r: serve(r, conf))
    pg.route('**/data/conflicts/control.json', lambda r: serve(r, ctl))
    pg.route('**/data/regions/SDN.json', lambda r: serve(r, SDN_REGIONS))  # the build prunes unused region files
    if news is not None:
        pg.route('**/data/news.json', lambda r: serve(r, news))
    pg.errors = []
    pg.on('pageerror', lambda e: pg.errors.append(str(e)))
    pg.goto(URL)
    pg.wait_for_function('document.querySelector("#boot")&&document.querySelector("#boot").classList.contains("gone")', timeout=90000)
    return pg


@pytest.fixture(scope='module')
def page(browser):
    pg = boot(browser)
    yield pg
    assert pg.errors == [], pg.errors
    pg.context.close()


def mode(pg, m):
    pg.evaluate('m=>__atlas.S.mode!==m&&(document.querySelector("#mode").value=m,document.querySelector("#mode").dispatchEvent(new Event("change")))', m)
    if m == 'conf':
        pg.wait_for_function('__atlas.conf.loaded()')
    pg.evaluate(FRAME)
    pg.evaluate(FRAME)


def px(pg, lng, lat):
    """RGBA of the colour layer at a longitude/latitude."""
    return pg.evaluate("""([lng,lat])=>{const M=__atlas.MAP,x=Math.round((lng+180)/360*M.W),y=Math.round((90-lat)/180*M.H);
      return [...M.ctx.getImageData(x,y,1,1).data]}""", [lng, lat])


# ---------- Task 7: mode, list, tier fill ----------
def test_mode_option(page):
    assert page.evaluate('[...document.querySelectorAll("#mode option")].some(o=>o.value==="conf"&&o.textContent==="Conflict")')


def test_list_groups(page):
    mode(page, 'conf')
    heads = page.evaluate('[...document.querySelectorAll("#list .aset")].map(e=>e.textContent)')
    assert heads == ['WAR', 'MINOR ARMED CONFLICT', 'FROZEN / OCCUPATION']
    assert '4 ACTIVE · DEC 2026' in page.inner_text('#bdate')
    ids = page.evaluate('[...document.querySelectorAll("#list [data-conf]")].map(e=>e.dataset.conf)')
    assert ids == ['russia-ukraine', 'sudan-war', 'nigeria-is', 'cyprus']


def test_dur(page):
    assert page.evaluate('__atlas.conf.confDur("2022-02-24",new Date("2026-12-06"))') == {'y': 4, 'm': 9}
    assert page.evaluate('__atlas.conf.confDurText("1974",new Date("2026-12-06"),false)') == '52 y'
    assert page.evaluate('__atlas.conf.confDurText("2026-12-03",new Date("2026-12-06"),false)') == '0 m'
    assert page.evaluate('__atlas.conf.confDurText("2022-02-24",new Date("2026-12-06"),true)') == '4y 9m'


def test_tier_fill(page):
    mode(page, 'conf')
    page.evaluate('__atlas.conf.deselect()')
    page.evaluate(FRAME)
    war, minor = px(page, 29.77, 15.42), px(page, 7.88, 9.07)
    assert war[0] > 200 and war[3] > 150, war
    assert minor[3] < war[3] and minor[3] > 40, (minor, war)


def test_load_failure(browser):
    pg = boot(browser, conf=None)
    mode(pg, 'conf')
    assert 'No information' in pg.text_content('#list')
    assert pg.errors == [], pg.errors
    pg.context.close()


# ---------- Task 8: selection ----------
def select(pg, cid):
    pg.evaluate('id=>__atlas.conf.open(id,false)', cid)
    pg.wait_for_function('id=>__atlas.conf.state().sel===id&&__atlas.conf.state().areasReady', arg=cid)
    pg.evaluate(FRAME)
    pg.evaluate(FRAME)


def blueish(p):
    return p[2] > p[0] + 40 and p[3] > 60


def redish(p):
    return p[0] > p[2] + 40 and p[3] > 60


def test_select_paints_sides(page):
    mode(page, 'conf')
    select(page, 'russia-ukraine')
    assert blueish(px(page, 25.0, 49.5)), px(page, 25.0, 49.5)
    assert redish(px(page, 37.5, 48.2)), px(page, 37.5, 48.2)
    assert redish(px(page, 88.38, 59.47)), px(page, 88.38, 59.47)


def test_wrap_full_repaint(page):
    mode(page, 'conf')
    select(page, 'russia-ukraine')
    assert page.evaluate('__atlas.conf.state().last') == 'full'
    select(page, 'sudan-war')
    assert page.evaluate('__atlas.conf.state().last') == 'region'
    assert page.evaluate('__atlas.conf._stats.rects') == 1  # one union patch, not one per province (each repaints every conflict)


def test_admin1_paint(page):
    mode(page, 'conf')
    select(page, 'sudan-war')
    assert redish(px(page, 24.43, 10.897)), px(page, 24.43, 10.897)
    assert blueish(px(page, 32.729, 15.957)), px(page, 32.729, 15.957)


def test_control_missing(browser):
    pg = boot(browser, ctl=None)
    mode(pg, 'conf')
    select(pg, 'sudan-war')
    p = px(pg, 24.43, 10.897)
    assert abs(p[0] - p[2]) < 20 and p[3] > 10, p
    assert pg.errors == [], pg.errors
    pg.context.close()


def test_backer_arcs(page):
    mode(page, 'conf')
    select(page, 'russia-ukraine')
    arcs = page.evaluate('__atlas.world.arcsData().filter(a=>a.conf).map(a=>a.lbl)')
    assert len(arcs) == 1 and 'North Korea' in arcs[0]


def test_mode_switch_clears(page):
    mode(page, 'conf')
    select(page, 'russia-ukraine')
    mode(page, 'news')
    assert page.evaluate('__atlas.S.conf.sel') is None
    assert page.evaluate('__atlas.world.arcsData().filter(a=>a.conf).length') == 0
    assert page.evaluate('document.querySelector("#sidehead").textContent') != 'CONFLICT' or not page.evaluate('document.querySelector("#side").classList.contains("open")')


def test_deselect_returns_tier_fill(page):
    mode(page, 'conf')
    select(page, 'russia-ukraine')
    page.evaluate('__atlas.conf.deselect()')
    page.evaluate(FRAME)
    page.evaluate(FRAME)
    p = px(page, 25.0, 49.5)
    assert p[0] > 200 and not blueish(p), p


# ---------- Task 9: dossier, news links, country tab ----------
def card(pg):
    return pg.text_content('#card')


def test_card_sections(page):
    mode(page, 'conf')
    select(page, 'russia-ukraine')
    t = card(page)
    pos = [t.find(k) for k in ('SIDES', 'CONTROL', 'CASUALTIES', 'RELATED NEWS', 'SOURCES')]
    assert all(p >= 0 for p in pos) and pos == sorted(pos), pos
    assert 'UCDP' in t and 'UN OHCHR' in t and 'since 24 Feb 2022' in t
    assert 'North Korea' in t and 'Basis text' in t
    assert 'at least 7,000' in t and 'null' not in t and 'undefined' not in t


def test_control_no_information(browser):
    pg = boot(browser, ctl=None)
    mode(pg, 'conf')
    select(pg, 'sudan-war')
    t = card(pg)
    i = t.find('CONTROL')
    assert 'No information' in t[i:i + 200], t[i:i + 200]
    pg.context.close()


def test_story_link(page):
    mode(page, 'news')
    page.evaluate('__atlas.openStory(__atlas.S.news.days[0].stories.find(s=>s.id==="kyiv-strikes"),false)')
    link = page.locator('#card [data-conf-go]')
    assert link.count() == 1 and 'Russia–Ukraine war' in link.inner_text()
    link.click()
    page.wait_for_function('__atlas.S.mode==="conf"&&__atlas.S.conf.sel==="russia-ukraine"')


def test_stale_story_link_hidden(page):
    mode(page, 'conf')
    mode(page, 'news')
    page.evaluate('__atlas.openStory(__atlas.S.news.days[0].stories.find(s=>s.id==="stale"),false)')
    assert page.locator('#card [data-conf-go]').count() == 0


def test_related_news(page):
    mode(page, 'conf')
    select(page, 'russia-ukraine')
    assert 'Strikes hit Kyiv' in card(page)
    page.locator('#card [data-conf-story]').first.click()
    page.wait_for_function('__atlas.S.mode==="news"&&__atlas.S.story&&__atlas.S.story.id==="kyiv-strikes"')


def test_country_tab(page):
    mode(page, 'conf')
    page.evaluate('()=>{__atlas.S.ctab="conflict";__atlas.openCountry("North Korea",false)}')
    t = card(page)
    assert 'Russia–Ukraine war' in t and 'backer (troops)' in t
    page.evaluate('()=>__atlas.openCountry("Brazil",false)')
    assert 'No information' in card(page)


def test_alleged_marked(page):
    mode(page, 'conf')
    select(page, 'russia-ukraine')
    assert '(alleged)' in card(page)


def test_party_state_keeps_side_colour_without_control(browser):
    """Fighting states always show their side colour, even with no sourced control map (Uriel, 11 Dec 2026)."""
    import copy
    fx = copy.deepcopy(FIX)
    ru = next(c for c in fx['conflicts'] if c['id'] == 'russia-ukraine')
    ru['control'] = {'method': 'none', 'asOf': None, 'rest': None, 'restSrc': None, 'srcName': None, 'src': None, 'licence': None, 'shares': []}
    ru['countries'] = ['Ukraine', 'Russia', 'Belarus']  # Belarus: listed, not fighting
    ctl = {k: v for k, v in CTL.items() if k != 'russia-ukraine'}
    pg = boot(browser, conf=fx, ctl=ctl)
    mode(pg, 'conf')
    select(pg, 'russia-ukraine')
    assert blueish(px(pg, 31.0, 49.0))   # Ukraine
    assert redish(px(pg, 40.0, 55.0))    # Russia
    p = px(pg, 28.0, 53.5)               # Belarus: grey
    assert abs(p[0] - p[2]) < 20 and p[3] > 10, p
    pg.context.close()


def test_unknown_roles_get_a_fixed_colour_pair(page):
    mode(page, 'conf')
    cols = page.evaluate("""()=>{const c=__atlas.conf.data().byId['nigeria-is'];
      return [__atlas.conf.sideCol(c,c.sides[0]),__atlas.conf.sideCol(c,c.sides[1]),__atlas.conf.sideCol(c,c.sides[0])]}""")
    a, b, again = cols
    assert a != b and a == again
    # red and blue mean aggressor/defender in this mode: an unknown-role side never uses either
    used = page.evaluate("""()=>{const o=new Set();for(let i=0;i<60;i++){const c={id:'c'+i,sides:[{role:'grey1'},{role:'grey2'}]};
      o.add(__atlas.conf.sideCol(c,c.sides[0]));o.add(__atlas.conf.sideCol(c,c.sides[1]))}return [...o]}""")
    assert not {x.lower() for x in used} & {'#ff4d4d', '#3d8bff'}, used
    assert all(x.lower() not in ('#c8ced6', '#7d8792') for x in (a, b))  # not grey
    select(page, 'nigeria-is')
    tops = page.evaluate('[...document.querySelectorAll("#card .cside")].map(e=>getComputedStyle(e).borderTopColor)')
    hexrgb = lambda h: 'rgb(%d, %d, %d)' % tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
    assert tops == [hexrgb(a), hexrgb(b)]
    p = px(page, 8.0, 10.0)  # Nigeria: the fixture's parties are not states, so it is listed but not fighting -> grey
    assert abs(p[0] - p[2]) < 20 and p[3] > 10, p


def test_dossier_counts_as_open_side_and_escape_closes(page):
    mode(page, 'conf')
    select(page, 'russia-ukraine')
    assert page.evaluate('__atlas.sideOn()') is True
    page.keyboard.press('Escape')
    page.wait_for_timeout(200)
    assert page.evaluate('__atlas.S.conf.sel') is None
