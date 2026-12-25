"""Alliances mode frame timing: idle fps, then the 1946→2026 timeline play, at desktop and phone viewports.
GLOBE_GL=<globe.gl.min.js> serves a local globe.gl. Needs the local server (python -m http.server 8765 --directory site). Usage: python tests/perf_ally.py [swiftshader|gpu]. SwiftShader numbers are far below a real GPU;
use them to compare versions, and the browser pane / a phone for absolute figures."""
import json
import os
import sys
from playwright.sync_api import sync_playwright

URL = 'http://localhost:8765/index.html'
MODE_ARG = sys.argv[1] if len(sys.argv) > 1 else 'swiftshader'  # 'gpu' = the machine's real GPU (D3D11), as in perf_fly.py
ARGS = {'gpu': ['--enable-gpu', '--ignore-gpu-blocklist', '--use-angle=d3d11', '--enable-zero-copy'],
        'swiftshader': ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']}[MODE_ARG]
IDLE = '''async()=>{let n=0;const t0=performance.now();await new Promise(r=>{(function f(t){n++;if(t-t0<2500)requestAnimationFrame(f);else r()})(t0)});return +(n/2.5).toFixed(1)}'''
PLAY = '''async()=>{const A=__atlas.ally;A.allySetYear(1946);await new Promise(r=>setTimeout(r,1500));
 const lt=[];const ob=new PerformanceObserver(l=>{for(const e of l.getEntries())lt.push(Math.round(e.duration))});ob.observe({entryTypes:['longtask']});
 const fr=[];let last=performance.now(),run=true;(function loop(t){if(!run)return;fr.push(t-last);last=t;requestAnimationFrame(loop)})(last);
 document.querySelector('#allyPlay').click();await new Promise(r=>{const i=setInterval(()=>{if(!__atlas.S.ally.playing){clearInterval(i);r()}},100)});
 run=false;ob.disconnect();fr.sort((a,b)=>a-b);
 return {frames:fr.length,medianFps:+(1000/fr[fr.length>>1]).toFixed(1),p95ms:+fr[Math.floor(fr.length*.95)].toFixed(1),
  maxMs:+fr[fr.length-1].toFixed(1),over50:fr.filter(x=>x>50).length,longTasks:lt,stats:{full:A._stats.full,region:A._stats.region}}}'''


def one(b, label, vp):
    ctx = b.new_context(viewport=vp, is_mobile=vp['width'] < 768)
    ctx.add_init_script("window.__atlasBoot='skip'")
    pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.route('**/fonts.g*/**', lambda r: r.abort())
    if os.environ.get('GLOBE_GL'):
        pg.route('**/globe.gl.min.js', lambda r: r.fulfill(path=os.environ['GLOBE_GL'], content_type='application/javascript'))
    pg.goto(URL); pg.wait_for_function('window.__atlas&&__atlas.S.booted', timeout=60000)
    pg.select_option('#mode', 'ally'); pg.wait_for_function('()=>document.querySelector("#allyPlay")', timeout=60000)
    pg.wait_for_timeout(5000)
    print(label, json.dumps({'idleFps': pg.evaluate(IDLE), 'play': pg.evaluate(PLAY)}), errs[:3])
    ctx.close()


if __name__ == '__main__':
    with sync_playwright() as p:
        b = p.chromium.launch(args=ARGS)
        one(b, 'desktop 1440x900', {'width': 1440, 'height': 900})
        one(b, 'phone   390x844 ', {'width': 390, 'height': 844})
        b.close()
