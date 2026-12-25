"""Frame timing while the camera flies between selected countries (zoom in/out + pan), the case in the Dec 11 2026 recording.
Selects Iran, Iraq, Turkey, Bulgaria, Romania, Moldova, Ukraine, Russia, China, Nepal 2.2 s apart and reports per flight:
frame p95/max, frames over 25/50 ms, which page functions ran in slow frames, and 'gap' frames where in-view tiles are still unpainted
(gapFrames: filled by coarser tiles; holeFrames: nothing underneath, the black flashes before the Dec 11 fix). Needs the local server (python -m http.server 8765 --directory site).
Usage: python tests/perf_fly.py [gpu|swiftshader] [desktop|phone]"""
import json, sys
from playwright.sync_api import sync_playwright

URL = 'http://localhost:8765/index.html'
MODE = sys.argv[1] if len(sys.argv) > 1 else 'gpu'
VP = sys.argv[2] if len(sys.argv) > 2 else 'desktop'
ARGS = {'gpu': ['--enable-gpu', '--ignore-gpu-blocklist', '--use-angle=d3d11', '--enable-zero-copy'],
        'swiftshader': ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']}[MODE]
SEQ = ['Iran', 'Iraq', 'Turkey', 'Bulgaria', 'Romania', 'Moldova', 'Ukraine', 'Russia', 'China', 'Nepal']
# createImageBitmap is the one global the tile engine leans on: time its synchronous part per frame
WRAP = '''()=>{const T=window.__T={fn:{},frame:{}},o=window.createImageBitmap;window.createImageBitmap=function(){const t=performance.now();try{return o.apply(this,arguments)}finally{const d=performance.now()-t,n='createImageBitmap';T.frame[n]=(T.frame[n]||0)+d;const s=T.fn[n]||(T.fn[n]={n:0,ms:0,max:0});s.n++;s.ms+=d;s.max=Math.max(s.max,d)}};return 1}'''
FLY = '''async(name)=>{const A=window.__atlas,T=window.__T,HI=A.HI,fr=[],slow=[];let last=performance.now(),run=true,gaps=0,gmax=0,holes=0;
 for(const k in T.fn)T.fn[k]={n:0,ms:0,max:0};
 (function loop(t){if(!run)return;const d=t-last;last=t;fr.push(d);
  if(d>25)slow.push({ms:+d.toFixed(0),alt:+A.world.pointOfView().altitude.toFixed(2),lvl:HI.te&&HI.te.level,fn:Object.fromEntries(Object.entries(T.frame).filter(e=>e[1]>1).map(e=>[e[0],+e[1].toFixed(1)]))});
  T.frame={};
  /* hiVis gap stats: [in-view tiles of the current/next level still unpainted, coarser painted tiles shown under them] */
  const G=HI.gapStat;if(G&&G[0]){gaps++;gmax=Math.max(gmax,G[0]);if(!G[1])holes++}
  requestAnimationFrame(loop)})(last);
 A.openCountry(name,true);await new Promise(r=>setTimeout(r,2200));run=false;
 const s=[...fr].sort((a,b)=>a-b);return {name,alt:+A.world.pointOfView().altitude.toFixed(2),frames:fr.length,p95:+s[Math.floor(s.length*.95)].toFixed(1),max:+s[s.length-1].toFixed(1),
  over25:fr.filter(x=>x>25).length,over50:fr.filter(x=>x>50).length,gapFrames:gaps,gapTilesMax:gmax,holeFrames:holes,
  fn:Object.fromEntries(Object.entries(T.fn).filter(e=>e[1].n).map(e=>[e[0],{n:e[1].n,ms:+e[1].ms.toFixed(0),max:+e[1].max.toFixed(1)}])),slow:slow.slice(0,6)}}'''


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(args=ARGS)
        vp = {'width': 1440, 'height': 900} if VP == 'desktop' else {'width': 390, 'height': 844}
        ctx = b.new_context(viewport=vp, is_mobile=VP != 'desktop', device_scale_factor=1 if VP == 'desktop' else 2)
        pg = ctx.new_page(); errs = []
        pg.add_init_script("window.__atlasBoot='skip'")  # no boot power-on while timing
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.route('**/fonts.g*/**', lambda r: r.abort())
        pg.goto(URL)
        pg.wait_for_function('()=>document.querySelector("#boot")&&document.querySelector("#boot").classList.contains("gone")', timeout=120000)
        pg.wait_for_timeout(5000)
        print('renderer:', pg.evaluate('''()=>{const g=document.createElement('canvas').getContext('webgl');const e=g.getExtension('WEBGL_debug_renderer_info');return e?g.getParameter(e.UNMASKED_RENDERER_WEBGL):'?'}'''))
        pg.evaluate("()=>{const s=document.querySelector('#mode');s.value='news';s.dispatchEvent(new Event('change'))}"); pg.wait_for_timeout(1500)
        print('wrapped:', pg.evaluate(WRAP))
        tot = {'over25': 0, 'over50': 0, 'gapFrames': 0, 'holeFrames': 0, 'frames': 0}
        for n in SEQ:
            r = pg.evaluate(FLY, n)
            for k in tot: tot[k] += r[k]
            print(json.dumps(r), flush=True)
        print('TOTAL', json.dumps(tot), 'errors:', errs[:3])
        b.close()


main()
