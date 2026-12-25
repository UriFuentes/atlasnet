"""Coat of arms tint (ARMS.tint in index.html): the emblem of the selected country takes the colour the country is filled with, in every
mode; no fill or a grey one leaves it grey. Uses the shipped data. Needs the local server: python -m http.server 8765 --directory site
(GLOBE_GL: see conftest.py)."""
import pathlib
import pytest
from playwright.sync_api import sync_playwright

URL = 'http://localhost:8765/index.html'
INDEX = pathlib.Path(__file__).resolve().parent.parent / 'site' / 'index.html'
ARGS = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']
NATO, FVEY = (0x3d, 0x7d, 0xff), (0xe8, 0xe3, 0x6a)


@pytest.fixture(scope='module', params=['desktop', 'phone'])
def shared(request):
    with sync_playwright() as p:
        b = p.chromium.launch(args=ARGS)
        ctx = b.new_context(viewport={'width': 1440, 'height': 900}) if request.param == 'desktop' else \
            b.new_context(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True)
        pg = ctx.new_page()
        pg.errors = []
        pg.on('pageerror', lambda e: pg.errors.append(str(e)))
        # a painter the tests can swap in (window.__paint), standing for a mode the page doesn't have yet
        html, mark = INDEX.read_text(encoding='utf-8'), 'function paintPolys(x,k){'
        assert html.count(mark) == 1
        pg.route('**/index.html', lambda r: r.fulfill(body=html.replace(mark, mark + 'if(window.__paint){__paint(x,k,S,each);return}'), content_type='text/html'))
        pg.goto(URL)
        pg.wait_for_function('window.__atlas&&__atlas.S.booted', timeout=90000)
        pg.evaluate('()=>{__atlas.world.controls().autoRotate=false}')
        yield pg
        assert pg.errors == [], pg.errors
        b.close()


@pytest.fixture
def page(shared):
    shared.evaluate('''()=>{const A=__atlas;A.closeSide();if(A.S.ov)document.querySelector('[data-ov]').click();A.setMode('news')}''')
    return shared


def mode(pg, m, ready='true'):
    pg.evaluate('m=>__atlas.setMode(m)', m)
    pg.wait_for_function(f'()=>{{const A=__atlas;return {ready}}}', timeout=30000)


def select(pg, name):
    pg.evaluate('n=>__atlas.openCountry(n,true)', name)
    pg.wait_for_function('n=>__atlas.ARMS.on===n&&__atlas.ARMS.vis', arg=name, timeout=30000)


def tint(pg):
    """[(r, g, b, strength)] per band, once the ease is over"""
    pg.wait_for_timeout(50)
    pg.wait_for_function('()=>!__atlas.MAP.q&&!__atlas.ARMS.ease', timeout=15000)
    v = pg.evaluate('()=>{const U=__atlas.ARMS.U;return [...U.uTc.value.slice(0,4*U.uTn.value)]}')
    return [tuple(v[i:i + 4]) for i in range(0, len(v), 4)]


def near(t, rgb, tol=.02):
    return all(abs(a - b / 255) <= tol for a, b in zip(t[:3], rgb))


def indicator(pg, k):
    pg.evaluate('k=>{const s=document.querySelector("#ind");s.value=k;s.dispatchEvent(new Event("change"))}', k)


def test_no_fill_stays_grey(page):
    select(page, 'France')
    assert [t[3] for t in tint(page)] == [0]
    mode(page, 'conf', 'A.conf.loaded()')
    select(page, 'Norway')  # in no conflict: not filled
    assert [t[3] for t in tint(page)] == [0]
    select(page, 'Cyprus')  # frozen: grey hatching
    assert [t[3] for t in tint(page)] == [0]


def test_grey_and_no_information_stay_grey(page):
    mode(page, 'wp', 'A.wp.loaded()')
    page.evaluate('()=>__atlas.wp.setView("align")')
    grey = page.evaluate('''()=>{const A=__atlas,L=Object.keys(A.ARMS.D).filter(n=>A.S.byName[n]);
      return [L.find(n=>A.wp.key(n)==='grey'),L.find(n=>A.wp.key(n)==null)]}''')
    for n in grey:
        select(page, n)
        assert [t[3] for t in tint(page)] == [0], n


def test_follows_view_mode_and_indicator(page):
    mode(page, 'wp', 'A.wp.loaded()')
    page.evaluate('()=>__atlas.wp.setView("gov","form")')
    select(page, 'Ukraine')
    t0 = page.evaluate('()=>__atlas.ARMS.U.uT0.value')
    assert near(tint(page)[0], (0x35, 0xb8, 0xb0)) and tint(page)[0][3] == 1  # semi-presidential republic
    page.evaluate('()=>__atlas.wp.setView("gov","rating")')
    want = {3: (0x2f, 0x7f, 0xd6), 2: (0x8c, 0xc0, 0xee), 1: (0xf2, 0xa3, 0x5e), 0: (0xc2, 0x40, 0x2f)}[page.evaluate('()=>__atlas.wp.key("Ukraine")')]
    assert near(tint(page)[0], want)
    mode(page, 'conf', 'A.conf.loaded()')
    assert near(tint(page)[0], (255, 77, 77))
    mode(page, 'econ', 'document.querySelector(".eramp")')
    seen = set()
    for k in ('gdp', 'infl', 'growth'):
        indicator(page, k)
        r = tint(page)
        seen.add(tuple(round(v, 2) for v in r[0]))
    assert len(seen) == 3, seen
    page.evaluate('()=>__atlas.setMode("news")')
    assert tint(page)[0][3] == 0
    assert page.evaluate('()=>__atlas.ARMS.U.uT0.value') == t0  # the entrance isn't replayed


def test_relations_and_resources(page):
    mode(page, 'res', 'A.res.loaded()')
    page.evaluate('()=>__atlas.res.set("oil","prod")')
    select(page, 'Saudi Arabia')
    hexa = page.evaluate('()=>__atlas.res.map()["Saudi Arabia"]')
    assert near(tint(page)[0], [int(hexa[i:i + 2], 16) for i in (1, 3, 5)])
    mode(page, 'rel')
    page.evaluate('()=>__atlas.rel.set("Germany","Poland")')
    select(page, 'Poland')
    assert near(tint(page)[0], (0xb0, 0x8c, 0xff))
    page.evaluate('()=>__atlas.rel.set(null,null)')


def test_stripes_match_the_ground(page):
    """two or more groups: one colour per band, in the order and place of the country's own stripes"""
    mode(page, 'ally', 'document.querySelector("[data-ally],.allyhd,#list .item")')
    page.wait_for_function('()=>{try{return !!__atlas.ally.allyGroup("nato")}catch(e){return false}}', timeout=30000)
    page.evaluate('()=>{const A=__atlas;A.S.ally.shown=new Set(["nato"]);A.ally._refresh()}')
    select(page, 'United States')
    r = tint(page)
    assert len(r) == 1 and near(r[0], NATO)
    page.evaluate('()=>{const A=__atlas;A.S.ally.shown=new Set(["nato","fvey"]);A.ally._refresh()}')
    r = tint(page)
    assert len(r) == 2 and near(r[0], NATO) and near(r[1], FVEY) and all(t[3] == 1 for t in r)
    # the shader's formula (longitude and latitude from the position) against the painted layer, over the emblem's area
    ok, n = page.evaluate('''()=>{const A=__atlas,U=A.ARMS.U,W=A.MAP.W,[lng,lat]=A.ARMS.D['United States'].c;let ok=0,n=0;
      for(let i=-6;i<=6;i++)for(let j=-6;j<=6;j++){const p=A.world.getCoords(lat+i*.13,lng+j*.13,0),r=Math.hypot(p.x,p.y,p.z),
         X=(Math.atan2(p.x,p.z)*57.29578+180)/360*W,Y=(90-Math.asin(p.y/r)*57.29578)/180*W/2,b=(X+Y)/10,f=b-Math.floor(b);if(f<.3||f>.7)continue;
        const d=A.MAP.ctx.getImageData(Math.floor(X),Math.floor(Y),1,1).data,k=4*(Math.floor(b)%U.uTn.value);if(d[3]<100||d[3]>200)continue;
        n++;if([0,1,2].every(q=>Math.abs(d[q]/255-U.uTc.value[k+q])<.03))ok++}return [ok,n]}''')
    assert n > 25 and ok >= n * .95, (ok, n)
    page.evaluate('()=>{const A=__atlas;A.S.ally.shown=new Set(["csto"]);A.ally._refresh()}')
    assert [t[3] for t in tint(page)] == [0]
    page.evaluate('()=>{const A=__atlas;A.S.ally.shown=new Set(["nato","csto","sco"]);A.ally._refresh()}')


def test_timeline(page):
    mode(page, 'sanc', 'A.sanc.loaded()')
    page.evaluate('()=>{const A=__atlas;A.S.sanc.shown=new Set(["un","eu","us"]);A.sanc.setYear(2026)}')
    select(page, 'Iran')
    n = page.evaluate('()=>__atlas.sanc.state("Iran",2026).length')
    assert n >= 2 and len(tint(page)) == n
    y = page.evaluate('()=>{for(let y=2025;y>=1990;y--)if(__atlas.sanc.state("Iran",y).length===1)return y}')
    page.evaluate('y=>__atlas.sanc.setYear(y)', y)
    r = tint(page)
    assert len(r) == 1 and r[0][3] == 1
    page.evaluate('()=>__atlas.sanc.setYear(2026)')
    assert len(tint(page)) == n


def test_news_overlay_switch(page):
    n = page.evaluate('''()=>{const A=__atlas,D=A.S.news.days[A.S.day].stories;for(const s of D)if(s.cat!=='other')for(const c of s.countries)if(A.ARMS.D[c])return c}''')
    select(page, n)
    assert tint(page)[0][3] == 0
    page.evaluate('()=>document.querySelector("[data-ov]").click()')
    page.wait_for_function('()=>__atlas.ARMS.U.uTc.value[3]===1', timeout=15000)
    page.evaluate('()=>document.querySelector("[data-ov]").click()')
    page.wait_for_function('()=>__atlas.ARMS.U.uTc.value[3]===0', timeout=15000)


def test_eases_and_rests(page):
    """a change eases through the uniform with no colour-layer or texture work; at rest nothing runs"""
    mode(page, 'wp', 'A.wp.loaded()')
    page.evaluate('()=>__atlas.wp.setView("gov","form")')
    select(page, 'Ukraine')
    a = tint(page)[0]
    mid = page.evaluate('''async()=>{const A=__atlas,R=A.ARMS,now=A.MK.now;let t=now();A.MK.now=()=>t;/* the clock by hand */
      const v=R.U.uMap.value.version,out=[];A.setMode('conf');await 0;await 0;await 0;
      for(const d of [0,.15,.16]){t+=d;R.step();out.push([...R.U.uTc.value.slice(0,4)])}
      const done=R.ease===null;let steps=0;const st=R.step;R.step=()=>{steps++;st()};A.MK.now=now;
      await new Promise(r=>setTimeout(r,500));R.step=st;return {out,done,steps,same:R.U.uMap.value.version===v}}''')
    assert all(abs(x - y) < .01 for x, y in zip(mid['out'][0], a))
    assert all(abs(x - (y + z) / 2) < .02 for x, y, z in zip(mid['out'][1][:3], a, (1, 77 / 255, 77 / 255)))
    assert near(mid['out'][2], (255, 77, 77)) and mid['done'] and mid['steps'] == 0 and mid['same']


def test_probe_leaves_the_map_alone_and_unrelated_patches_skip(page):
    mode(page, 'conf', 'A.conf.loaded()')
    select(page, 'Ukraine')
    tint(page)
    r = page.evaluate('''()=>{const A=__atlas,R=A.ARMS,x=A.MAP.ctx,f=A.S.byName.Ukraine,h=()=>{const d=x.getImageData(2300,400,200,150).data;let s=0;for(let i=0;i<d.length;i++)s=(s*31+d[i])>>>0;return s};
      const a=h();let n=0;const F=R.fill;R.fill=g=>{n++;return F(g)};R.tint([{x:0,y:0,w:50,h:50}]);const far=n;R.tint();R.fill=F;
      return {same:a===h(),far,near:n,cull:A.MAP.cull||null}}''')
    assert r == {'same': True, 'far': 0, 'near': 1, 'cull': None}


def test_a_mode_added_later_needs_no_code(page):
    """any painter that fills f.path through each() is picked up: a colour, a pattern and a grey"""
    select(page, 'Brazil')
    r = page.evaluate('''()=>{const R=__atlas.ARMS,out=[];
      for(const s of ['#12806a','rgba(200, 60, 160, .5)','#59616b']){window.__paint=(x,k,S,each)=>{for(const f of S.countries)each(x,f,()=>{x.fillStyle=s;x.fill(f.path,'evenodd');x.strokeStyle='#ffffff';x.stroke(f.path)})};
        R.tint(null,true);out.push([...R.U.uTc.value.slice(0,4)])}delete window.__paint;R.tint(null,true);out.push(R.U.uTc.value[3]);return out}''')
    assert near(r[0], (0x12, 0x80, 0x6a)) and near(r[1], (200, 60, 160)) and r[2][3] == 0 and r[3] == 0


def test_dark_silhouettes_are_marked(page):
    for n, flat in (('Iran', 1), ('India', 1), ('France', 0), ('Germany', 0)):
        select(page, n)
        assert page.evaluate('()=>__atlas.ARMS.U.uFl.value') == flat, n
