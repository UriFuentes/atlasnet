"""Boot power-on (BOOT in index.html): the interface comes online after the loading screen, text types behind a caret, any input
ends it, the page is never changed by it, and the start screen is always News on the newest briefing.
Needs the local server: python -m http.server 8765 --directory site. Two layouts: `-k desktop`, `-k phone`."""
import json
import pathlib
import pytest
from playwright.sync_api import sync_playwright

URL = 'http://localhost:8765/index.html'
ARGS = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']
NEWS = json.loads((pathlib.Path(__file__).resolve().parent.parent / 'site/data/news.json').read_text(encoding='utf-8'))
DESK = {'viewport': {'width': 1440, 'height': 900}}
PHONE = {'viewport': {'width': 390, 'height': 844}, 'is_mobile': True, 'has_touch': True}
HTML = '()=>["header","#brief","#legend","footer","#cmptray"].map(s=>document.querySelector(s).outerHTML.replace(/\\d\\d:\\d\\d/g,"T"))'
RECTS = '''()=>["header *","#brief *","#legend *"].flatMap(s=>[...document.querySelectorAll(s)]).map(e=>{const r=e.getBoundingClientRect();
 return [r.x,r.y,r.width,r.height].map(Math.round).join()})'''
# stop the clock and drive the sequence by hand to t seconds, so slow software frames don't matter
SEEK = '''t=>{const B=__atlas.boot;cancelAnimationFrame(B.raf);clearTimeout(B.tm);for(const a of B.an){a.pause();a.currentTime=t*1000}
 B.t0=document.timeline.currentTime-t*1000;B.tick();cancelAnimationFrame(B.raf)}'''
VISIBLE = '''s=>[...document.querySelectorAll(s)].map(e=>+getComputedStyle(e).opacity)'''


@pytest.fixture(scope='module')
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(args=ARGS)
        yield b
        b.close()


def boot(browser, layout=DESK, fx=True, storage=(), hold=True, **kw):
    pg = browser.new_context(boot_fx=fx, **layout, **kw).new_page()
    pg.errors = []
    pg.on('pageerror', lambda e: pg.errors.append(str(e)))
    for k, v in storage:
        pg.add_init_script(f'localStorage.setItem({json.dumps(k)},{json.dumps(v)})')
    if fx and hold:  # freeze at t = 0 as soon as the sequence starts
        pg.add_init_script('''addEventListener('DOMContentLoaded',()=>{const i=setInterval(()=>{const B=window.__atlas&&__atlas.boot;
          if(!B||!B.on||B.an.some(a=>a.startTime===null))return;clearInterval(i);(%s)(0);window.__held=true},5)})''' % SEEK)
    pg.goto(URL)
    pg.wait_for_function('window.__held' if fx and hold else 'window.__atlas&&__atlas.S.booted', timeout=90000)
    return pg


def done(pg):
    assert pg.evaluate('''()=>[__atlas.boot.on,!!document.querySelector("#bootfx"),CSS.highlights.has("boottype"),
      document.getAnimations().filter(a=>!(a instanceof CSSAnimation||a instanceof CSSTransition)).length]''') == [False, False, False, 0]


@pytest.mark.parametrize('layout', [pytest.param(DESK, id='desktop'), pytest.param(PHONE, id='phone')])
def test_page_is_untouched_and_comes_online(browser, layout):
    plain = boot(browser, layout, fx=False)
    assert plain.evaluate('()=>[__atlas.boot.on,!!document.querySelector("#bootfx")]') == [False, False]
    want, rects = plain.evaluate(HTML), plain.evaluate(RECTS)
    plain.context.close()
    pg = boot(browser, layout)
    # nothing is on yet, but the page (and so a screen reader) already has all of it, in its final place
    assert pg.evaluate(VISIBLE, '.brand b,#briefhead,#legend>.btn,.tlabel,#mode') == [0] * 5
    assert pg.evaluate(HTML) == want and pg.evaluate(RECTS) == rects
    assert pg.evaluate('()=>__atlas.boot.fx.getAttribute("aria-hidden")') == 'true'
    # half-way: some elements on, some still to come, a caret at work, and still the same page
    pg.evaluate(SEEK, 1.3)
    assert pg.evaluate(VISIBLE, 'header,#brief,.brand b') == [1, 1, 1]
    x = pg.evaluate('()=>__atlas.boot.tx.map(x=>[x.i,x.len,+getComputedStyle(x.c).opacity])')
    assert any(0 < i < n and o == 1 for i, n, o in x)
    assert pg.evaluate(HTML) == want and pg.evaluate(RECTS) == rects
    assert 1500 < pg.evaluate('__atlas.boot.ms') < 3600
    pg.evaluate('()=>__atlas.boot.finish()')
    done(pg)
    assert pg.evaluate(HTML) == want and pg.evaluate(RECTS) == rects
    assert set(pg.evaluate(VISIBLE, 'header,#brief,.brand b,#list>.item,#legend>*,.tlabel,#track')) == {1}
    assert pg.errors == []
    pg.context.close()


def test_ends_by_itself(browser):
    pg = boot(browser, hold=False)
    pg.wait_for_function('!__atlas.boot.on', timeout=30000)
    done(pg)
    assert pg.errors == []
    pg.context.close()


def test_text_is_hidden_from_the_caret_on(browser):
    pg = boot(browser)
    pg.evaluate(SEEK, 1.0)
    # a typing text's hidden range starts at its caret, and the caret sits on the first hidden letter
    r = pg.evaluate('''()=>{const x=__atlas.boot.tx.find(x=>x.i>0&&x.i<x.len),c=x.c.getBoundingClientRect(),q=document.createRange();
      q.setStart(x.r.startContainer,x.r.startOffset);q.setEnd(x.r.startContainer,x.r.startOffset+1);const b=q.getBoundingClientRect();
      return [__atlas.boot.hl.has(x.r),Math.abs(c.left-b.left)<1.5,c.top>=b.top-3&&c.bottom<=b.bottom+3]}''')
    assert r == [True, True, True]
    pg.context.close()


@pytest.mark.parametrize('act', ['click', 'key', 'wheel', 'select', 'script click'])
def test_any_input_ends_it_and_still_works_desktop(browser, act):
    pg = boot(browser)
    pg.evaluate(SEEK, .3)
    if act == 'click':  # a row that isn't on yet
        pg.click('#list .item:nth-child(2)')
        assert pg.evaluate('()=>__atlas.S.story.id===document.querySelector("#list .item:nth-child(2)").dataset.id')
        assert pg.evaluate('()=>__atlas.boot.on&&__atlas.boot.el.id==="stt"')  # what runs now is the story title's own power-on
        assert set(pg.evaluate(VISIBLE, '.brand b,#list>.item.on,.tlabel')) == {1}
        pg.wait_for_function('()=>!__atlas.boot.on', timeout=15000)
    elif act == 'key':
        pg.focus('#gear')
        pg.keyboard.press('Enter')
        assert pg.is_visible('#settings')
    elif act == 'wheel':
        pg.mouse.move(170, 600)
        pg.mouse.wheel(0, 200)
        pg.wait_for_function('document.querySelector("#list").scrollTop>0', timeout=10000)
    elif act == 'select':
        pg.select_option('#mode', 'econ')
        assert pg.evaluate('__atlas.S.mode') == 'econ'
    else:
        pg.evaluate('()=>document.querySelector("[data-ov]").click()')
        assert pg.evaluate('__atlas.S.ov') is True
    done(pg)
    assert pg.errors == []
    pg.context.close()


def test_tap_ends_it_and_still_works_phone(browser):
    pg = boot(browser, PHONE)
    pg.evaluate(SEEK, .3)
    pg.tap('#briefhead')
    assert pg.evaluate('()=>document.querySelector("#brief").classList.contains("up")')
    done(pg)
    pg.context.close()


def test_rerender_during_the_sequence(browser):
    """a list or clock drawn anew half-way shows its new text at once"""
    pg = boot(browser)
    pg.evaluate(SEEK, 1.6)
    pg.evaluate('()=>{document.querySelector("#utc").textContent="11:11";__atlas.setMode("econ");__atlas.setMode("news")}')
    pg.evaluate(SEEK, 1.9)
    assert set(pg.evaluate(VISIBLE, '#list>.item')) == {1}
    # texts that were replaced hide nothing, and those whose turn had come are dropped
    assert pg.evaluate('()=>__atlas.boot.tx.every(x=>x.N.every(o=>o.n.isConnected)||x.r.collapsed&&x.i<0)')
    pg.evaluate('()=>__atlas.boot.finish()')
    done(pg)
    assert pg.text_content('#utc') == '11:11' and pg.errors == []
    pg.context.close()


def test_markers_wait_for_the_interface_and_a_skip_frees_them(browser):
    pg = boot(browser)
    pg.wait_for_function('__atlas.MK.L.some(m=>m.on)', timeout=20000)
    # the first lock-on comes no sooner than 1.3 s after the sequence was set up; the queue is what MK.GAP makes of it
    assert pg.evaluate('()=>__atlas.MK.next>=1.3')
    pg.evaluate('()=>{const M=__atlas.MK;for(const m of M.L)if(m.on)m.t0=M.now()+30;M.next=M.now()+60;__atlas.boot.skip()}')
    pg.wait_for_function('()=>{const M=__atlas.MK;return M.L.every(m=>m.t0<M.now()+5)&&M.next<M.now()+5}', timeout=20000)
    pg.context.close()


def test_reduced_motion_is_a_plain_fade(browser):
    pg = boot(browser, hold=False, reduced_motion='reduce')
    assert pg.evaluate('()=>[!!document.querySelector("#bootfx"),__atlas.boot.tx.length,CSS.highlights.has("boottype")]') == [False, 0, False]
    pg.wait_for_function('!__atlas.boot.on', timeout=20000)
    done(pg)
    pg.context.close()


def test_sound_only_when_switched_on(browser):
    pg = boot(browser, hold=False)
    pg.wait_for_function('!__atlas.boot.on', timeout=30000)
    pg.evaluate('()=>{window.__n=0;const c=__atlas.RV.click;__atlas.RV.click=(...a)=>{__n++;c(...a)}}')
    pg.evaluate('()=>__atlas.boot.play()')
    pg.wait_for_function('!__atlas.boot.on', timeout=30000)
    assert pg.evaluate('__n') == 0
    pg.evaluate('()=>document.querySelector("#snd").click()')
    pg.evaluate('()=>__atlas.boot.play()')
    pg.wait_for_function('!__atlas.boot.on', timeout=30000)
    assert pg.evaluate('__n') > 3 and pg.errors == []
    pg.context.close()


@pytest.mark.parametrize('layout', [pytest.param(DESK, id='desktop'), pytest.param(PHONE, id='phone')])
def test_always_starts_on_the_newest_news(browser, layout):
    saved = [('atlas-mode', 'econ'), ('atlas-ind', 'gdp'), ('atlas-rel', json.dumps({'a': 'France', 'b': 'Germany'})), ('atlas-res', 'gas'),
             ('atlas-cmp', json.dumps([{'n': 'France', 'c': 0}, {'n': 'Germany', 'c': 1}]))]
    pg = boot(browser, layout, fx=False, storage=saved)
    state = '()=>[__atlas.S.mode,document.querySelector("#mode").value,__atlas.S.day,__atlas.sideOn(),__atlas.S.cmp.open,document.querySelector("#ind").hidden]'
    assert pg.evaluate(state) == ['news', 'news', 0, False, False, True]
    assert pg.text_content('#briefhead').startswith('DAILY BRIEFING')
    # also after a reload from another mode
    pg.select_option('#mode', 'ally')
    pg.reload()
    pg.wait_for_function('window.__atlas&&__atlas.S.booted', timeout=90000)
    assert pg.evaluate(state) == ['news', 'news', 0, False, False, True]
    assert pg.errors == []
    pg.context.close()
