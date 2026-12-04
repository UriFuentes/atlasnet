import asyncio
from playwright.async_api import async_playwright
GL='/home/claude/vendor/globe.gl-2.46.2/package/dist/globe.gl.min.js'
async def run():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'])
        for name,vp,mob in [('Germany',{'width':1440,'height':900},False),('United Kingdom',{'width':390,'height':844},True)]:
            ctx=await b.new_context(viewport=vp,is_mobile=mob,has_touch=mob);pg=await ctx.new_page();errs=[]
            pg.on('pageerror',lambda e:errs.append(str(e)))
            async def route(r):
                u=r.request.url
                if 'globe.gl' in u: await r.fulfill(path=GL,content_type='application/javascript')
                elif 'fonts.g' in u: await r.abort()
                else: await r.continue_()
            await pg.route('**/*',route)
            await pg.goto('http://localhost:8765/index.html');await pg.evaluate("localStorage.clear()");await pg.reload();await pg.wait_for_timeout(9000)
            tag=name[:6].replace(' ','')
            await pg.evaluate("n=>{const e=document.createElement('button');e.dataset.country=n;document.body.append(e);e.click()}",name);await pg.wait_for_timeout(800)
            await pg.click('#card [data-tab=politics]');await pg.wait_for_timeout(2500)
            await pg.evaluate("()=>{const h=document.querySelector('#card svg.hemi');h.scrollIntoView({block:'center'})}");await pg.wait_for_timeout(300)
            await pg.click('#card [data-polmode=party]');await pg.wait_for_timeout(1300);await pg.screenshot(path=f'/home/claude/dl/pv_{tag}_0party.png')
            await pg.click('#card [data-polmode=bloc]');await pg.wait_for_timeout(1300);await pg.screenshot(path=f'/home/claude/dl/pv_{tag}_1bloc.png')
            await pg.click('#card [data-ovl]');await pg.wait_for_timeout(700)
            await pg.screenshot(path=f'/home/claude/dl/pv_{tag}_2overlay.png')
            # frame timing during the move
            await pg.evaluate("()=>{window.__f=[];let l=performance.now();const f=n=>{window.__f.push(n-l);l=n;if(window.__f.length<70)requestAnimationFrame(f)};requestAnimationFrame(f)}")
            await pg.click('#card [data-polmode=align]');await pg.wait_for_timeout(420)
            await pg.screenshot(path=f'/home/claude/dl/pv_{tag}_3mid.png');await pg.wait_for_timeout(900)
            await pg.screenshot(path=f'/home/claude/dl/pv_{tag}_4align.png')
            ft=await pg.evaluate("window.__f.slice(1)");ft=sorted(ft)
            print(name,'frames',len(ft),'median %.1fms p95 %.1fms'%(ft[len(ft)//2],ft[int(len(ft)*.95)]),errs[:3])
            await pg.click('#card [data-polmode=party]');await pg.wait_for_timeout(1200)
            await pg.screenshot(path=f'/home/claude/dl/pv_{tag}_5back.png')
            await ctx.close()
        await b.close()
asyncio.run(run())
