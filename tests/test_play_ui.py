"""Briefing playback (PLAY in index.html): what it picks, how it cuts captions, that only the focused story shows, the controls, every way
of leaving it, and that the page comes back as it was. The stories below are made up.
Needs the local server: python -m http.server 8765 --directory site. GLOBE_GL=<globe.gl.min.js> serves a local globe.gl."""
import json
import pathlib

import pytest
from playwright.sync_api import sync_playwright

URL = 'http://localhost:8765/index.html'
ARGS = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']
NEWS = json.loads((pathlib.Path(__file__).resolve().parent.parent / 'site/data/news.json').read_text(encoding='utf-8'))
TEXT = ('Test sentence one about the U.S. Senate and Dr. Example is short. The second test sentence is a good deal longer, with several clauses, '
        'and it keeps going so that it can only be shown in pieces; this part comes after a semicolon, and then it ends. Third one.')


def story(id, cat, level, lat, lng, countries, **kw):
    return {'id': id, 'cat': cat, 'level': level, 'lat': lat, 'lng': lng, 'countries': countries, 'headline': f'Made-up headline {id}', 'place': f'Place {id}',
            'summary': TEXT, 'why': 'Test.', 'sources': [{'name': 'Test Source A', 'url': 'https://example.com/a'}, {'name': 'Test Source B', 'url': 'https://example.com/b'}],
            'thread': [], 'conflict': [], 'space': False, **kw}


DAY1 = [story('kyiv', 'conflict', 3, 50.45, 30.52, ['Ukraine', 'Russia'], conflict=['ua']), story('kyiv2', 'diplomacy', 2, 50.46, 30.6, ['Ukraine'], conflict=['ua']),
        story('gaza', 'conflict', 3, 31.5, 34.47, ['Palestine', 'Israel']), story('lima', 'other', 2, -13.4, -70.4, ['Peru']),
        story('orbit', 'other', 2, 10, 60, ['United States', 'Russia'], space=True), story('paris', 'elections', 2, 48.86, 2.35, ['France']),
        story('paris2', 'trade', 2, 48.86, 2.35, ['France', 'China']), story('fiji', 'diplomacy', 1, -18, 178, ['Fiji']),
        story('tokyo', 'trade', 1, 35.7, 139.7, ['Japan']), story('oslo', 'other', 1, 59.9, 10.7, ['Norway']), story('lagos', 'conflict', 1, 6.5, 3.4, ['Nigeria'])]
DAY2 = [story('old1', 'conflict', 3, 15.4, 44.2, ['Yemen']), story('old2', 'trade', 2, 1.3, 103.8, ['Singapore'])]
SAVED = {**NEWS, 'days': [{'date': '2026-12-23', 'stories': DAY1}, {'date': '2026-12-22', 'stories': DAY2}]}


@pytest.fixture(scope='module')
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(args=ARGS)
        yield b
        b.close()


def boot(browser, vp=(1440, 900), **kw):
    ctx = browser.new_context(viewport={'width': vp[0], 'height': vp[1]}, **kw)
    pg = ctx.new_page()
    pg.route('**/fonts.g*/**', lambda r: r.abort())
    pg.route('**/data/news.json', lambda r: r.fulfill(body=json.dumps(SAVED), content_type='application/json'))
    pg.errors = []
    pg.on('pageerror', lambda e: pg.errors.append(str(e)))
    pg.goto(URL)
    pg.wait_for_function('__atlas.S.booted&&__atlas.MK.br', timeout=90000)
    pg.wait_for_timeout(3500)  # the boot fly-in
    return pg


@pytest.fixture(scope='module')
def desk(browser):
    pg = boot(browser)
    yield pg
    assert pg.errors == [], pg.errors
    pg.context.close()


@pytest.fixture
def page(desk):
    """the same page for every desktop test, back in News mode with nothing selected"""
    desk.evaluate('''()=>{const A=__atlas;A.play.stop();A.S.on=new Set(['conflict','diplomacy','trade','elections','other']);A.setMode('news');A.closeSide();document.querySelector('#callast').disabled=false;if(A.S.day)document.querySelector('#callast').click();
     if(A.S.ov)document.querySelector('[data-ov]').click();A.world.pointOfView({lat:20,lng:10,altitude:2.2},0);A.world.controls().autoRotate=false}''')
    yield desk
    assert desk.errors == [], desk.errors


def start(pg, i=None):
    pg.click('#playb')
    if i is not None:
        go(pg, i)


def go(pg, i):
    pg.evaluate(f'__atlas.play.go({i})')
    lit(pg)


def lit(pg):
    pg.wait_for_function('__atlas.play.lit&&!__atlas.play.fl', timeout=60000)


st = lambda pg, x: pg.evaluate(f'(()=>{{const A=__atlas,S=A.S,P=A.play;return {x}}})()')
IDS = 'P.list.map(s=>s.id)'


def on_ids(pg):
    return st(pg, 'A.MK.L.filter(m=>m.on).map(m=>m.s.id)')


def test_button_and_pick(page):
    assert page.is_visible('#playb') and 'OVERVIEW' in page.text_content('#playb')
    ids = st(page, "P.pick(S.news.days[0].stories).map(s=>s.id)")
    assert len(ids) == 8
    assert ids[:2] == ['kyiv', 'gaza']                        # importance order is kept
    assert {'lima', 'orbit', 'paris'} <= set(ids)             # near-duplicates wait until every other bigger story is in
    assert '8 stories' in page.text_content('#playb small')
    one = st(page, "P.pick([S.news.days[0].stories[0]]).length")
    assert one == 1 and st(page, 'P.pick([]).length') == 0
    page.evaluate("__atlas.setMode('econ')")
    assert not page.is_visible('#playb')


def test_near_duplicates_lose_to_other_stories(page):
    ids = st(page, "P.pick(S.news.days[0].stories.filter(s=>s.level>1),5).map(s=>s.id)")
    assert ids == ['kyiv', 'gaza', 'paris', 'orbit', 'lima'] or set(ids) == {'kyiv', 'gaza', 'paris', 'orbit', 'lima'}


def test_captions_keep_the_text(page):
    for m in (60, 130, 190):
        c = page.evaluate('([t,m])=>__atlas.play.chunks(t,m)', [TEXT, m])
        assert ' '.join(c) == TEXT and all(len(x) <= m for x in c), c
    assert page.evaluate('t=>__atlas.play.chunks(t,70)', TEXT)[0].startswith('Test sentence one about the U.S. Senate and Dr. Example')
    assert page.evaluate("__atlas.play.chunks('',100)") == []
    assert page.evaluate("__atlas.play.chunks('x'.repeat(250),100)") == ['x' * 100, 'x' * 100, 'x' * 50]
    it = page.evaluate('()=>__atlas.play.item(__atlas.S.news.days[0].stories[0])')
    d = [b - a for a, b in zip(it['at'], it['at'][1:] + [it['end']])]
    assert it['at'][0] >= 2.8 and all(2.3 <= x <= 9.7 for x in d)


def test_filters_decide_what_plays(page):
    page.click('#filters [data-k=conflict]')
    start(page)
    assert not {'kyiv', 'gaza', 'lagos'} & set(st(page, IDS))
    assert 'from the topics you have switched on' in page.text_content('#play .plx')
    page.keyboard.press('Escape')
    assert page.get_attribute('#filters [data-k=conflict]', 'aria-pressed') == 'false'


def test_broadcast_shows_one_story(page):
    start(page)
    assert page.text_content('#play .plcat') == 'Daily briefing' and '8 top stories of 11' in page.text_content('#play .plx')
    page.keyboard.press(' ')
    for s in ('header', 'footer', '#brief', '#legend'):
        page.wait_for_selector(s, state='hidden', timeout=10000)  # they fade out
    page.wait_for_function('!__atlas.MK.L.some(m=>m.on)', timeout=20000)
    page.keyboard.press(' ')
    go(page, 0)
    page.wait_for_function('__atlas.MK.L.filter(m=>m.on).length===1', timeout=20000)
    assert on_ids(page) == ['kyiv'] and st(page, 'S.story.id') == 'kyiv' and not st(page, 'A.world.controls().autoRotate')
    assert not st(page, "document.querySelector('#side').classList.contains('open')")
    assert page.text_content('#play .plcat') == 'Conflict & security' and page.text_content('#play .plp') == 'Place kyiv'
    assert page.text_content('#play .pln') == '1 / 8' and page.text_content('#play .plt') == 'Made-up headline kyiv'
    assert page.text_content('#play .pls') == 'Sources: Test Source A · Test Source B'
    assert st(page, "A.ARC.list.length") > 0 and st(page, "A.ARC.list.every(a=>a.s.id==='kyiv')")
    # captions follow the clock; the live region keeps the one announcement
    said = page.text_content('#play .sr')
    seen = []
    for k in range(st(page, 'P.it[0].ch.length')):
        page.evaluate(f'()=>{{const P=__atlas.play;P.t=P.it[0].at[{k}]+.01;P.show()}}')
        seen.append(page.text_content('#play .plx p'))
    assert ' '.join(seen) == TEXT and page.text_content('#play .sr') == said and 'Story 1 of 8' in said
    go(page, 1)
    page.wait_for_function("__atlas.MK.L.filter(m=>m.on).map(m=>m.s.id).join()==='gaza'", timeout=20000)


def test_only_patches_between_stories(page):
    start(page, 0)
    page.wait_for_timeout(2500)
    page.evaluate('''()=>{const x=__atlas.MAP.ctx,f=x.clearRect;window.__full=0;window.__part=0;x.clearRect=function(a,b,w,h){w>=4096&&h>=2048?__full++:__part++;return f.call(this,a,b,w,h)}}''')
    for i in (1, 2, 3, 0):
        go(page, i)
        page.wait_for_timeout(2600)
    full, part = page.evaluate('[__full,__part]')
    page.evaluate('delete __atlas.MAP.ctx.clearRect')
    assert full == 0 and part > 4


def test_countries_on_both_map_edges_get_two_small_patches(page):
    """every point of the country is still inside a patch (both copies), and no patch is as wide as the world"""
    got = page.evaluate('''async()=>{const A=__atlas,x=A.MAP.ctx,f=CanvasRenderingContext2D.prototype.clearRect,out={};
      for(const n of ['United States','Russia','New Zealand','Fiji']){const R=[];x.clearRect=function(a,b,w,h){R.push([a,b,w,h]);return f.call(this,a,b,w,h)};A.play.patch([n]);await 0;await 0;
       const g=A.S.byName[n].geometry,P=g.type==='Polygon'?[g.coordinates]:g.coordinates;let miss=0;
       for(const p of P)for(const [lng,lat] of p[0])for(const d of [-360,0,360]){const X=(lng+d+180)/360*4096,Y=(90-lat)/180*2048;if(X>=0&&X<=4096&&!R.some(r=>X>=r[0]&&X<=r[0]+r[2]&&Y>=r[1]&&Y<=r[1]+r[3]))miss++}
       out[n]=[miss,Math.max(...R.map(r=>r[2])),R.length]}delete x.clearRect;return out}''')
    for n, (miss, wide, k) in got.items():
        assert miss == 0 and wide < 2100 and k >= 2, (n, got[n])


def test_shading_follows_and_goes_out(page):
    alpha = '''n=>{const A=__atlas,[lng,lat]=A.S.byName[n].properties.c;return A.MAP.ctx.getImageData((lng+180)/360*4096|0,(90-lat)/180*2048|0,1,1).data[3]}'''
    start(page, 0)
    i = st(page, IDS).index('lima')
    go(page, i)
    page.wait_for_timeout(3000)
    assert page.evaluate(alpha, 'Peru') > 0 and page.evaluate(alpha, 'Ukraine') == 0
    page.keyboard.press('Escape')
    page.wait_for_timeout(300)
    assert page.evaluate(alpha, 'Peru') == 0


def test_runs_through_to_the_end_and_replays(page):
    start(page)
    n = st(page, 'P.it.length')
    page.evaluate('()=>{const P=__atlas.play;P.fl=null;P.t=P.end}')
    page.wait_for_function('__atlas.play.i===0', timeout=20000)
    page.evaluate(f'__atlas.play.go({n - 1})')
    page.evaluate('()=>{const P=__atlas.play;P.fl=null;P.t=P.end}')
    page.wait_for_function(f'__atlas.play.i==={n}', timeout=20000)
    assert page.text_content('#play .plcat') == 'End of briefing' and st(page, 'S.story') is None
    page.wait_for_function('!__atlas.play.raf', timeout=30000)      # nothing keeps running on the closing card
    page.click('#play [data-pl=play]')
    assert st(page, 'P.i') == 0 and st(page, 'P.paused') is False


def test_keyboard(page):
    start(page)
    page.keyboard.press('ArrowRight')
    assert st(page, 'P.i') == 0
    page.keyboard.press('ArrowRight')
    page.keyboard.press('ArrowLeft')
    assert st(page, 'P.i') == 0
    page.keyboard.press(' ')
    assert st(page, 'P.paused') is True and 'PAUSED' in page.text_content('#play .plst')
    lit(page)
    page.wait_for_function('!__atlas.play.raf')
    t = st(page, 'P.t')
    page.wait_for_timeout(700)
    assert st(page, 'P.t') == t
    page.keyboard.press('ArrowRight')          # stepping while paused stays paused and shows the first caption
    assert st(page, 'P.paused') is True and page.text_content('#play .plx p') == st(page, 'P.it[1].ch[0]')
    page.keyboard.press(' ')
    assert st(page, 'P.paused') is False and st(page, 'P.on()') is True
    page.keyboard.press('Escape')
    assert st(page, 'P.on()') is False and st(page, 'S.play') is None and not page.is_visible('#play') and page.is_visible('header')
    assert st(page, 'document.activeElement.id') == 'playb'


def test_exit_puts_everything_back(page):
    page.click('[data-ov]')
    page.evaluate("()=>{const A=__atlas;A.openStory(A.S.news.days[0].stories.find(s=>s.id==='paris'),false);A.world.pointOfView({lat:33,lng:-20,altitude:1.9},0)}")
    start(page, 2)
    assert st(page, 'S.ov') is False
    page.click('#play [data-pl=exit]')
    page.wait_for_timeout(1800)
    assert st(page, '[S.ov,S.story.id,S.day,S.on.size,S.country]') == [True, 'paris', 0, 5, None]
    assert st(page, "document.querySelector('#side').classList.contains('open')") and 'Made-up headline paris' in page.text_content('#card')
    p = st(page, 'A.world.pointOfView()')
    assert abs(p['lat'] - 33) < 1 and abs(p['lng'] + 20) < 1 and abs(p['altitude'] - 1.9) < .05
    page.wait_for_function('__atlas.MK.L.filter(m=>m.on).length>2', timeout=20000)
    # a country selection too
    page.evaluate("__atlas.openCountry('Kenya',false)")
    start(page, 0)
    assert st(page, 'S.country') is None
    page.keyboard.press('Escape')
    assert st(page, 'S.country') == 'Kenya' and page.text_content('#sidehead') == 'COUNTRY'


def test_headline_opens_the_story(page):
    start(page, 1)
    page.click('#play .plt')
    assert st(page, 'S.play') is None and st(page, 'S.story.id') == 'gaza' and page.is_visible('#side')
    page.wait_for_timeout(1800)
    assert page.is_visible('#close')


@pytest.mark.parametrize('act,after', [
    ("A.setMode('wp')", "S.mode==='wp'&&S.story===null"), ("A.FIND.pick('Kenya')", "S.country==='Kenya'&&S.story===null"),
    ("A.openStory(S.news.days[0].stories[3],true)", "S.story.id==='lima'"), ("A.closeSide()", "S.story===null"),
    ("document.querySelector('#cal').hidden=false||A.setMode('conf')", "S.mode==='conf'")])
def test_interruptions_leave_cleanly(page, act, after):
    start(page, 0)
    page.evaluate(f'()=>{{const A=__atlas,S=A.S;{act}}}')
    assert st(page, 'S.play') is None and not page.is_visible('#play') and st(page, 'P.raf') == 0 and st(page, after)
    assert not st(page, "document.body.classList.contains('play')")
    page.wait_for_timeout(500)
    assert page.is_visible('header') and st(page, "document.body.classList.contains('playx')") is False


def test_day_change_and_live_news(page):
    page.evaluate("()=>{document.querySelector('#cal').hidden=true;document.querySelector('#day').click();document.querySelector('[data-cal=\"2026-12-22\"]').click()}")
    assert st(page, 'S.day') == 1
    start(page, 1)
    assert st(page, IDS) == ['old1', 'old2'] and page.text_content('#play .pln') == '2 / 2'
    # a new day arrives while playing: the list and the day on screen stay
    page.evaluate("()=>{const S=__atlas.S,d=S.news.days[S.day];S.news.days=[{date:'2026-12-24',stories:[]},...S.news.days];S.day=S.news.days.indexOf(d)}")
    page.evaluate('__atlas.play.go(0)')
    assert page.text_content('#play .plt') == 'Made-up headline old1' and st(page, 'S.day') == 2
    page.evaluate("()=>{const S=__atlas.S;S.news.days.shift();S.day=1}")
    page.evaluate("()=>{document.querySelector('#cal').hidden=true;document.querySelector('#day').click();document.querySelector('#callast').click()}")  # a day picked in the calendar ends it
    assert st(page, '[S.play,S.day]') == [None, 0]


def test_hidden_tab_pauses_and_resumes(page):
    start(page, 0)
    page.evaluate("()=>{Object.defineProperty(document,'hidden',{get:()=>window.__hid,configurable:true});window.__hid=true;document.dispatchEvent(new Event('visibilitychange'))}")
    t = st(page, 'P.t')
    page.wait_for_timeout(1500)
    assert st(page, 'P.paused') is True and st(page, 'P.t') == t
    page.evaluate("()=>{window.__hid=false;document.dispatchEvent(new Event('visibilitychange'))}")
    assert st(page, 'P.paused') is False and st(page, 'P.t') - t < 1
    page.keyboard.press(' ')                                            # paused by the user: stays paused
    page.evaluate("()=>{for(const h of [true,false]){window.__hid=h;document.dispatchEvent(new Event('visibilitychange'))}}")
    assert st(page, 'P.paused') is True
    page.evaluate('delete document.hidden')


def test_globe_drag_click_and_wheel(page):
    start(page, 1)
    x, y = 720, 300
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 60, y, steps=4)
    page.mouse.up()
    assert st(page, 'P.paused') is True and st(page, 'P.moved') is True and st(page, 'P.i') == 1
    page.wait_for_timeout(500)
    page.keyboard.press(' ')
    lit(page)
    p, to = st(page, 'A.world.pointOfView()'), st(page, 'P.to')
    assert abs(p['lng'] - to['lng']) < 1.5 and abs(p['lat'] - to['lat']) < 1.5
    page.mouse.click(900, 480)                                          # a click on the globe: pause, not a country
    page.wait_for_function('__atlas.play.paused', timeout=10000)
    assert st(page, 'S.country') is None
    page.mouse.wheel(0, -100)
    page.keyboard.press(' ')
    lit(page)
    mx, my = page.evaluate("()=>{const M=__atlas.MK;return M.scr(M.L.find(m=>m.s.id==='gaza'))}")
    page.mouse.click(mx, my)                                            # a click on the marker opens the story
    page.wait_for_function('!__atlas.S.play', timeout=10000)
    page.wait_for_timeout(600)
    assert st(page, 'S.story&&S.story.id') == 'gaza'


def test_orbit_and_same_place(page):
    start(page)
    ids = st(page, IDS)
    go(page, ids.index('orbit'))
    page.wait_for_function("__atlas.MK.L.filter(m=>m.on).map(m=>m.s.id).join()==='orbit'", timeout=20000)
    page.evaluate("()=>{const P=__atlas.play,S=__atlas.S,D=S.news.days[0].stories;P.list=['paris','paris2'].map(i=>D.find(s=>s.id===i));P.build();P.go(0)}")
    lit(page)
    page.evaluate('__atlas.play.go(1)')
    assert st(page, 'P.fl&&P.fl.dur') < 1.6
    lit(page)
    page.wait_for_function("__atlas.MK.L.filter(m=>m.on).map(m=>m.s.id).join()==='paris2'", timeout=20000)


def test_compare_ends_playback(page):
    page.evaluate("()=>{const P=__atlas.S.cmp.pins;P.push({n:'Kenya',c:0,i:'KEN'},{n:'Ghana',c:1,i:'GHA'});__atlas.openCountry('Togo',false);__atlas.closeSide()}")
    start(page, 0)
    page.evaluate("()=>{const b=document.createElement('button');b.dataset.cmpo='';document.body.append(b);b.click();b.remove()}")
    assert st(page, '[S.play,S.cmp.open]') == [None, True]
    page.evaluate("()=>{__atlas.closeSide();__atlas.S.cmp.pins.length=0;localStorage.removeItem('atlas-cmp')}")


def test_reduced_motion_cuts(browser):
    pg = boot(browser, reduced_motion='reduce')
    start(pg)
    pg.evaluate('__atlas.play.go(1)')
    p, to = st(pg, 'A.world.pointOfView()'), st(pg, 'P.to')
    assert st(pg, 'P.fl') is None and st(pg, 'P.lit') is True and abs(p['lat'] - to['lat']) < 1 and abs(p['lng'] - to['lng']) < 1
    pg.keyboard.press('Escape')
    assert pg.errors == []
    pg.context.close()


def inside(pg):
    """caption box and its buttons are on screen, and the focused marker is above the box"""
    b = pg.evaluate("()=>{const r=document.querySelector('#play .plc').getBoundingClientRect();return [r.left,r.top,r.right,r.bottom,innerWidth,innerHeight]}")
    assert b[0] >= 0 and b[2] <= b[4] and b[3] <= b[5] and b[1] > 40, b
    x, y = pg.evaluate('()=>{const M=__atlas.MK;return M.scr(M.L.find(m=>m.s===__atlas.S.play.s))}')
    assert 0 < x < b[4] and 0 < y < b[1], (x, y, b)


def test_phone(browser):
    pg = boot(browser, (390, 844), has_touch=True, is_mobile=True)
    assert pg.is_visible('#playb')
    pg.tap('#playb')
    n = st(pg, 'P.it.length')
    for i in range(n):
        go(pg, i)
        pg.evaluate('()=>{const P=__atlas.play;P.t=P.it[P.i].at[0]+.01;P.show()}')
        pg.wait_for_timeout(500)
        inside(pg)
    go(pg, 2)
    pg.touchscreen.tap(360, 200)
    pg.wait_for_function('__atlas.play.i===3', timeout=10000)
    lit(pg)
    pg.touchscreen.tap(30, 200)
    pg.wait_for_function('__atlas.play.i===2', timeout=10000)
    lit(pg)
    pg.touchscreen.tap(150, 110)
    pg.wait_for_function('__atlas.play.paused', timeout=10000)
    pg.tap('#play [data-pl=play]')
    assert st(pg, 'P.paused') is False
    pg.set_viewport_size({'width': 844, 'height': 390})                 # rotation: framed again
    pg.wait_for_timeout(200)
    lit(pg)
    pg.wait_for_timeout(400)
    inside(pg)
    pg.tap('#play [data-pl=exit]')
    assert st(pg, 'S.play') is None and pg.errors == []
    pg.context.close()
