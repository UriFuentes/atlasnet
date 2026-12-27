"""Temporary marker style comparison (MKS, panel #mkp): switching, storage, callout tags, visibility per mode, desktop and phone.
Needs the local server: python -m http.server 8765 --directory site. SHOTS=<dir> also saves a picture per style."""
import os

import pytest

from test_stack_ui import browser, boot, view, settle  # noqa: F401  (browser is the shared fixture)

STYLES = [0, 1, 2, 8, 9]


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
