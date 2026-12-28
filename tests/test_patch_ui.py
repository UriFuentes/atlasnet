"""Colour-layer patches instead of full repaints (issues #10 and #25).
Needs the local server: python -m http.server 8765 --directory site (preview 'atlas')."""
import json
import pathlib
import pytest
from playwright.sync_api import sync_playwright
from browser_gl import ARGS

URL = 'http://localhost:8765/index.html'
FRAME = '()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))'
ROOT = pathlib.Path(__file__).resolve().parent.parent
_C = json.loads((ROOT / 'site/data/countries.json').read_text(encoding='utf-8'))['features']
# 30 countries centred in Africa: a big membership year that still fits one compact rectangle
AFRICA = [f['properties']['n'] for f in _C if -18 < f['properties']['c'][0] < 50 and -35 < f['properties']['c'][1] < 30
          and not (f['properties']['c'][0] > 35 and f['properties']['c'][1] > 12)][:30]
ALLY = {'updated': '2026-12-15', 'statusDefs': {'member': 'm', 'observer': 'o', 'partner': 'p', 'suspended': 's'}, 'territories': {},
        'groups': [{'id': 'au', 'set': 'regional', 'name': 'African Union', 'full': 'African Union', 'colour': '#ffc89a', 'hub': None,
                    'founded': '2002-07-09', 'psc': [],
                    'members': [{'n': n, 'status': 'member', 'from': '2002-07-09', 'to': None, 'src': 'https://a'} for n in AFRICA]}]}


@pytest.fixture(scope='module')
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(args=ARGS)
        yield b
        b.close()


@pytest.fixture(scope='module')
def page(browser):
    pg = browser.new_context(viewport={'width': 1440, 'height': 900}).new_page()
    pg.route('**/data/alliances.json', lambda r: r.fulfill(body=json.dumps(ALLY), content_type='application/json'))
    pg.errors = []
    pg.on('pageerror', lambda e: pg.errors.append(str(e)))
    pg.goto(URL)
    pg.wait_for_function('document.querySelector("#boot")&&document.querySelector("#boot").classList.contains("gone")', timeout=90000)
    pg.wait_for_function('()=>__atlas.MAP.tex&&__atlas.MAP.base')
    pg.wait_for_timeout(1500)
    yield pg
    assert pg.errors == [], pg.errors
    pg.context.close()


def region_sum(pg, lng0, lng1, lat0, lat1):
    return pg.evaluate("""([a,b,c,d])=>{const M=__atlas.MAP,x0=Math.round((a+180)/360*M.W),x1=Math.round((b+180)/360*M.W),
      y0=Math.round((90-d)/180*M.H),y1=Math.round((90-c)/180*M.H),p=M.ctx.getImageData(x0,y0,x1-x0,y1-y0).data;let s=0;
      for(let i=0;i<p.length;i++)s+=p[i];return s}""", [lng0, lng1, lat0, lat1])


def test_antimeridian_selection_patches(page):  # #25: Russia's highlight no longer re-uploads the whole layer
    assert page.evaluate('__atlas.S.byName.Russia.wrap') is True
    v0 = page.evaluate('__atlas.MAP.tex.version')
    east0 = region_sum(page, -180, -168, 60, 72)  # Chukotka, the copy east of 180
    page.evaluate("()=>openCountry('Russia',false)")
    page.evaluate(FRAME)
    assert page.evaluate('__atlas.MAP.tex.version') == v0  # patched with texSubImage2D, no full upload
    assert region_sum(page, -180, -168, 60, 72) != east0  # the white outline reached the east copy too
    page.evaluate("()=>openCountry('France',false)")  # moving away repaints both of Russia's copies back
    page.evaluate(FRAME)
    assert page.evaluate('__atlas.MAP.tex.version') == v0
    assert region_sum(page, -180, -168, 60, 72) == east0
    page.evaluate('()=>__atlas.closeSide()')
    page.wait_for_timeout(1600)


def test_big_compact_year_one_patch(page):  # #10: 30 joins in one year -> one union rectangle, not a full repaint
    assert len(AFRICA) == 30
    page.select_option('#mode', 'ally')
    page.wait_for_function('()=>__atlas.S.ally&&__atlas.S.ally.shown')
    page.evaluate("()=>{const s=__atlas.S.ally.shown;s.clear();s.add('au');__atlas.ally._refresh();__atlas.ally.allySetYear(2001)}")
    page.evaluate(FRAME)
    page.evaluate('()=>{const s=__atlas.ally._stats;s.full=0;s.region=0}')
    v0 = page.evaluate('__atlas.MAP.tex.version')
    page.evaluate('()=>__atlas.ally.allySetYear(2002)')
    page.evaluate(FRAME)
    st = page.evaluate('()=>__atlas.ally._stats')
    assert len(st['last']) == 30 and st['full'] == 0 and st['region'] == 1, st
    assert page.evaluate('__atlas.MAP.tex.version') == v0
    # every joined country is filled in the group colour (#ffc89a) at its centre
    miss = page.evaluate("""ns=>ns.filter(n=>{const [lng,lat]=__atlas.S.byName[n].properties.c,M=__atlas.MAP,
      d=M.ctx.getImageData(Math.round((lng+180)/360*M.W),Math.round((90-lat)/180*M.H),1,1).data;return !(d[0]>150&&d[3]>60)})""", AFRICA)
    assert len(miss) <= 3, miss  # a centre can fall on a lake or an outline
