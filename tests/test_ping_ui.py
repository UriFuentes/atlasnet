"""The selected story's sonar ping (MK.ping in index.html): only the selected marker pings, every other keeps its ripple.
Needs the local server: python -m http.server 8765 --directory site. SHOTS=<dir> also saves pictures."""
import io
import os

import numpy as np
from PIL import Image

from test_stack_ui import browser, boot  # noqa: F401  (browser is the shared fixture)

# id -> [is pinging, seconds since its ping began], read from what the shader is given
STATE = '''()=>{const M=__atlas.MK,a=M.rip.geometry.attributes.aS.array,n=M.now();
  return Object.fromEntries(M.L.filter(m=>m.ri>=0).map(m=>{const j=m.ri*8,q=[...a.slice(j,j+8)];
    if(q.some((v,k)=>v!==q[k%2]))throw Error('corners differ');return [m.s.id,[q[0]<=n&&q[1]>n,n-q[0]]]}))}'''
PICK = "id=>{const s=__atlas.MK.L.find(m=>m.s.id===id).s;__atlas.S.story=s}"
NONE = "()=>{__atlas.S.story=null}"


def on(pg):
    pg.wait_for_timeout(300)
    return sorted(k for k, v in pg.evaluate(STATE).items() if v[0])


def crop(pg, id, h=70):
    x, y = pg.evaluate("id=>{const M=__atlas.MK;return M.scr(M.L.find(m=>m.s.id===id))}", id)
    im = Image.open(io.BytesIO(pg.screenshot())).convert('RGB')
    return im.crop((int(x) - h, int(y) - h, int(x) + h, int(y) + h))


def test_only_the_selected_story_pings(browser):
    pg = boot(browser)
    logs = []
    pg.on('console', lambda m: m.type == 'error' and logs.append(m.text))
    assert on(pg) == []
    pg.evaluate(PICK, 'doh')
    assert on(pg) == ['doh']
    assert pg.evaluate(STATE)['doh'][1] < 3  # the first ping starts with the selection
    pg.evaluate(PICK, 'bag')
    assert on(pg) == ['bag']
    # a redraw of the list keeps the running ping where it was
    a = pg.evaluate("()=>__atlas.MK.L.find(m=>m.s.id==='bag').s0")
    pg.evaluate('()=>__atlas.MK.set(__atlas.MK.L.map(m=>m.s))')
    assert on(pg) == ['bag'] and pg.evaluate("()=>__atlas.MK.L.find(m=>m.s.id==='bag').s0") == a
    # a story in orbit has no ground marker, so nothing pings
    pg.evaluate(PICK, 'orb')
    assert on(pg) == []
    pg.evaluate(PICK, 'gaz')
    assert on(pg) == ['gaz']
    # selected while out of view: the ping starts once the marker has locked on
    pg.evaluate("()=>{const M=__atlas.MK,m=M.L.find(m=>m.s.id==='gaz');m.on=false;m.t0=M.now()-5}")
    pg.wait_for_function("()=>__atlas.MK.L.find(m=>m.s.id==='gaz').on", timeout=5000)
    assert abs(pg.evaluate("()=>{const m=__atlas.MK.L.find(m=>m.s.id==='gaz');return m.s0-m.t0-.66}")) < 1e-6
    pg.evaluate(NONE)
    assert on(pg) == []
    assert not pg.errors and not logs
    pg.context.close()


def test_what_it_draws(browser):
    """the clock is frozen, so two pictures differ only by the ping; doha (level 1): ring out to 40 px in 1 s, then an echo and a rest"""
    pg = boot(browser)
    pg.wait_for_timeout(3000)  # the camera eases on by fractions of a pixel, which moves the city names between two pictures
    # doha's own ripple is still fading at 0.1 s: freeze the clock where that ripple is only just leaving the centre
    pg.evaluate('''()=>{const M=__atlas.MK,m=M.L.find(m=>m.s.id==='doh'),a=M.rip.geometry.attributes.aL.array,P=a[m.ri*16+2],h=a[m.ri*16+3];
      window._T=(Math.ceil(M.now()/P+h)+.02-h)*P;M.now=()=>window._T}''')
    at = '''([sel,t])=>{const M=__atlas.MK,m=M.L.find(m=>m.s.id==='doh');m.s0=sel?window._T-t:1e9;m.s1=1e9;M.pingPut(m)}'''
    pics = {}
    for t in [None, .1, .3, .6, 1.4, 1.95, 4.0]:
        pg.evaluate(at, [t is not None, t or 0])
        pg.wait_for_timeout(200)
        pics[t] = crop(pg, 'doh')
    if os.environ.get('SHOTS'):
        w = Image.new('RGB', (140 * len(pics), 140))
        for i, p in enumerate(pics.values()):
            w.paste(p, (140 * i, 0))
        w.resize((w.width * 2, 280)).save(os.environ['SHOTS'] + '/ping.png')
    a = {k: np.asarray(v).astype(float) for k, v in pics.items()}
    yy, xx = np.mgrid[-70:70, -70:70]
    r = np.hypot(xx, yy)
    lit = {t: a[t] - a[4.0] for t in [.1, .3, .6, 1.4, 1.95]}  # 4.0 s = resting
    reach = {t: r[(d.sum(axis=2) > 40)].max() for t, d in lit.items() if (d.sum(axis=2) > 40).any()}
    print(reach)
    assert reach[.1] < reach[.3] < reach[.6] < 48  # the ring travels outward and stays within its reach
    assert np.abs(a[4.0] - a[None])[r > 45].mean() < 1  # nothing outside the marker's own ground changes
    assert not pg.errors
    pg.context.close()
