"""What selecting a news story does to the map: the other stories fade back, its title comes on in a panel beside it (STT), and the camera takes in all its
countries (storyView), with the Settings switches for the last two. The stories are made up.
Needs the local server: python -m http.server 8765 --directory site. Run `-k desktop`, `-k phone` and `-k views` as separate processes.
SHOTS=<dir> also saves pictures."""
import copy
import json
import os
import pathlib

import pytest
from playwright.sync_api import sync_playwright

URL = 'http://localhost:8765/index.html'
try:
    from browser_gl import ARGS  # the graphics card where there is one
except ImportError:
    ARGS = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']
NEWS = json.loads((pathlib.Path(__file__).resolve().parent.parent / 'site/data/news.json').read_text(encoding='utf-8'))
SIZES = {'desktop': (1440, 900), 'phone': (390, 844)}


def story(id, cat, level, lat, lng, countries, **kw):
    s = copy.deepcopy(NEWS['days'][0]['stories'][0])
    s.update(id=id, cat=cat, level=level, lat=lat, lng=lng, countries=countries, place=id.title() + ' place', headline='Made-up headline about ' + id,
             thread=[], conflict=[], space=False)
    s.update(kw)
    return s


DAY = [story('kyiv', 'conflict', 3, 50.45, 30.52, ['Ukraine', 'Russia', 'Germany', 'France']), story('gulf', 'trade', 3, 26.57, 56.25, ['Iran', 'United States', 'Qatar']),
       story('brussels', 'diplomacy', 2, 50.88, 4.42, ['Poland', 'United States', 'Russia', 'Ukraine', 'Germany']), story('jerusalem', 'elections', 2, 31.77, 35.21, ['Israel']),
       story('riyadh', 'conflict', 2, 24.7, 46.7, ['Saudi Arabia', 'Yemen', 'Egypt']), story('suva', 'other', 1, -18.1, 178.4, ['Fiji', 'Samoa', 'New Zealand']),
       story('sea', 'other', 1, 0, -150, []), story('orbit', 'other', 1, 40, 20, ['Italy'], space=True)]


@pytest.fixture(scope='module')
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(args=ARGS)
        yield b
        b.close()


def boot(browser, kind='desktop', storage=(), boot_fx=False, **kw):
    w, h = SIZES[kind]
    ctx = browser.new_context(viewport={'width': w, 'height': h}, boot_fx=boot_fx, **(dict(has_touch=True, is_mobile=True) if kind == 'phone' else {}), **kw)
    pg = ctx.new_page()
    pg.route('**/fonts.g*/**', lambda r: r.abort())
    pg.route('**/data/news.json', lambda r: r.fulfill(body=json.dumps({**NEWS, 'days': [{'date': '2026-12-23', 'stories': DAY}]}), content_type='application/json'))
    pg.errors = []
    pg.on('pageerror', lambda e: pg.errors.append(str(e)))
    for k, v in storage:
        pg.add_init_script(f'if(!localStorage.getItem({k!r}))localStorage.setItem({k!r},{v!r})')
    pg.goto(URL)
    pg.wait_for_function('__atlas.S.booted&&__atlas.MK.br', timeout=90000)
    pg.wait_for_timeout(3300)  # the boot fly-in
    pg.evaluate('()=>{const w=__atlas.world;w.controls().autoRotate=false;w.pointOfView({lat:35,lng:35,altitude:2.2},0)}')
    return pg


def pick(pg, id, go=False):
    pg.evaluate('([id,go])=>__atlas.openStory(__atlas.S.news.days[0].stories.find(s=>s.id===id),go)', [id, go])


DIMS = '''()=>Object.fromEntries(__atlas.MK.L.map((m,i)=>[m.s.id,[+__atlas.MK.D[i*4].toFixed(2),m.ri<0?null:+__atlas.MK.RD[m.ri*4].toFixed(2)]]))'''


RECT = "()=>{const e=document.querySelector('#stt'),r=e.getBoundingClientRect();return [r.left,r.top,r.right,r.bottom,getComputedStyle(e).pointerEvents]}"


def dims(pg, sel):
    """waits for the fade, then checks tag and ripple of every story"""
    want = '''sel=>__atlas.MK.L.every((m,i)=>Math.abs(__atlas.MK.D[i*4]-(!sel||m.s.id===sel?1:__atlas.MK.FADE))<1e-4)'''
    pg.wait_for_function(want, arg=sel, timeout=8000)
    for id, (tag, rip) in pg.evaluate(DIMS).items():
        assert tag == (1 if not sel or id == sel else .8) and rip in (None, tag), (id, tag, rip)


@pytest.mark.parametrize('kind', ['desktop'])
def test_select(browser, kind):
    pg = boot(browser, kind)
    panel = pg.locator('#stt')
    dims(pg, None)
    assert panel.is_hidden()
    pick(pg, 'riyadh', True)
    dims(pg, 'riyadh')
    pg.wait_for_function('!__atlas.STT.due')
    assert panel.is_visible() and panel.locator('b').inner_text() == 'Made-up headline about riyadh' and 'Riyadh place' in panel.inner_text()
    # the selected marker is drawn last, on top of the others
    assert pg.evaluate("()=>{const M=__atlas.MK,ix=M.br.geometry.index.array;return M.L[ix[ix.length-1]>>2].s.id}") == 'riyadh'
    if kind == 'desktop':
        op = pg.evaluate("()=>[...document.querySelectorAll('#list .item')].map(e=>[e.classList.contains('on'),+getComputedStyle(e).opacity])")
        assert len(op) == len(DAY) and all(o == (1 if on else .8) for on, o in op)
    # it leaves the globe free: no pointer events, and between the panels
    r = pg.evaluate(RECT)
    lim = pg.evaluate("()=>[innerWidth<=760?0:document.querySelector('#brief').getBoundingClientRect().right,document.querySelector('header').offsetHeight,innerWidth<=760?innerWidth:innerWidth-400,innerWidth<=760?document.querySelector('#side').getBoundingClientRect().top:innerHeight]")
    assert r[0] >= lim[0] and r[1] >= lim[1] and r[2] <= lim[2] and r[3] < innerH(pg) and r[4] == 'none'
    pg.wait_for_timeout(1700)
    r = pg.evaluate(RECT)
    if os.environ.get('SHOTS'):
        pg.screenshot(path=f"{os.environ['SHOTS']}/focus-{kind}.png")
    # no tag sits under it
    assert pg.evaluate('''r=>__atlas.MK.L.filter(m=>m.on&&m.tc).map(m=>__atlas.MKS.box(m,...__atlas.MK.scr(m))).filter(b=>b[0]<r[2]&&b[2]>r[0]&&b[1]<r[3]&&b[3]>r[1]).length''', r[:4]) == 0
    # another story, a hovered stack and back, a rebuild of the markers, then closed
    pick(pg, 'jerusalem')
    dims(pg, 'jerusalem')
    assert panel.locator('b').inner_text() == 'Made-up headline about jerusalem'
    s = pg.evaluate('''()=>{const M=__atlas.MK,f=id=>M.L.find(m=>m.s.id===id).s;M.setDim([f('kyiv'),f('gulf')],f('gulf'));const a=['kyiv','gulf','suva','jerusalem'].map(id=>+M.dimOf(f(id)).toFixed(2));M.setDim(null);return a}''')
    assert s == [.3, 1, .8, 1]
    pg.evaluate('()=>__atlas.MK.set(__atlas.MK.L.map(m=>m.s))')
    dims(pg, 'jerusalem')
    pg.evaluate('__atlas.closeSide()')
    assert panel.is_hidden()
    dims(pg, None)
    # whatever takes the story's place takes the panel away
    pick(pg, 'kyiv')
    pg.wait_for_function('!__atlas.STT.due')
    assert panel.is_visible()
    pg.evaluate("__atlas.openCountry('Peru',false)")
    assert panel.is_hidden()
    dims(pg, None)
    pick(pg, 'kyiv')
    pg.evaluate("__atlas.play.start()")
    assert panel.is_hidden()
    pg.evaluate("__atlas.play.go(0)")
    pg.wait_for_timeout(300)
    assert panel.is_hidden()
    pg.evaluate("__atlas.play.exit()")
    pg.wait_for_function('!__atlas.STT.due')
    assert panel.is_visible()
    assert not pg.errors, pg.errors
    pg.context.close()


def innerH(pg):
    return pg.viewport_size['height'] * (.62 if pg.viewport_size['width'] <= 760 else 1)


def test_phone_no_title(browser):
    """phones never show the title panel, whatever the saved setting; the rest of the story focus still works"""
    pg = boot(browser, 'phone', storage=[('atlas-storytitle', 'on')])
    panel = pg.locator('#stt')
    for id in ['riyadh', 'kyiv']:
        pick(pg, id, True)
        dims(pg, id)
        pg.wait_for_timeout(1700)
        assert panel.is_hidden() and pg.evaluate('()=>__atlas.STT.s') is None
        assert pg.locator('#side').is_visible() and 'Made-up headline about ' + id in pg.inner_text('#side')
    if os.environ.get('SHOTS'):
        pg.screenshot(path=f"{os.environ['SHOTS']}/focus-phone.png")
    pg.click('#gear')
    assert pg.locator('#sttb').is_hidden() and pg.locator('#stzb').is_visible()
    pg.click('#stzb')  # zoom off: back to the story's own location
    pg.wait_for_function('()=>Math.abs(__atlas.world.pointOfView().altitude-1.5)<.02', timeout=8000)
    assert not pg.errors, pg.errors
    pg.context.close()


@pytest.mark.parametrize('kind', ['desktop'])
def test_settings(browser, kind):
    pg = boot(browser, kind)
    goal = '''([lat,lng,alt])=>{const p=__atlas.world.pointOfView();return Math.abs(p.lat-lat)<.3&&Math.abs(p.lng-lng)<.3&&Math.abs(p.altitude-alt)<.02}'''
    view = lambda id: pg.evaluate("id=>{const v=__atlas.storyView(__atlas.S.news.days[0].stories.find(s=>s.id===id));return [v.lat,v.lng,v.altitude]}", id)
    pick(pg, 'riyadh', True)
    pg.wait_for_function(goal, arg=view('riyadh'), timeout=8000)
    pg.click('#gear')
    if os.environ.get('SHOTS'):
        pg.wait_for_timeout(400)
        pg.screenshot(path=f"{os.environ['SHOTS']}/settings-{kind}.png")
    box = pg.evaluate("()=>{const r=document.querySelector('#settings').getBoundingClientRect();return [r.left,r.right,r.bottom]}")
    assert box[0] >= 0 and box[1] <= SIZES[kind][0] and box[2] <= SIZES[kind][1]
    # zoom off: back to the story's own location at once, and for the next story
    pg.click('#stzb')
    assert pg.inner_text('#stzb') == 'OFF' and pg.get_attribute('#stzb', 'aria-pressed') == 'false'
    pg.wait_for_function(goal, arg=[24.7, 46.7, 1.5], timeout=8000)
    pick(pg, 'jerusalem', True)
    pg.wait_for_function(goal, arg=[31.77, 35.21, 1.5], timeout=8000)
    # title off and on again
    pg.click('#sttb')
    assert pg.locator('#stt').is_hidden() and pg.inner_text('#sttb') == 'OFF'
    pick(pg, 'kyiv')
    assert pg.locator('#stt').is_hidden()
    pg.click('#sttb')
    pg.wait_for_function('!__atlas.STT.due')
    assert pg.locator('#stt b').inner_text() == 'Made-up headline about kyiv'
    pg.click('#sttb')
    # both are remembered
    pg.reload()
    pg.wait_for_function('__atlas.S.booted&&__atlas.MK.br', timeout=90000)
    assert pg.evaluate("()=>[__atlas.STT.on,__atlas.STT.zoom,document.querySelector('#sttb').textContent,document.querySelector('#stzb').textContent]") == [False, False, 'OFF', 'OFF']
    pick(pg, 'kyiv')
    assert pg.locator('#stt').is_hidden()
    assert not pg.errors, pg.errors
    pg.context.close()


@pytest.mark.parametrize('kind', ['desktop'])
def test_power_on(browser, kind):
    """the panel comes on like the start screen, a click doesn't cut it short, and it ends clean; with reduced motion it only fades in"""
    pg = boot(browser, kind)
    pg.evaluate("()=>{window.__atlasBoot=''}")
    pick(pg, 'kyiv')
    pg.wait_for_function('!__atlas.STT.due')  # shown a frame after the click, once its place is known
    assert pg.evaluate("()=>__atlas.boot.on&&!!document.querySelector('#bootfx i')&&CSS.highlights.has('boottype')")
    pick(pg, 'riyadh')
    pg.wait_for_function('!__atlas.STT.due')
    assert pg.evaluate("()=>__atlas.boot.on&&document.querySelectorAll('#bootfx').length") == 1
    pg.wait_for_function("()=>!__atlas.boot.on", timeout=15000)
    assert pg.evaluate("()=>[!!document.querySelector('#bootfx'),CSS.highlights.has('boottype'),getComputedStyle(document.querySelector('#stt')).opacity]") == [False, False, '1']
    pick(pg, 'gulf')
    pg.wait_for_function('!__atlas.STT.due')
    pg.evaluate('__atlas.closeSide()')  # closed while it still types
    assert pg.evaluate("()=>[__atlas.boot.on,!!document.querySelector('#bootfx')]") == [False, False]
    pg.emulate_media(reduced_motion='reduce')
    pick(pg, 'gulf')
    pg.wait_for_function('!__atlas.STT.due')
    assert pg.evaluate("()=>[__atlas.boot.on,!!document.querySelector('#bootfx')]") == [True, False]
    assert pg.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r([...__atlas.MK.D].filter(v=>v===1).length))))") == 4
    assert not pg.errors, pg.errors
    pg.context.close()


SEEN = '''async([id])=>{const A=__atlas,s=A.S.news.days[0].stories.find(s=>s.id===id),v=A.storyView(s);if(!v)return null;
  A.world.pointOfView({lat:v.lat,lng:v.lng,altitude:v.altitude},0);await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));/* the camera turns on the next frame */
  const cam=A.world.camera(),o=cam.position,ph=innerWidth<=760,
   box=e=>document.querySelector(e).getBoundingClientRect(),L=ph?0:box('#brief').right,R=ph?innerWidth:innerWidth-412,T=box('header').bottom+document.querySelector('#stt').offsetHeight,/* a strip as high as the title panel stays free, so there is room for it */B=ph?box('#side').top:box('footer').top;
  /* the points it used are [cos lat cos lng, cos lat sin lng, sin lat]; the scene has y up */
  const at=([a,b,c])=>{const lat=Math.asin(c)*180/Math.PI,lng=Math.atan2(b,a)*180/Math.PI,q=A.MK.ll(lat,lng,100),n=[o.x-q[0],o.y-q[1],o.z-q[2]],front=q[0]*n[0]+q[1]*n[1]+q[2]*n[2]>0,p=A.world.getScreenCoords(lat,lng,0);
   return front&&p.x>L&&p.x<R&&p.y>T&&p.y<B};
  const D=Math.PI/180,own=[Math.cos(s.lat*D)*Math.cos(s.lng*D),Math.cos(s.lat*D)*Math.sin(s.lng*D),Math.sin(s.lat*D)];
  return {v,own:at(own),c:Object.fromEntries(s.countries.map(n=>{const f=A.landPts(A.S.byName[n]);return [n,[at(f.c),f.p.every(at)]]}))}}'''


@pytest.mark.parametrize('kind', ['desktop', 'phone'])
def test_views(browser, kind):
    """every country's middle and the story's location are on the near side and in the free part of the map; whole outlines when they lie close together"""
    pg = boot(browser, kind)
    whole = {'riyadh', 'jerusalem', 'suva'}
    for id in ['kyiv', 'gulf', 'brussels', 'jerusalem', 'riyadh', 'suva']:
        pick(pg, id)
        pg.wait_for_timeout(450)  # the side panel slides in
        r = pg.evaluate(SEEN, [id])
        assert r['own'], (id, r)
        assert all(c[0] for c in r['c'].values()), (id, r)
        if id in whole:
            assert all(c[1] for c in r['c'].values()), (id, r)
        assert abs(r['v']['lat']) <= 56 and .6 <= r['v']['altitude'] <= (5.8 if kind == 'phone' else 2.8), (id, r)
    assert pg.evaluate("()=>{const A=__atlas,f=id=>A.S.news.days[0].stories.find(s=>s.id===id);return [A.storyView(f('sea')),A.storyView(f('orbit')).altitude>=2.1]}") == [None, True]
    # no country to show: the view of before
    pick(pg, 'sea', True)
    pg.wait_for_function("()=>{const p=__atlas.world.pointOfView();return Math.abs(p.lat)<.3&&Math.abs(p.lng+150)<.3&&Math.abs(p.altitude-1.5)<.02}", timeout=8000)
    assert not pg.errors, pg.errors
    pg.context.close()


# the panel's box, the free map, the story's location on the page, and the story's countries whose middle the panel covers
PLACE = '''()=>{const A=__atlas,T=A.STT,s=T.s,r=document.querySelector('#stt').getBoundingClientRect(),at=T.view(A.world.pointOfView()),l=T.loc(at),
  R=T.room(),x0=r.left,y0=r.top,x1=r.right,y1=r.bottom;
  return {box:[x0,y0,x1,y1],free:x0>=R[0]-1&&y0>=R[1]-1&&x1<=R[2]+1&&y1<=R[3]+1,loc:l,gap:Math.hypot(Math.max(x0-l[0],0,l[0]-x1),Math.max(y0-l[1],0,l[1]-y1)),
   hides:s.countries.filter(n=>{const p=at(A.landPts(A.S.byName[n]).c);return p[2]&&p[0]>x0&&p[0]<x1&&p[1]>y0&&p[1]<y1}),over:T.B.filter(b=>b[0]<x1&&b[2]>x0&&b[1]<y1&&b[3]>y0).length}}'''


@pytest.mark.parametrize('kind', ['desktop'])
def test_panel_place(browser, kind):
    """the title panel stands by the story, off its countries; it follows the globe and never leaves the free map"""
    pg = boot(browser, kind)
    pick(pg, 'riyadh', True)
    pg.wait_for_function('!__atlas.STT.due')
    first = pg.evaluate(PLACE)['box']
    pg.wait_for_timeout(700)
    assert pg.evaluate(PLACE)['box'] == first  # already at its final place while the camera flies
    pg.wait_for_timeout(1700)
    # its idea of the story's location matches where the page draws the marker
    d = pg.evaluate("()=>{const A=__atlas,T=A.STT,a=T.loc(T.view(A.world.pointOfView())),b=A.MK.scr(A.MK.L.find(m=>m.s===T.s));return Math.hypot(a[0]-b[0],a[1]-b[1])}")
    assert d < 3
    for id in ['riyadh', 'kyiv', 'gulf', 'brussels', 'jerusalem', 'suva', 'sea', 'orbit']:
        if id != 'riyadh':
            pick(pg, id)
            pg.evaluate("()=>{const v=__atlas.storyView(__atlas.S.story);if(v)__atlas.world.pointOfView(v,0)}")
            pg.wait_for_timeout(1000)
        r = pg.evaluate(PLACE)
        assert r['free'] and not r['hides'] and not r['over'] and 20 < r['gap'] < 340, (id, r)
    # turned: it moves along, also when the location is behind the globe or out of view
    pick(pg, 'jerusalem')
    seen = set()
    for lat, lng, alt in [(31, 35, 1.5), (31, 5, 1.5), (31, 65, 1.5), (0, 35, 1.5), (31, -145, 1.5), (31, 80, .4), (-20, 35, .4)]:
        pg.evaluate('([lat,lng,altitude])=>__atlas.world.pointOfView({lat,lng,altitude},0)', [lat, lng, alt])
        pg.wait_for_timeout(900)
        r = pg.evaluate(PLACE)
        assert r['free'] and not r['over'], (lat, lng, alt, r)
        seen.add(tuple(round(v / 20) for v in r['box'][:2]))
    assert len(seen) >= 5, seen
    # a small turn moves it by the same distance
    pg.evaluate('()=>__atlas.world.pointOfView({lat:31,lng:35,altitude:1.5},0)')
    pg.wait_for_timeout(900)
    a = pg.evaluate(PLACE)
    pg.evaluate('()=>__atlas.world.pointOfView({lat:34,lng:35,altitude:1.5},0)')
    pg.wait_for_timeout(900)
    b = pg.evaluate(PLACE)
    assert abs((b['box'][1] - a['box'][1]) - (b['loc'][1] - a['loc'][1])) < 2, (a, b)
    assert not pg.errors, pg.errors
    pg.context.close()
