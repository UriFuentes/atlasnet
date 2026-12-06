"""Stacked story markers frame timing: hovering a stack idle vs. cycling it with the wheel every 150 ms, plus the cost of one step.
Needs the local server (python -m http.server 8765 --directory site). SwiftShader numbers are far below a real GPU;
use them to compare idle vs. cycling, and the browser pane / a phone for absolute figures."""
import json
import sys
import pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_stack_ui import ARGS, boot, scr, sync_playwright  # noqa: E402

REC = '''()=>{window.__fr=[];let last=performance.now();window.__run=true;(function loop(t){if(!__run)return;__fr.push(t-last);last=t;requestAnimationFrame(loop)})(last)}'''
STOP = '''()=>{__run=false;const fr=__fr.slice(2).sort((a,b)=>a-b);
 return {frames:fr.length,medianMs:+fr[fr.length>>1].toFixed(2),p95Ms:+fr[Math.floor(fr.length*.95)].toFixed(2),maxMs:+fr[fr.length-1].toFixed(1)}}'''
STEP = '''()=>{const n=200,t0=performance.now();for(let i=0;i<n;i++)dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowDown'}));return +((performance.now()-t0)/n).toFixed(3)}'''


def window(pg, wheel):
    pg.evaluate(REC)
    for _ in range(20):
        if wheel:
            pg.mouse.wheel(0, 100)
        pg.wait_for_timeout(150)
    return pg.evaluate(STOP)


if __name__ == '__main__':
    with sync_playwright() as p:
        b = p.chromium.launch(args=ARGS)
        pg = boot(b)
        x, y = scr(pg, 'jer')
        pg.mouse.move(x, y)
        pg.wait_for_timeout(300)
        assert pg.evaluate('__atlas.STK.list.length') == 3
        idle, cyc = window(pg, False), window(pg, True)
        step = pg.evaluate(STEP)
        print(json.dumps({'idle': idle, 'cycling': cyc, 'msPerStep': step, 'errors': pg.errors[:3]}))
        ok = cyc['medianMs'] <= idle['medianMs'] * 1.10 + 1 and cyc['p95Ms'] <= idle['p95Ms'] * 1.15 and not pg.errors
        print('PASS' if ok else 'FAIL')
        b.close()
