import asyncio
from playwright.async_api import async_playwright
GL='/home/claude/vendor/globe.gl-2.46.2/package/dist/globe.gl.min.js'
async def run():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        pg=await b.new_page(viewport={'width':1440,'height':900})
        async def route(r):
            u=r.request.url
            if 'globe.gl' in u: await r.fulfill(path=GL,content_type='application/javascript')
            elif 'fonts.g' in u: await r.abort()
            else: await r.continue_()
        await pg.route('**/*',route);await pg.goto('http://localhost:8765/index.html');await pg.wait_for_timeout(8000)
        await pg.evaluate("n=>{const e=document.createElement('button');e.dataset.country=n;document.body.append(e);e.click()}",'United Kingdom');await pg.wait_for_timeout(600)
        await pg.click('#card [data-tab=politics]');await pg.wait_for_timeout(2000)
        # wrap rAF so we can time each animation callback's own work
        r=await pg.evaluate("""()=>new Promise(res=>{const raf=window.requestAnimationFrame,ts=[];let mine=null;
          window.requestAnimationFrame=cb=>raf(n=>{const a=performance.now();cb(n);const d=performance.now()-a;if(cb.name==='frame')ts.push(d)});
          setPolMode('align');setTimeout(()=>{window.requestAnimationFrame=raf;ts.sort((x,y)=>x-y);res([document.querySelectorAll('#card svg.hemi circle').length,ts.length,ts[ts.length>>1],ts[Math.floor(ts.length*.95)]])},1600)})""")
        print('circles %d, animation frames %d, per-frame work median %.2fms, p95 %.2fms'%tuple(r))
        await b.close()
asyncio.run(run())
