"""Resources mode frame times (max / p95 ms, frames over 50 ms): enter, change commodity, select a country, deselect; Politics mode's enter and
select for comparison. Needs the local server. python tests/perf_res.py [swiftshader|gpu] ; GLOBE_GL=<globe.gl.min.js> where jsDelivr is blocked.
SwiftShader numbers are far below a real GPU: compare them with the baseline only."""
import os
import sys
from playwright.sync_api import sync_playwright
from perf_conf import ARGS, MODE, PHASE, URL

PHASES = [('politics enter', MODE.format(m='wp')), ('politics select', "openCountry('Chile',false)"), ('politics deselect', "__atlas.closeSide()"),
          ('resources enter', MODE.format(m='res')), ('oil -> copper', "__atlas.res.set('copper','prod')"), ('copper -> gold', "__atlas.res.set('gold')"),
          ('select', "openCountry('Chile',false)"), ('deselect', "__atlas.closeSide()"), ('importers', "__atlas.res.set('oil','imp')"), ('select importer', "openCountry('Japan',false)")]

with sync_playwright() as p:
    b = p.chromium.launch(args=ARGS)
    pg = b.new_page(viewport={'width': 1440, 'height': 900})
    pg.add_init_script("window.__atlasBoot='skip'")  # no boot power-on while timing
    pg.route('**/fonts.g*/**', lambda r: r.abort())
    if os.environ.get('GLOBE_GL'):
        pg.route('**/globe.gl.min.js', lambda r: r.fulfill(path=os.environ['GLOBE_GL'], content_type='application/javascript'))
    pg.goto(URL)
    pg.wait_for_function('document.querySelector("#boot").classList.contains("gone")', timeout=90000)
    pg.wait_for_timeout(4000)
    for name, act in PHASES:
        r = pg.evaluate(PHASE, [act, 2200])
        print(f"{name:18} max {r['max']:6} p95 {r['p95']:6} over50 {r['over50']:3} frames {r['frames']:4} long {r['longTasks'][:8]}")
    b.close()
