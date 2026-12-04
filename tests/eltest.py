import asyncio,sys,json
from playwright.async_api import async_playwright
GL='/home/claude/vendor/globe.gl-2.46.2/package/dist/globe.gl.min.js'
CASES=[c.split(':') for c in (sys.argv[1:] or ['Netherlands:legislative:d'])]
async def run():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'])
        for name,kind,dev in CASES:
            mob=dev=='m';ctx=await b.new_context(viewport={'width':390,'height':844} if mob else {'width':1440,'height':900},is_mobile=mob,has_touch=mob);pg=await ctx.new_page();errs=[]
            pg.on('pageerror',lambda e:errs.append(str(e)))
            async def route(r):
                u=r.request.url
                if 'globe.gl' in u: await r.fulfill(path=GL,content_type='application/javascript')
                elif 'fonts.g' in u: await r.abort()
                else: await r.continue_()
            await pg.route('**/*',route);await pg.goto('http://localhost:8765/index.html');await pg.wait_for_timeout(9000)
            tag=name[:6].replace(' ','')+'_'+kind[:3]+'_'+dev
            await pg.evaluate("n=>{const e=document.createElement('button');e.dataset.country=n;document.body.append(e);e.click()}",name);await pg.wait_for_timeout(700)
            await pg.click('#card [data-tab=politics]');await pg.wait_for_timeout(1500)
            await pg.click(f'#card [data-elmap={kind}]');await pg.wait_for_timeout(2600)
            if mob: await pg.evaluate("()=>{document.body.classList.remove('sideopen');const s=document.querySelector('#side');if(s)s.classList.remove('open')}")
            # hover/tap the region with the most votes
            pt=await pg.evaluate("""()=>{const S=window.__atlas.S,world=window.__atlas.world;const E=S.el;const g=E.regs.filter(r=>r.r).sort((a,b)=>(b.r.total||0)-(a.r.total||0))[0];const [lng,lat]=g.f.properties.c;const c=world.getScreenCoords(lat,lng);const box=document.querySelector('#globe').getBoundingClientRect();return [c.x+box.left,c.y+box.top,g.f.properties.n]}""")
            if mob: await pg.touchscreen.tap(pt[0],pt[1])
            else: await pg.mouse.move(pt[0]-5,pt[1]-5);await pg.mouse.move(pt[0],pt[1])
            await pg.wait_for_timeout(1500)
            dbg=await pg.evaluate("()=>({tip:!document.querySelector('#eltip').hidden,hover:!!(window.__atlas.S.el&&window.__atlas.S.el.hover),top:(document.elementFromPoint(%f,%f)||{}).id})"%(0,0)) if False else await pg.evaluate("([x,y])=>({tip:!document.querySelector('#eltip').hidden,hover:!!(window.__atlas.S.el&&window.__atlas.S.el.hover),top:(document.elementFromPoint(x,y)||{}).tagName+'#'+((document.elementFromPoint(x,y)||{}).id||(document.elementFromPoint(x,y)||{}).className)})",[pt[0],pt[1]])
            print(dbg)
            await pg.screenshot(path=f'/home/claude/dl/el_{tag}.png')
            print(name,kind,dev,'hovered',pt[2],errs[:3]);await ctx.close()
        await b.close()
asyncio.run(run())
