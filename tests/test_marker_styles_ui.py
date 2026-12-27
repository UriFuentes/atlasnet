"""Temporary marker style comparison (MKS, panel #mkp): switching, storage, callout tags, visibility per mode, desktop and phone.
Needs the local server: python -m http.server 8765 --directory site. SHOTS=<dir> also saves a picture per style."""
import copy
import io
import os

import numpy as np
import pytest
from PIL import Image

import test_stack_ui as stack
from test_stack_ui import browser, boot  # noqa: F401  (browser is the shared fixture)

STYLES = [0, 1, 2, 8, 9]


def cv(png):
    return np.asarray(Image.open(io.BytesIO(png)).convert('RGB'))


def shot(pg, name):
    if os.environ.get('SHOTS'):
        pg.screenshot(path=f"{os.environ['SHOTS']}/{name}.png")


def pick(pg, v):
    pg.click(f'#mkpl [data-mks="{v}"]')
    pg.wait_for_function('()=>{const M=__atlas.MK,n=M.now();return M.L.filter(m=>m.on).length>3&&M.L.every(m=>!m.on||n-m.t0>1)}', timeout=30000)
    pg.wait_for_timeout(500)


TAGS = '''()=>{const M=__atlas.MK,K=__atlas.MKS;return M.L.filter(m=>m.on&&m.tc).map(m=>({id:m.s.id,b:K.box(m,...M.scr(m))}))}'''


@pytest.mark.parametrize('kind', ['desktop', 'phone'])
def test_styles(browser, kind):
    ph = kind == 'phone'
    pg = boot(browser, vp={'width': 390, 'height': 844}, touch=True, mobile=True) if ph else boot(browser)
    assert pg.get_attribute('#mkpl [data-mks="0"]', 'aria-pressed') == 'true'  # today's marker until one is picked
    for v in STYLES[1:] + [0]:
        pick(pg, v)
        assert pg.evaluate('__atlas.MK.U.uD.value') == v
        assert pg.evaluate("localStorage.getItem('atlas-mkstyle')") == str(v)
        assert pg.locator('#mkpl [aria-pressed=true]').count() == 1
        shot(pg, f'{kind}-{v}')
        tags = pg.evaluate(TAGS)
        assert bool(tags) == (v == 8)
    pick(pg, 8)
    tags = pg.evaluate(TAGS)
    for i, a in enumerate(tags):
        for b in tags[i + 1:]:
            a_, b_ = a['b'], b['b']
            assert not (a_[0] < b_[2] and a_[2] > b_[0] and a_[1] < b_[3] and a_[3] > b_[1]), (a, b)
    # every spot of a tag belongs to its own story, also inside a neighbouring marker's reach or a stack
    assert pg.evaluate('''()=>{const M=__atlas.MK,K=__atlas.MKS,bad=[];for(const m of M.L.filter(m=>m.on&&m.tc)){const b=K.box(m,...M.scr(m));
      for(const f of [.05,.25,.5,.75,.95]){const s=M.at(b[0]+(b[2]-b[0])*f,(b[1]+b[3])/2);if(s!==m.s||M.stackAt(b[0]+(b[2]-b[0])*f,(b[1]+b[3])/2))bad.push([m.s.id,f,s&&s.id])}}return bad}''') == []
    t = next(t for t in pg.evaluate(TAGS) if t['id'] == 'jer')
    x, y = (t['b'][0] + t['b'][2]) / 2, (t['b'][1] + t['b'][3]) / 2
    pg.touchscreen.tap(x, y) if ph else pg.mouse.click(x, y)
    pg.wait_for_function("__atlas.S.story&&__atlas.S.story.id==='jer'", timeout=8000)
    pg.wait_for_timeout(2500)
    shot(pg, f'{kind}-8-selected')
    box = pg.locator('#mkp').bounding_box()
    side = pg.locator('#side').bounding_box()
    assert box['x'] >= 0 and box['x'] + box['width'] <= pg.viewport_size['width']
    assert box['y'] + box['height'] <= side['y'] if ph else box['x'] + box['width'] <= side['x']
    assert not pg.errors
    pg.context.close()


def test_panel_and_storage(browser):
    pg = boot(browser, storage=[['atlas-mkstyle', '2']])
    assert pg.evaluate('__atlas.MK.U.uD.value') == 2 and pg.get_attribute('#mkpl [data-mks="2"]', 'aria-pressed') == 'true'
    pg.click('#mkph')
    assert not pg.is_visible('#mkpl') and pg.get_attribute('#mkph', 'aria-expanded') == 'false'
    pg.click('#mkph')
    assert pg.is_visible('#mkpl')
    for m in ['econ', 'demo', 'news']:
        pg.select_option('#mode', m)
        pg.wait_for_timeout(300)
        assert pg.is_visible('#mkp') == (m == 'news')
    assert not pg.errors
    pg.context.close()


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
    pg = boot(browser, storage=[['atlas-mkstyle', '8']])
    pg.wait_for_function('()=>{const M=__atlas.MK,n=M.now();return M.L.filter(m=>m.on).length>9&&M.L.every(m=>!m.on||n-Math.max(m.t0,m.tt)>1.2)}', timeout=30000)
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
        assert exact.index(max(exact)) == c - 1 and max(exact) > 40, (c, exact)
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
