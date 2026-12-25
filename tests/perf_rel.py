"""Relations mode timing with the shipped data and a year of made-up briefings: script time of picking a first country (ranks and
repaints everything) and a second one (two patches). `gpu` uses the real GPU. Needs the :8765 server; GLOBE_GL as in test_calendar_ui.py."""
import json
import sys
from playwright.sync_api import sync_playwright
import os
ARGS = [] if 'gpu' in sys.argv else ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']
with sync_playwright() as p:
    b = p.chromium.launch(args=ARGS, headless='gpu' not in sys.argv)
    pg = b.new_page(viewport={'width': 1440, 'height': 900})
    pg.add_init_script("window.__atlasBoot='skip'")  # no boot power-on while timing
    if os.environ.get('GLOBE_GL'):
        pg.route('**/globe.gl.min.js', lambda r: r.fulfill(path=os.environ['GLOBE_GL'], content_type='application/javascript'))
        pg.route('**/fonts.g*/**', lambda r: r.abort())
    pg.goto('http://localhost:8765/index.html')
    pg.wait_for_function('window.__atlas&&__atlas.S.booted', timeout=90000)
    pg.select_option('#mode', 'rel')
    pg.wait_for_function('__atlas.rel.ready()')
    pg.wait_for_timeout(3000)
    r = pg.evaluate('''async()=>{const A=__atlas,D=A.S.news.days,base=D[0],t0=Date.parse(base.date);for(let i=1;i<365;i++)D.push({date:new Date(t0-i*864e5).toISOString().slice(0,10),stories:base.stories});
      const step=async(a,b)=>{const t=performance.now();A.rel.set(a,b);const s=performance.now()-t;await new Promise(r=>setTimeout(r,0));const q=performance.now()-t;await new Promise(r=>setTimeout(r,1800));return {script:+s.toFixed(1),withPaint:+q.toFixed(1),repaint:A.rel.REL.last}},o={};
      for(const [k,a,b] of [['first: United States','United States'],['second: China','United States','China'],['second: Russia','United States','Russia'],['second: France','United States','France'],['swap','France','United States'],['first: Kenya','Kenya']])o[k]=await step(a,b);return o}''')
    print(json.dumps(r, indent=1))
    b.close()
