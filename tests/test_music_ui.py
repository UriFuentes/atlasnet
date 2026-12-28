"""Background music (MUS in index.html): starts on the first gesture, loops without a seam, Settings switch, pauses when hidden.
Needs the local server: python -m http.server 8765 --directory site (or ATLAS_URL)."""
import json
import os

import pytest
from playwright.sync_api import sync_playwright

URL = os.environ.get('ATLAS_URL', 'http://localhost:8765/index.html')
ARGS = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist',
        '--autoplay-policy=document-user-activation-required']
PLAYING = '__atlas.MUS.src&&__atlas.AC.state==="running"'
# loudness of what the music sends to the speakers over the next second
LEVEL = '''async()=>{const A=__atlas.AC,n=A.createAnalyser();n.fftSize=32768;__atlas.MUS.gain.connect(n);
 await new Promise(r=>setTimeout(r,1000));const d=new Float32Array(n.fftSize);n.getFloatTimeDomainData(d);
 return Math.sqrt(d.reduce((a,x)=>a+x*x,0)/d.length)}'''


@pytest.fixture(scope='module')
def chromium():
    with sync_playwright() as p:
        b = p.chromium.launch(args=ARGS)
        yield b
        b.close()


@pytest.fixture
def browser(chromium):
    """the shared browser; each test's pages are closed after it, or their globes keep rendering behind the next one"""
    yield chromium
    for ctx in chromium.contexts:
        ctx.close()


def boot(browser, storage=None, phone=False, ctx=None):
    ctx = ctx or browser.new_context(viewport={'width': 390, 'height': 844} if phone else {'width': 1200, 'height': 800},
                                     has_touch=phone, is_mobile=phone)
    pg = ctx.new_page()
    pg.errors, pg.audio = [], []
    pg.on('pageerror', lambda e: pg.errors.append(str(e)))
    pg.on('request', lambda r: pg.audio.append(r.url) if '/audio/' in r.url else None)
    pg.route('**/fonts.g*/**', lambda r: r.abort())
    if storage:
        pg.add_init_script('(' + json.dumps(storage) + ').forEach(([k,v])=>localStorage.setItem(k,v))')
    pg.goto(URL)
    pg.wait_for_function('document.querySelector("#boot")&&document.querySelector("#boot").classList.contains("gone")', timeout=90000)
    return pg


def test_starts_on_first_click_then_switch_and_memory(browser):
    pg = boot(browser)
    assert pg.audio == [] and pg.evaluate('__atlas.AC') is None      # nothing loads or plays before a gesture
    pg.click('#gear')
    pg.wait_for_function(PLAYING, timeout=30000)
    assert pg.inner_text('#mus') == 'ON' and len(pg.audio) == 1
    pg.wait_for_timeout(2600)                                        # past the fade-in
    assert 0.005 < pg.evaluate(LEVEL) < 0.08                         # audible, and quiet
    pg.click('#mus')
    assert pg.inner_text('#mus') == 'OFF' and pg.get_attribute('#mus', 'aria-pressed') == 'false'
    assert pg.evaluate('__atlas.MUS.src') is None
    pg.click('#mus')
    pg.wait_for_function(PLAYING, timeout=30000)
    pg.click('#mus')
    again = boot(browser, ctx=pg.context)                            # the choice is remembered
    assert again.inner_text('#mus') == 'OFF'
    again.click('#gear')
    again.wait_for_timeout(800)
    assert again.audio == [] and again.evaluate('__atlas.MUS.src') is None
    assert pg.errors == [] and again.errors == []


def test_loop_has_no_seam(browser):
    pg = boot(browser, storage=[['atlas-music', 'off']])
    r = pg.evaluate('''async()=>{const M=__atlas.MUS,b=await M.load(),R=44100,T=6;
     const render=async(from)=>{const o=new OfflineAudioContext(1,R*T,R),s=o.createBufferSource();s.buffer=b;s.loop=true;
      s.loopStart=M.PRE;s.loopEnd=M.PRE+M.LEN;s.connect(o.destination);s.start(0,from);return (await o.startRendering()).getChannelData(0)};
     const over=await render(M.PRE+M.LEN-3),head=await render(M.PRE),rms=a=>Math.sqrt(a.reduce((x,y)=>x+y*y,0)/a.length);
     const after=over.slice(3*R+200,6*R),ref=head.slice(200,3*R),diff=after.map((x,i)=>x-ref[i]);
     let seam=0,step=0;for(let i=1;i<over.length;i++){const d=Math.abs(over[i]-over[i-1]);step=Math.max(step,d);if(Math.abs(i-3*R)<40)seam=Math.max(seam,d)}
     const quiet=[];for(let i=2.8*R;i<3.2*R;i+=441)quiet.push(rms(over.slice(i,i+441)));
     return {dur:b.duration,rate:b.sampleRate,need:M.PRE+M.LEN,diff:rms(diff)/rms(ref),seam,step,quiet:Math.min(...quiet)}}''')
    print(r)
    assert r['dur'] >= r['need']                # the file covers the whole loop
    assert r['diff'] < 0.02                     # after the loop point it is the start of the track again
    assert r['seam'] <= r['step'] and r['quiet'] > 0.01   # no click and no gap
    assert pg.errors == []


def test_phone_tap_and_hidden_page(browser):
    pg = boot(browser, phone=True)
    pg.touchscreen.tap(195, 300)
    pg.wait_for_function(PLAYING, timeout=30000)
    hide = '''h=>{Object.defineProperty(document,'hidden',{configurable:true,get:()=>h});document.dispatchEvent(new Event('visibilitychange'))}'''
    pg.evaluate(hide, True)
    pg.wait_for_function('__atlas.AC.state==="suspended"')
    pg.evaluate(hide, False)
    pg.wait_for_function(PLAYING)
    pg.click('#gear')
    box = pg.locator('#settings').bounding_box()
    assert box['x'] >= 0 and box['x'] + box['width'] <= 390
    assert pg.errors == []


def test_missing_file_leaves_the_page_working(browser):
    ctx = browser.new_context(viewport={'width': 1200, 'height': 800})
    ctx.route('**/audio/**', lambda r: r.fulfill(status=404, body=''))
    pg = boot(browser, ctx=ctx)
    pg.click('#gear')
    pg.wait_for_timeout(800)
    assert len(pg.audio) == 1 and pg.evaluate('__atlas.MUS.src') is None and pg.errors == []
