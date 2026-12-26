"""Name tag entrance (TAG in index.html): the boxes slide open and shut, the coordinate digits spin and lock one by one, the name types itself, and the temporary speed
slider in Settings. Needs the local server: python -m http.server 8765 --directory site (GLOBE_GL: see conftest.py).
Two layouts: `-k desktop`, `-k phone`."""
import re
import pytest
from playwright.sync_api import sync_playwright

URL = 'http://localhost:8765/index.html'
ARGS = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']
DESK = {'viewport': {'width': 1440, 'height': 900}}
PHONE = {'viewport': {'width': 390, 'height': 844}, 'is_mobile': True, 'has_touch': True}
LAYOUTS = [pytest.param(DESK, id='desktop'), pytest.param(PHONE, id='phone')]
USA = '38.90°N 77.04°W'
# hold the clock and move it by hand to t seconds, so slow software frames don't matter
SEEK = '''t=>{const T=__atlas.TAG;cancelAnimationFrame(T.raf);T.t=t;T.sp=1;if(T.el)T.draw();
 const c=T.c||{},n=T.n||{};return {run:!!T.el,c:c.textContent,n:n.textContent,lock:T.el?c.firstChild.data:c.textContent,typed:T.el?n.firstChild.data:n.textContent,
 w:[c.offsetWidth,n.offsetWidth]}}'''


@pytest.fixture(scope='module')
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(args=ARGS)
        yield b
        b.close()


def boot(browser, layout=DESK, storage=None, **kw):
    pg = browser.new_context(**layout, **kw).new_page()
    pg.errors = []
    pg.on('pageerror', lambda e: pg.errors.append(str(e)))
    if storage is not None:
        pg.add_init_script(f"localStorage.setItem('atlas-tagspeed','{storage}')")
    pg.goto(URL)
    pg.wait_for_function('window.__atlas&&__atlas.S.booted', timeout=90000)
    pg.evaluate('()=>{__atlas.world.controls().autoRotate=false}')
    return pg


def select(pg, name='United States'):
    pg.evaluate('n=>__atlas.openCountry(n,true)', name)
    pg.wait_for_function('()=>document.querySelector(".tag .c")', timeout=30000)


@pytest.mark.parametrize('layout', LAYOUTS)
def test_digits_lock_one_by_one_and_the_name_types(browser, layout):
    pg = boot(browser, layout)
    select(pg)
    pg.evaluate(SEEK, 0)  # spinning digits look like locked ones
    assert pg.evaluate('()=>{const c=e=>getComputedStyle(e).color;return c(document.querySelector(".tag .c i"))===c(document.querySelector(".tag .c"))}')
    seen = [pg.evaluate(SEEK, .02 * i) for i in range(80)]
    run = [s for s in seen if s['run']]
    digits = [len(re.findall(r'\d', s['lock'])) for s in run]
    assert digits[0] == 0 and digits == sorted(digits) and set(digits) == set(range(8))  # 0..7 of 8 locked while it runs, no step skipped
    for s in run:
        assert USA.startswith(s['lock']) and re.sub(r'\d', '0', s['c']) == re.sub(r'\d', '0', USA)
        assert s['n'] == 'UNITED STATES' and s['n'].startswith(s['typed'])
    typed = [len(s['typed']) for s in run]
    assert typed[0] == 0 and typed == sorted(typed) and len(set(typed)) == 14
    # every digit still spinning shows another number at each step
    a, b = run[0]['c'], run[1]['c']
    assert all(x != y for x, y in zip(a, b) if x.isdigit())
    end = seen[-1]
    assert (end['run'], end['c'], end['n']) == (False, USA, 'UNITED STATES')
    assert len({tuple(s['w']) for s in seen}) == 1  # the tag never changes size
    assert pg.evaluate('()=>document.querySelectorAll(".tag i").length') == 0
    assert pg.errors == []
    pg.context.close()


def test_plays_by_itself_even_from_behind_the_globe(browser):
    pg = boot(browser)
    pg.evaluate('()=>__atlas.world.pointOfView({lat:38,lng:-77,altitude:2.2},0)')
    pg.wait_for_timeout(500)
    # without a camera flight Australia stays behind the globe, and its tag waits
    pg.evaluate('()=>__atlas.openCountry("Australia")')
    pg.wait_for_timeout(1500)
    assert pg.evaluate('()=>[!!__atlas.TAG.el,__atlas.TAG.on]') == [True, False]
    pg.evaluate('()=>__atlas.world.pointOfView({lat:-30,lng:149,altitude:2.2},0)')
    pg.wait_for_function('()=>!__atlas.TAG.el', timeout=30000)
    assert pg.evaluate('()=>[__atlas.TAG.on,document.querySelector(".tag .n").textContent]') == [True, 'AUSTRALIA']
    pg.context.close()


def test_changing_or_closing_the_country_stops_it(browser):
    pg = boot(browser)
    select(pg)
    pg.evaluate('()=>__atlas.openCountry("France",true)')
    pg.wait_for_function('()=>!__atlas.TAG.el&&document.querySelector(".tag .n")?.textContent==="FRANCE"', timeout=30000)
    pg.wait_for_function('()=>!__atlas.TAG.outs.length', timeout=30000)
    pg.wait_for_timeout(300)
    assert pg.evaluate('()=>[...document.querySelectorAll(".tag .n")].map(e=>e.textContent)') == ['FRANCE']
    pg.evaluate('()=>{__atlas.openCountry("Japan",true);__atlas.closeSide()}')
    pg.wait_for_function('()=>!__atlas.TAG.el', timeout=10000)
    assert pg.errors == []
    pg.context.close()


def test_reduced_motion_shows_the_tag_at_once(browser):
    pg = boot(browser, reduced_motion='reduce')
    select(pg)
    assert pg.evaluate('()=>[!!__atlas.TAG.el,document.querySelector(".tag .c").textContent]') == [False, USA]
    pg.evaluate('()=>__atlas.closeSide()')  # and it goes at once
    assert pg.evaluate('()=>__atlas.world.htmlElementsData().length') == 0
    pg.context.close()


# how much of each box is hidden at its right side, in %
CLIP = '''el=>[...el.children].map(e=>e.style.clipPath?+e.style.clipPath.match(/inset\\(0(?:px)? ([\\d.]+)%/)[1]:0)'''
# act, then read the tag's boxes every frame until nothing moves any more: [coordinates, name, name text, tags on the globe]
WATCH = f'''act=>new Promise(done=>{{const T=__atlas.TAG,clip={CLIP},el=T.d.el,L=[];T.speed=.25;act==='close'?__atlas.closeSide():act==='replay'?T.replay():__atlas.openCountry(act,false);
 const f=()=>{{if(el.isConnected)L.push([...clip(el),el.querySelector('.n').textContent,__atlas.world.htmlElementsData().length]);
  if(act==='replay'?T.el:T.outs.length)requestAnimationFrame(f);else{{T.speed=1;requestAnimationFrame(()=>requestAnimationFrame(()=>done(L)))}}}};f()}})'''


@pytest.mark.parametrize('layout', LAYOUTS)
def test_boxes_slide_open_and_shut(browser, layout):
    pg = boot(browser, layout)
    select(pg)
    clips = []
    for i in range(20):
        pg.evaluate(SEEK, .02 * i)
        clips.append(pg.evaluate(f'()=>({CLIP})(__atlas.TAG.d.el)'))
    c, n = [x[0] for x in clips], [x[1] for x in clips]
    assert c[0] == n[0] == 100 and c[-1] == n[-1] == 0  # shut, then fully open
    assert c == sorted(c, reverse=True) and n == sorted(n, reverse=True) and all(a <= b for a, b in clips) and c[5] < n[5]  # coordinates lead
    pg.evaluate('()=>{const T=__atlas.TAG;T.stop();T.last=performance.now()}')
    pg.wait_for_timeout(2500)  # the camera has arrived
    # a replay slides the finished tag shut before it comes in again
    r = pg.evaluate(WATCH, 'replay')
    k = next(i for i, x in enumerate(r) if x[:2] == [100, 100])
    assert 0 < k < len(r) - 1 and all(x[2] == 'UNITED STATES' for x in r) and r[-1][:2] == [0, 0]
    # closing the country keeps the tag until both boxes are shut, then it leaves the globe
    r = pg.evaluate(WATCH, 'close')
    c, n = [x[0] for x in r], [x[1] for x in r]
    assert len(set(c)) > 3 and c == sorted(c) and n == sorted(n) and all(a <= b for a, b in zip(c, n)) and r[0][3] == 1
    assert pg.evaluate('()=>[__atlas.world.htmlElementsData().length,__atlas.TAG.outs.length,document.querySelectorAll(".tag").length]') == [0, 0, 0]
    assert pg.errors == []
    pg.context.close()


def test_switching_overlaps_and_the_same_place_swaps(browser):
    pg = boot(browser)
    select(pg)
    pg.wait_for_function('()=>!__atlas.TAG.el', timeout=30000)
    pg.wait_for_timeout(2500)
    r = pg.evaluate(WATCH, 'Mexico')  # the old tag slides shut while the new one opens
    assert r[0][3] == 2 and r[0][2] == 'UNITED STATES' and len(r) > 3
    assert pg.evaluate('()=>__atlas.world.htmlElementsData().map(d=>d.el.querySelector(".n").textContent)') == ['MEXICO']
    pg.wait_for_function('()=>!__atlas.TAG.el', timeout=30000)
    # closed and picked again at once: one tag, not two on top of each other
    assert pg.evaluate('()=>{__atlas.closeSide();const a=__atlas.TAG.outs.length;__atlas.openCountry("Mexico");return [a,__atlas.TAG.outs.length,__atlas.world.htmlElementsData().length]}') == [1, 0, 1]
    pg.wait_for_function('()=>!__atlas.TAG.el', timeout=30000)
    # cut short while it comes in: it shuts from where it was, with the text it had
    pg.evaluate('()=>__atlas.TAG.replay()')
    pg.evaluate(SEEK, .15)
    a = pg.evaluate(f'()=>({CLIP})(__atlas.TAG.d.el)')
    r = pg.evaluate(WATCH, 'close')
    assert 0 < a[0] < a[1] < 100 and abs(r[0][0] - a[0]) < .2 and abs(r[0][1] - a[1]) < .2
    assert pg.errors == []
    pg.context.close()


@pytest.mark.parametrize('layout', LAYOUTS)
def test_speed_slider(browser, layout):
    pg = boot(browser, layout)
    pg.click('#gear')
    assert pg.text_content('#tagspeedv') == '1.00×' and pg.is_disabled('#tagreplay')
    pg.keyboard.press('Escape')
    select(pg)
    pg.wait_for_function('()=>!__atlas.TAG.el', timeout=30000)
    pg.wait_for_timeout(2500)  # the camera has arrived
    pg.click('#gear')
    assert pg.is_enabled('#tagreplay')
    b = pg.locator('#settings').bounding_box()
    assert b['x'] >= 0 and b['x'] + b['width'] <= layout['viewport']['width'] and b['y'] + b['height'] <= layout['viewport']['height']
    # a new speed is shown, kept and played at once
    pg.focus('#tagspeed')
    pg.keyboard.press('Home')
    assert pg.text_content('#tagspeedv') == '0.25×' and pg.evaluate('()=>[__atlas.TAG.speed,!!__atlas.TAG.el]') == [.25, True]
    assert pg.evaluate('localStorage.getItem("atlas-tagspeed")') == '0.25'
    # on a phone the popup lies over the tag: it turns see-through while the tag plays
    aside = '()=>document.querySelector("#settings").classList.contains("aside")'
    assert pg.evaluate(aside) == (layout is PHONE)
    pg.keyboard.press('End')
    pg.wait_for_function('()=>!__atlas.TAG.el', timeout=30000)
    assert pg.evaluate(aside) is False
    pg.click('#tagreplay')
    assert pg.evaluate('()=>[__atlas.TAG.speed,!!__atlas.TAG.el]') == [3, True]
    pg.reload()
    pg.wait_for_function('window.__atlas&&__atlas.S.booted', timeout=90000)
    assert pg.evaluate('()=>[__atlas.TAG.speed,document.querySelector("#tagspeed").value]') == [3, '3']
    assert pg.errors == []
    pg.context.close()


def test_a_bad_stored_speed_is_ignored(browser):
    pg = boot(browser, storage='99')
    assert pg.evaluate('()=>[__atlas.TAG.speed,__atlas.S.tagEl||null]') == [1, None]
    pg.context.close()
