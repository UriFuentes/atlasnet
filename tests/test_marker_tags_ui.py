"""Story markers as callout tags (MKS in index.html): placement, clicks, and the flicker once a marker has locked on, desktop and phone.
Needs the local server: python -m http.server 8765 --directory site. SHOTS=<dir> also saves pictures."""
import copy
import io
import os

import numpy as np
import pytest
from PIL import Image

import test_stack_ui as stack
from test_stack_ui import browser, boot  # noqa: F401  (browser is the shared fixture)

def cv(png):
    return np.asarray(Image.open(io.BytesIO(png)).convert('RGB'))


def shot(pg, name):
    if os.environ.get('SHOTS'):
        pg.screenshot(path=f"{os.environ['SHOTS']}/{name}.png")


READY = '()=>{const M=__atlas.MK,n=M.now();return M.L.filter(m=>m.on).length>3&&M.L.every(m=>!m.on||n-Math.max(m.t0,m.tt)>1.6)}'


TAGS = '''()=>{const M=__atlas.MK,K=__atlas.MKS;return M.L.filter(m=>m.on&&m.tc).map(m=>({id:m.s.id,b:K.box(m,...M.scr(m))}))}'''


def press(pg, x, y):
    """a tap as long as a finger's: globe.gl can miss one under 50 ms, which is what touchscreen.tap sends"""
    c = pg.context.new_cdp_session(pg)
    c.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x, 'y': y}]})
    pg.wait_for_timeout(150)
    c.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})


@pytest.mark.parametrize('kind', ['desktop', 'phone'])
def test_tags(browser, kind):
    ph = kind == 'phone'
    # the comparison panel is gone, and a style saved while it existed changes nothing
    pg = boot(browser, storage=[['atlas-mkstyle', '2']], **(dict(vp={'width': 390, 'height': 844}, touch=True, mobile=True) if ph else {}))
    assert pg.locator('#mkp').count() == 0
    pg.wait_for_function(READY, timeout=30000)
    shot(pg, kind)
    tags = pg.evaluate(TAGS)
    assert len(tags) > 1
    for i, a in enumerate(tags):
        for b in tags[i + 1:]:
            a_, b_ = a['b'], b['b']
            assert not (a_[0] < b_[2] and a_[2] > b_[0] and a_[1] < b_[3] and a_[3] > b_[1]), (a, b)
    # every spot of a tag belongs to its own story, also inside a neighbouring marker's reach or a stack
    assert pg.evaluate('''()=>{const M=__atlas.MK,K=__atlas.MKS,bad=[];for(const m of M.L.filter(m=>m.on&&m.tc)){const b=K.box(m,...M.scr(m));
      for(const f of [.05,.25,.5,.75,.95]){const s=M.at(b[0]+(b[2]-b[0])*f,(b[1]+b[3])/2);if(s!==m.s||M.stackAt(b[0]+(b[2]-b[0])*f,(b[1]+b[3])/2))bad.push([m.s.id,f,s&&s.id])}}return bad}''') == []
    t = next(t for t in tags if t['id'] == 'jer')
    x, y = (t['b'][0] + t['b'][2]) / 2, (t['b'][1] + t['b'][3]) / 2
    press(pg, x, y) if ph else pg.mouse.click(x, y)
    pg.wait_for_function("__atlas.S.story&&__atlas.S.story.id==='jer'", timeout=8000)
    pg.wait_for_timeout(2500)
    shot(pg, f'{kind}-selected')
    assert not pg.errors
    pg.context.close()


# freeze the clock s seconds after the flicker's start, which is 0.1 s after the name is complete (0.55 s into the lock-on);
# z = 2 flickers, 1 doesn't; ty = when the name began to type, seconds into the lock-on
FREEZE = '''([s,z,ty=0])=>{const M=__atlas.MK,g=M.br.geometry.attributes,T=window._T=window._T||M.now();M.now=()=>T;
  M.L.forEach((m,i)=>{if(!m.on)return;m.t0=T-.65-s;for(let k=0;k<4;k++){g.aT.array[(i*4+k)*4+3]=m.t0+ty;M.K[(i*4+k)*4+1]=m.t0;M.K[(i*4+k)*4+2]=z}});g.aK.needsUpdate=g.aT.needsUpdate=true}'''


def light(pg, name=None):
    """brightness of baghdad's tag box and of the dot on its location"""
    pg.wait_for_timeout(250)
    b, (x, y) = pg.evaluate("()=>{const M=__atlas.MK,m=M.L.find(m=>m.s.id==='baghdad'),p=M.scr(m);return [__atlas.MKS.box(m,...p),p]}")
    im = cv(pg.screenshot()).astype(float)
    if name and os.environ.get('SHOTS'):
        Image.fromarray(im[int(y) - 60:int(y) + 60, int(x) - 60:int(x) + 160].astype('uint8')).resize((660, 360), 0).save(f"{os.environ['SHOTS']}/{name}.png")
    box = im[int(b[1]) + 2:int(b[3]) - 2, int(b[0]) + 2:int(b[2]) - 2]
    return float(np.percentile(box.max(axis=2), 97)), float(box.mean()), float(im[int(y) - 1:int(y) + 2, int(x) - 1:int(x) + 2].max())


def test_flicker_after_lock_on(crowd):
    pg = crowd
    seen = {}
    for s in [-.09, -.02, .02, .08, .15, .2, .27, .32, .5, 1.2]:
        pg.evaluate(FREEZE, [s, 2])
        seen[s] = light(pg, f'flick-{s}')
    print(seen)
    full = seen[1.2][0]
    for s in [-.09, -.02]:
        assert abs(seen[s][0] - full) < 12 and abs(seen[s][1] - seen[1.2][1]) < 4, (s, seen)  # name complete and steady for 0.1 s
    for s in [.02, .15, .27]:
        assert seen[s][0] < full * .55, (s, seen)  # three drops
    for s in [.08, .32]:
        assert seen[s][0] > full * .9, (s, seen)  # and back
    assert seen[.32][1] > seen[1.2][1] * 1.3 and seen[.32][1] > seen[.5][1] > seen[1.2][1]  # comes back with a flash that fades
    assert min(v[2] for v in seen.values()) > 200  # the location dot never goes out
    # a tag that began typing 0.5 s into the lock-on is complete at 0.75: its flicker starts at 0.85, not 0.65
    pg.evaluate(FREEZE, [.18, 2, .5])
    assert light(pg)[0] > full * .9
    pg.evaluate(FREEZE, [.22, 2, .5])
    assert light(pg)[0] < full * .55
    # no flicker for a marker that came back before its exit ended
    pg.evaluate(FREEZE, [.15, 1])
    assert light(pg)[0] > full * .9


def test_a_resting_view_uploads_nothing(crowd):
    """tags are written again only when one changes: every write also redraws the city names"""
    assert crowd.evaluate('''async()=>{const a=__atlas.MK.br.geometry.attributes.aT,v=a.version;await new Promise(r=>setTimeout(r,1500));return a.version-v}''') == 0


def test_flicker_only_on_a_new_lock_on(crowd):
    """a tag that changes corner, a marker back mid-exit and a redraw of the list don't flicker again; a new lock-on does"""
    pg = crowd
    Z = "()=>{const m=__atlas.MK.L.find(m=>m.s.id==='baghdad'),K=__atlas.MK.K,i=__atlas.MK.L.indexOf(m);return [m.on,m.z,K[i*16+2],__atlas.MK.now()-m.t0>1.6]}"
    assert pg.evaluate(Z) == [True, 2, 2, True]
    pg.evaluate("()=>{const M=__atlas.MK;M.L.find(m=>m.s.id==='baghdad').tc=0;__atlas.MKS.last=0}")
    pg.wait_for_timeout(600)
    assert pg.evaluate(Z) == [True, 2, 2, True]  # placed again, same lock-on
    pg.evaluate('()=>__atlas.MK.set(__atlas.MK.L.map(m=>m.s))')
    pg.wait_for_timeout(400)
    assert pg.evaluate(Z) == [True, 2, 2, True]
    # leaving and back at once: continues from where it was
    pg.evaluate("()=>{const M=__atlas.MK,m=M.L.find(m=>m.s.id==='baghdad');m.on=false;m.t0=M.now()-.1}")
    pg.wait_for_function("()=>__atlas.MK.L.find(m=>m.s.id==='baghdad').on", timeout=5000)
    assert pg.evaluate(Z)[:3] == [True, 1, 1]
    # long gone and back: locks on afresh; with reduced motion it doesn't flicker
    for media, z in [('no-preference', 2), ('reduce', 1)]:
        pg.emulate_media(reduced_motion=media)
        pg.evaluate("()=>{const M=__atlas.MK,m=M.L.find(m=>m.s.id==='baghdad');m.on=false;m.t0=M.now()-5}")
        pg.wait_for_function("()=>__atlas.MK.L.find(m=>m.s.id==='baghdad').on", timeout=5000)
        assert pg.evaluate(Z)[:3] == [True, z, z]


# the stories in view when tags flickered on a real GPU (27 Dec 2026)
CROWD = [('nicosia', 'diplomacy', 1, 35.19, 33.36), ('beirut', 'elections', 2, 33.89, 35.5), ('jerusalem', 'elections', 1, 31.77, 35.21),
         ('gaza city', 'conflict', 2, 31.5, 34.47), ('baghdad', 'conflict', 2, 33.31, 44.36), ('strait of hormuz', 'conflict', 2, 26.57, 56.25),
         ('islamabad', 'diplomacy', 1, 33.68, 73.05), ('kyiv', 'conflict', 2, 50.45, 30.52), ('belgrade', 'elections', 2, 44.79, 20.45),
         ('lake chad region', 'conflict', 3, 13.0, 14.0), ('gedaref', 'conflict', 3, 14.03, 35.38), ('taiz', 'conflict', 2, 13.58, 44.02)]


@pytest.fixture
def crowd(browser, monkeypatch):
    fix = copy.deepcopy(stack.FIX)
    fix['days'][0]['stories'] = [stack.story(*c) for c in CROWD]
    monkeypatch.setattr(stack, 'FIX', fix)
    monkeypatch.setattr(stack, 'ON_SCREEN', ['beirut', 'baghdad', 'kyiv'])
    pg = boot(browser)
    pg.wait_for_function('()=>{const M=__atlas.MK,n=M.now();return M.L.filter(m=>m.on).length>9&&M.L.every(m=>!m.on||n-Math.max(m.t0,m.tt)>1.7)}', timeout=30000)
    yield pg
    assert not pg.errors
    pg.context.close()


@pytest.mark.parametrize('off', [-1e-4, 1e-4])
def test_tag_side_survives_gpu_rounding(crowd, off):
    """a GPU interpolates the corner number across the quad and can hand over 1.9999 for 2: the tag must stay on its side"""
    pg = crowd
    pg.evaluate('()=>{__atlas.MKS.place=()=>{}}')
    for c in [1, 2, 3, 4]:
        # one marker, alone, with its tag at corner c; count the white letters inside each corner's box
        def white(z):
            boxes = pg.evaluate('''([c,z])=>{const M=__atlas.MK,K=__atlas.MKS,b=M.br.geometry,a=b.attributes.aT,d=b.attributes.aD;
              M.L.forEach((m,i)=>{const me=m.s.id==='baghdad';for(let k=0;k<4;k++){d.array[i*4+k]=me?1:0;a.array[(i*4+k)*4+2]=me?z:0}});a.needsUpdate=d.needsUpdate=true;
              const m=M.L.find(m=>m.s.id==='baghdad');return [1,2,3,4].map(k=>K.box(m,...M.scr(m),k))}''', [c, z])
            pg.wait_for_timeout(300)
            im = cv(pg.screenshot())
            return [int((im[int(b[1]):int(b[3]), int(b[0]):int(b[2])].min(axis=2) > 215).sum()) for b in boxes]
        exact, near = white(c), white(c + off)
        assert exact.index(max(exact)) == c - 1 and max(exact) > 15, (c, exact)
        assert near.index(max(near)) == c - 1, f'corner {c} drawn elsewhere at {c + off}: {exact} -> {near}'


def test_tags_stay_put_while_the_globe_turns(crowd):
    """a drag and a zoom as in the recording: a tag may move when it runs out of room, never back and forth"""
    log = crowd.evaluate('''async()=>{const M=__atlas.MK,w=__atlas.world,H={},f=t=>new Promise(r=>setTimeout(r,t));M.L.forEach(m=>H[m.s.id]=[m.tc]);
      for(let i=0;i<120;i++){const a=i/120*Math.PI*2;w.pointOfView({lat:30+8*Math.sin(a),lng:38+14*Math.sin(a*.5),altitude:1.3+.5*Math.cos(a)},0);await f(60);
        for(const m of M.L){const h=H[m.s.id];if(m.on&&h[h.length-1]!==m.tc)h.push(m.tc)}}return H}''')
    print(log)
    assert any(len(h) > 1 for h in log.values())  # the view really changed enough to need new places
    assert max(len(h) - 1 for h in log.values()) <= 4, log
    # A -> B -> A -> B
    assert not [k for k, h in log.items() if any(h[i] == h[i + 2] and h[i + 1] == h[i + 3] for i in range(len(h) - 3))], log
