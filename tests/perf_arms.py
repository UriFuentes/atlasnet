"""Frame time with the coat of arms shown vs hidden while the globe rotates (headless Chrome + SwiftShader).
Needs the local server on :8765. Usage: python tests/perf_arms.py"""
from playwright.sync_api import sync_playwright

ARGS = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']
MEAS = '''ms=>new Promise(r=>{const f=[];let last=performance.now();const t0=last;(function L(n){f.push(n-last);last=n;
 if(n-t0<ms)requestAnimationFrame(L);else{f.shift();f.sort((a,b)=>a-b);r({mean:+(f.reduce((a,b)=>a+b,0)/f.length).toFixed(1),
 p95:+f[Math.floor(f.length*.95)].toFixed(1),n:f.length})}})(last)})'''

with sync_playwright() as p:
    b = p.chromium.launch(args=ARGS)
    pg = b.new_page(viewport={'width': 1440, 'height': 900})
    pg.add_init_script("window.__atlasBoot='skip'")  # no boot power-on while timing
    pg.goto('http://localhost:8765/index.html')
    pg.wait_for_function('document.querySelector("#boot")&&document.querySelector("#boot").classList.contains("gone")', timeout=90000)
    pg.wait_for_timeout(2800)
    pg.evaluate('()=>{const b=document.createElement("button");b.dataset.country="United States";document.body.append(b);b.click();b.remove()}')
    pg.wait_for_function('()=>__atlas.ARMS.vis&&__atlas.ARMS.mesh.visible', timeout=20000)
    pg.wait_for_timeout(3000)
    pg.evaluate('()=>{const c=__atlas.world.controls();c.autoRotate=true;c.autoRotateSpeed=2}')
    res = {}
    for k, vis in [('on', True), ('off', False), ('on2', True), ('off2', False)]:
        pg.evaluate(f'()=>{{__atlas.ARMS.mesh.visible={str(vis).lower()}}}')
        pg.wait_for_timeout(500)
        res[k] = pg.evaluate(MEAS, 5000)
        print(k, res[k], flush=True)
    b.close()
