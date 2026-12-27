"""Marker styles (MKS): frame times while the globe turns, per style, plus the CPU cost of placing the callout tags.
Needs the local server. Usage: python tests/perf_markers.py [desktop|phone]. SwiftShader is far below a real GPU: compare styles with style 0."""
import json
import pathlib
import sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import conftest  # noqa: E402,F401
from playwright.sync_api import sync_playwright  # noqa: E402

RUN = '''async v=>{const K=__atlas.MKS,M=__atlas.MK,w=__atlas.world,g=w.renderer().getContext(),px=new Uint8Array(4);K.set(v);await new Promise(r=>setTimeout(r,3500));
 let pl=0,n=0;const P=K.place;K.place=()=>{const t=performance.now(),l=K.last;P();if(K.last!==l){pl+=performance.now()-t;n++}};
 const f=[];let lng=20;const cam=w.pointOfView();for(let i=0;i<50;i++){w.pointOfView({lat:25,lng:lng+=.3,altitude:2},0);await new Promise(r=>requestAnimationFrame(r));
  const t=performance.now();w.renderer().render(w.scene(),w.camera());g.readPixels(0,0,1,1,g.RGBA,g.UNSIGNED_BYTE,px);f.push(performance.now()-t)}
 K.place=P;f.sort((a,b)=>a-b);return {style:v,on:M.L.filter(m=>m.on).length,renderMedianMs:+f[25].toFixed(2),renderP95Ms:+f[47].toFixed(2),placeMs:n?+(pl/n).toFixed(3):0}}'''

if __name__ == '__main__':
    ph = 'phone' in sys.argv
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
        pg = b.new_context(viewport={'width': 390, 'height': 844} if ph else {'width': 1440, 'height': 900}, is_mobile=ph, has_touch=ph).new_page()
        pg.goto('http://localhost:8765/index.html')
        pg.wait_for_function('window.__atlas&&__atlas.MK.L.length', timeout=60000)
        pg.wait_for_timeout(4000)
        pg.evaluate('__atlas.world.controls().autoRotate=false')
        for v in [0, 1, 2, 8, 9, 0]:
            print(json.dumps(pg.evaluate(RUN, v)))
        b.close()
