"""Frame timing with the background music off, while it loads and decodes, and while it plays (globe spinning).
Usage: python tests/perf_music.py [swiftshader|gpu]; needs the local server (or ATLAS_URL)."""
import os
import sys

from playwright.sync_api import sync_playwright

URL = os.environ.get('ATLAS_URL', 'http://localhost:8765/index.html')
ARGS = {'gpu': ['--enable-gpu', '--ignore-gpu-blocklist', '--use-angle=d3d11', '--enable-zero-copy'],
        'swiftshader': ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']
        }[sys.argv[1] if len(sys.argv) > 1 else 'swiftshader']
FRAMES = '''ms=>new Promise(done=>{const f=[];let last=performance.now();const end=last+ms;requestAnimationFrame(function k(){
 const t=performance.now();f.push(t-last);last=t;if(t<end)return requestAnimationFrame(k);f.sort((a,b)=>a-b);
 done({fps:+(1000*f.length/f.reduce((a,b)=>a+b)).toFixed(1),p95:+f[f.length*.95|0].toFixed(1),max:+f[f.length-1].toFixed(1),over50:f.filter(x=>x>50).length})})})'''

with sync_playwright() as p:
    b = p.chromium.launch(args=ARGS)
    for name, vp, slow in (('desktop', (1440, 900), 1), ('phone, 4x CPU slowdown', (390, 844), 4)):
        ctx = b.new_context(viewport={'width': vp[0], 'height': vp[1]}, is_mobile=vp[0] < 700, has_touch=vp[0] < 700)
        pg = ctx.new_page()
        pg.goto(URL)
        pg.wait_for_function('document.querySelector("#boot")&&document.querySelector("#boot").classList.contains("gone")', timeout=90000)
        pg.wait_for_timeout(6000)
        ctx.new_cdp_session(pg).send('Emulation.setCPUThrottlingRate', {'rate': slow})
        off = pg.evaluate(FRAMES, 4000)
        pg.keyboard.press('Shift')                                   # a key press: starts the music, changes nothing else
        start = pg.evaluate(FRAMES, 4000)
        on = pg.evaluate('!!__atlas.MUS.src')
        play = pg.evaluate(FRAMES, 4000)
        print(name, '| playing:', on, '\n  off    ', off, '\n  loading', start, '\n  playing', play)
        ctx.close()
    b.close()
