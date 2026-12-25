"""Compare countries: main-thread cost of opening, adding, removing, hovering and closing (4 countries, China's 2,977 seats included),
next to selecting a country for scale. Needs the :8765 server. `gpu` uses the real GPU; GLOBE_GL serves a local globe.gl."""
import sys
import os
from playwright.sync_api import sync_playwright

GPU = 'gpu' in sys.argv
ARGS = ['--ignore-gpu-blocklist'] + (['--use-angle=d3d11'] if GPU and os.name == 'nt' else [] if GPU else ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
# script = the call itself, layout = style + layout it causes, long = longest task until the next 700 ms have passed
RUN = '''async ([src])=>{const f=new Function('A',src),L=[];const o=new PerformanceObserver(l=>{for(const e of l.getEntries())L.push(e.duration)});o.observe({entryTypes:['longtask']});
 const t0=performance.now();f(__atlas);const t1=performance.now();document.querySelector('#side').getBoundingClientRect();const t2=performance.now();
 await new Promise(r=>setTimeout(r,700));o.disconnect();return [t1-t0,t2-t1,Math.max(0,...L)]}'''
STEPS = [('select a country (scale)', 'A.openCountry("Spain",true)'), ('open, 4 countries', 'A.cmp.open()'), ('remove one', 'A.cmp.remove("China")'),
         ('add China back', 'A.cmp.add("China")'), ('close', 'A.closeSide()'), ('open again', 'A.cmp.open()'), ('to a country card', 'A.openCountry("Germany",true)')]
with sync_playwright() as p:
    b = p.chromium.launch(args=ARGS, headless=not GPU)
    for name, vp in (('desktop', {'viewport': {'width': 1440, 'height': 900}}), ('phone', {'viewport': {'width': 390, 'height': 844}, 'is_mobile': True, 'has_touch': True})):
        c = b.new_context(**vp)
        if os.environ.get('GLOBE_GL'):
            c.route('**/globe.gl.min.js', lambda r: r.fulfill(path=os.environ['GLOBE_GL'], content_type='application/javascript'))
        pg = c.new_page()
        pg.add_init_script("window.__atlasBoot='skip'")  # no boot power-on while timing
        pg.goto('http://localhost:8765/index.html')
        pg.wait_for_function('document.querySelector("#boot").classList.contains("gone")', timeout=90000)
        pg.wait_for_timeout(3500)
        pg.evaluate('()=>{for(const n of ["Germany","United States","China","India"])__atlas.cmp.add(n);__atlas.cmp.open()}')
        pg.wait_for_function('!document.querySelector("#cmpp .empty")', timeout=30000)
        pg.evaluate('()=>__atlas.closeSide()')
        pg.wait_for_timeout(1500)
        for label, src in STEPS:
            s, l, m = pg.evaluate(RUN, [src])
            print(f'{name:8}{label:28} script {s:6.1f} ms   layout {l:6.1f} ms   longest task {m:6.1f} ms')
        c.close()
    b.close()
