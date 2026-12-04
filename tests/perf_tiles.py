"""Frame timing: old globe (one 4096 texture) vs map tiles + 1:10m border lines.
Usage: python perf_tiles.py <old index.html> [new index.html]   (needs the local server on :8765)"""
import asyncio, json, sys
from playwright.async_api import async_playwright
OLD = sys.argv[1]; NEW = sys.argv[2] if len(sys.argv) > 2 else None
M = '''async ([pov,spin])=>{const w=window.__atlas.world;w.controls().autoRotate=spin>0;w.controls().autoRotateSpeed=spin;w.pointOfView(pov,0);
 await new Promise(r=>setTimeout(r,4000));const r=w.renderer();let n=0,mx=0,last=performance.now();const t0=last;
 await new Promise(res=>{function f(t){n++;mx=Math.max(mx,t-last);last=t;if(t-t0<4000)requestAnimationFrame(f);else res()}requestAnimationFrame(f)});
 return {fps:+(n/((last-t0)/1000)).toFixed(1),worstMs:Math.round(mx),calls:r.info.render.calls,tris:r.info.render.triangles,texMB:Math.round(r.info.memory.textures)}}'''
async def one(b, label, path, vp):
    ctx = await b.new_context(viewport=vp, device_scale_factor=2 if vp['width'] < 500 else 1); pg = await ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    H = open(path, encoding='utf-8').read() if path else None
    async def route(r):
        if H and r.request.url.rstrip('/').endswith(':8765') or (H and r.request.url.endswith('/index.html')): await r.fulfill(body=H, content_type='text/html')
        else: await r.continue_()
    await pg.route('**/*', route)
    await pg.goto('http://localhost:8765/'); await pg.wait_for_timeout(9000)
    Z = {'lat': 33, 'lng': 42, 'altitude': 0.2}
    for name, pov, spin in (('default spin', {'lat': 30, 'lng': 20, 'altitude': 2.2}, 3), ('zoomed still', Z, 0), ('zoomed slow spin', Z, .35), ('zoomed fast spin', Z, 3)):
        print(label, vp['width'], name, json.dumps(await pg.evaluate(M, [pov, spin])), errs[:2], flush=True)
    await ctx.close()
async def run():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
        for vp in ({'width': 1440, 'height': 900}, {'width': 390, 'height': 844}):
            await one(b, 'old', OLD, vp); await one(b, 'new', NEW, vp)
        await b.close()
asyncio.run(run())
