"""Trade routes frame timing: globe turning at the same speed in News and in Trade routes (lanes + 24 names redrawn every frame), then entering the
mode and selecting chokepoints. Prints p50 / p95 / max frame ms. Needs the local server; GLOBE_GL as in test_trade_ui.py.
Usage: python tests/perf_trade.py [desktop|phone] [gpu]. SwiftShader draws on the CPU: use its numbers to compare modes, not as a frame rate.
`js` is the page's own work per frame (labels, uniforms, three.js draw calls), which does not depend on the GPU."""
import json
import os
import sys
from playwright.sync_api import sync_playwright

ARGS = (['--enable-gpu', '--ignore-gpu-blocklist'] if 'gpu' in sys.argv else ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
PHASE = '''async([act,ms])=>{const fr=[];let last=performance.now(),run=true;(function loop(t){if(!run)return;fr.push(t-last);last=t;requestAnimationFrame(loop)})(last);
 await (new Function('return (async()=>{'+act+'})()'))();await new Promise(r=>setTimeout(r,ms));run=false;fr.shift();fr.sort((a,b)=>a-b);
 const q=p=>+fr[Math.min(fr.length-1,Math.floor(fr.length*p))].toFixed(1);return {frames:fr.length,p50:q(.5),p95:q(.95),max:q(1)}}'''
JS = '''()=>{const T=__atlas.trade.TR,c=document.createElement('canvas').getContext('2d'),n=300;let t=performance.now();
 for(let i=0;i<n;i++)T.labels(c,[]);const labels=(performance.now()-t)/n;t=performance.now();for(let i=0;i<n;i++)T.at(700,400);const pick=(performance.now()-t)/n;
 t=performance.now();for(const p of T.P){delete p.dist;T.dist(p.id)}return {labels_ms:+labels.toFixed(3),pick_ms:+pick.toFixed(3),dist_ms:+((performance.now()-t)/24).toFixed(2),
 vertices:T.meshes[0].geometry.attributes.position.count,calls:__atlas.world.renderer().info.render.calls}}'''
MODE = "const s=document.querySelector('#mode');s.value='{m}';s.dispatchEvent(new Event('change'));"
TURN = "const c=__atlas.world.controls();c.autoRotate=true;c.autoRotateSpeed=4;"

if __name__ == '__main__':
    with sync_playwright() as p:
        b = p.chromium.launch(args=ARGS)
        ph = 'phone' in sys.argv
        pg = b.new_context(**(p.devices['iPhone 13'] if ph else {'viewport': {'width': 1440, 'height': 900}})).new_page()
        pg.add_init_script("window.__atlasBoot='skip'")  # no boot power-on while timing
        if os.environ.get('GLOBE_GL'):
            pg.route('**/globe.gl.min.js', lambda r: r.fulfill(path=os.environ['GLOBE_GL'], content_type='application/javascript'))
            pg.route('**/fonts.g*/**', lambda r: r.abort())
        pg.goto('http://localhost:8765/index.html')
        pg.wait_for_function('__atlas.S.booted', timeout=60000)
        pg.wait_for_timeout(3500)
        for name, act, ms in [('turn, News', TURN, 4000), ('enter Trade routes', MODE.format(m='trade'), 2500), ('turn, Trade routes', TURN, 4000),
                              ('select Hormuz', "await __atlas.trade.open('hormuz')", 2500), ('select Malacca', "await __atlas.trade.open('malacca')", 2500),
                              ('turn, selected', TURN, 3000), ('enter Conflict', MODE.format(m='conf'), 2500), ('turn, Conflict', TURN, 3000)]:
            print('phone  ' if ph else 'desktop', f'{name:20s}', json.dumps(pg.evaluate(PHASE, [act, ms])), flush=True)
            if name == 'turn, selected':
                print('        js', pg.evaluate(JS), flush=True)
        b.close()
