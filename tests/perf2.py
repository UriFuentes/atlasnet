import asyncio, json, sys
from playwright.async_api import async_playwright
GL='/home/claude/vendor/globe.gl-2.46.2/package/dist/globe.gl.min.js'
def html(path): return open(path).read().replace('const world=new Globe','const world=window.__w=new Globe')
M='''async ()=>{const r=window.__w.renderer();let n=0;const t0=performance.now();await new Promise(res=>{function f(t){n++;if(t-t0<2500)requestAnimationFrame(f);else res()}requestAnimationFrame(f)});return {fps:+(n/2.5).toFixed(1),drawCalls:r.info.render.calls,triangles:r.info.render.triangles}}'''
async def one(b,label,path,shot):
    ctx=await b.new_context(viewport={'width':1440,'height':900});pg=await ctx.new_page();errs=[]
    pg.on('pageerror',lambda e:errs.append(str(e)))
    H=html(path)
    async def route(r):
        u=r.request.url
        if 'globe.gl' in u: await r.fulfill(path=GL,content_type='application/javascript')
        elif u.endswith('/index.html'): await r.fulfill(body=H,content_type='text/html')
        elif 'fonts.g' in u: await r.abort()
        else: await r.continue_()
    await pg.route('**/*',route)
    await pg.goto('http://localhost:8765/index.html');await pg.wait_for_timeout(9000)
    res=await pg.evaluate(M)
    if shot:
        await pg.screenshot(path='/home/claude/dl/2d_1.png')
        await pg.mouse.click(930,520);await pg.wait_for_timeout(2500)
        await pg.screenshot(path='/home/claude/dl/2d_2.png')
    print(label,json.dumps(res),errs[:3]);await ctx.close()
async def run():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'])
        await one(b,'3D before','/home/claude/dl/index-3d-backup.html',False)
        await one(b,'2D after ','/home/claude/atlas/index.html',True)
        await b.close()
asyncio.run(run())
