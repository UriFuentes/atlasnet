"""Conflict mode frame timing per phase: enter the mode, select the biggest war, deselect, select the admin1 conflict with
the most provinces, back to News. Desktop 1440x900, then phone 390x844 with 4x CPU throttle. Prints max / p95 frame ms.
Needs the local server (python -m http.server 8765 --directory site). Usage: python tests/perf_conf.py [swiftshader|gpu]. SwiftShader numbers are far below a real GPU:
use them to compare versions; the plan's bar is desktop max frame <= 50 ms in every phase."""
import json
import sys
from playwright.sync_api import sync_playwright

URL = 'http://localhost:8765/index.html'
MODE_ARG = sys.argv[1] if len(sys.argv) > 1 else 'swiftshader'  # 'gpu' = the machine's real GPU (D3D11), as in perf_fly.py
ARGS = {'gpu': ['--enable-gpu', '--ignore-gpu-blocklist', '--use-angle=d3d11', '--enable-zero-copy'],
        'swiftshader': ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']}[MODE_ARG]
# run an action, then keep sampling frames for `ms`; frame gaps + long tasks while it settles
PHASE = '''async([act,ms])=>{const lt=[];const ob=new PerformanceObserver(l=>{for(const e of l.getEntries())lt.push(Math.round(e.duration))});
 ob.observe({entryTypes:['longtask']});const fr=[];let last=performance.now(),run=true;
 (function loop(t){if(!run)return;fr.push(t-last);last=t;requestAnimationFrame(loop)})(last);
 await (new Function('return (async()=>{'+act+'})()'))();await new Promise(r=>setTimeout(r,ms));run=false;ob.disconnect();
 fr.sort((a,b)=>a-b);return {frames:fr.length,p95:+fr[Math.floor(fr.length*.95)].toFixed(1),max:+fr[fr.length-1].toFixed(1),
  over50:fr.filter(x=>x>50).length,longTasks:lt}}'''
MODE = "const s=document.querySelector('#mode');s.value='{m}';s.dispatchEvent(new Event('change'));"


def run(b, label, vp, throttle=1):
    ctx = b.new_context(viewport=vp, is_mobile=vp['width'] < 768)
    pg = ctx.new_page(); errs = []
    pg.add_init_script("window.__atlasBoot='skip'")  # no boot power-on while timing
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.route('**/fonts.g*/**', lambda r: r.abort())
    pg.goto(URL); pg.wait_for_function('()=>document.querySelector("#boot")&&document.querySelector("#boot").classList.contains("gone")', timeout=90000)
    pg.wait_for_timeout(4000)
    if throttle > 1:
        ctx.new_cdp_session(pg).send('Emulation.setCPUThrottlingRate', {'rate': throttle})
    D = json.load(open('site/data/conflicts.json', encoding='utf-8'))
    C = json.load(open('site/data/conflicts/control.json', encoding='utf-8'))
    war = D['conflicts'][0]['id']
    adm = max((k for k in C if k != 'q'), key=lambda k: sum(len(a.get('regions') or []) for a in C[k]['areas']), default=None)
    phases = [('enter', MODE.format(m='conf') + "await new Promise(r=>{const i=setInterval(()=>{if(__atlas.conf.loaded()){clearInterval(i);r()}},50)})"),
              ('select ' + war, f"await __atlas.conf.open('{war}',true)"),
              ('deselect', "__atlas.conf.deselect()")]
    if adm:
        phases.append(('select ' + adm, f"await __atlas.conf.open('{adm}',true)"))
        phases.append(('deselect 2', "__atlas.conf.deselect()"))
        phases.append(('select (no flight) ' + adm, f"__atlas.CONF_AREAS_RESET&&__atlas.CONF_AREAS_RESET();await __atlas.conf.open('{adm}',false)"))
    phases.append(('back to news', MODE.format(m='news')))
    out = {}
    for name, act in phases:
        out[name] = pg.evaluate(PHASE, [act, 2500])
    print(label, json.dumps(out), errs[:3])
    ctx.close()
    return out


if __name__ == '__main__':
    with sync_playwright() as p:
        b = p.chromium.launch(args=ARGS)
        d = run(b, 'desktop 1440x900', {'width': 1440, 'height': 900})
        run(b, 'phone 390x844 4x CPU', {'width': 390, 'height': 844}, throttle=4)
        b.close()
        bad = {k: v['max'] for k, v in d.items() if v['max'] > 50}
        print('desktop max <= 50 ms in every phase:', 'PASS' if not bad else f'FAIL {bad}')
