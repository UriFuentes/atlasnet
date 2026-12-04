import asyncio,sys
from playwright.async_api import async_playwright
GL='/home/claude/vendor/globe.gl-2.46.2/package/dist/globe.gl.min.js'
async def run():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'])
        for name,vp,mob in [('Puerto Rico',{'width':1440,'height':900},False),('Western Sahara',{'width':1440,'height':900},False)]:
            ctx=await b.new_context(viewport=vp,is_mobile=mob,has_touch=mob);pg=await ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)));pg.on('console',lambda m:errs.append(m.text) if m.type=='error' else None)
            async def route(r):
                u=r.request.url
                if 'globe.gl' in u: await r.fulfill(path=GL,content_type='application/javascript')
                elif 'fonts.g' in u: await r.abort()
                else: await r.continue_()
            await pg.route('**/*',route)
            await pg.goto('http://localhost:8765/index.html');await pg.wait_for_timeout(9000)
            tag=name[:6].replace(' ','')
            await pg.select_option('#mode','econ');await pg.wait_for_timeout(2500)
            await pg.screenshot(path=f'/home/claude/dl/eco_globe_{tag}.png')
            await pg.select_option('#ind','growth');await pg.wait_for_timeout(1200)
            await pg.screenshot(path=f'/home/claude/dl/eco_globe2_{tag}.png')
            await pg.evaluate("n=>{const e=document.createElement('button');e.dataset.country=n;document.body.append(e);e.click()}",name)
            await pg.wait_for_timeout(1500)
            await pg.screenshot(path=f'/home/claude/dl/eco_tab_{tag}.png')
            for i in (1,2,3):
                await pg.evaluate("i=>{const c=document.querySelector('#card');c.scrollTop=c.scrollHeight*i/4;const s=document.querySelector('#side');s.scrollTop=s.scrollHeight*i/4}",i)
                await pg.wait_for_timeout(400);await pg.screenshot(path=f'/home/claude/dl/eco_tab_{tag}_{i}.png')
            print(name,errs[:5]);await ctx.close()
        await b.close()
asyncio.run(run())
