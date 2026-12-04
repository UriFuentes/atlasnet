import asyncio, json
from playwright.async_api import async_playwright
GL='/home/claude/vendor/globe.gl-2.46.2/package/dist/globe.gl.min.js'
HTML=open('/home/claude/atlas/index.html').read().replace('const world=new Globe','const world=window.__w=new Globe').replace("const S={","const S=window.__S={").replace('function drawPolys(){','window.__dp=()=>drawPolys();function drawPolys(){')
MEASURE='''async (ms)=>{const w=window.__w;const r=w.renderer();let n=0,t0=performance.now(),worst=0,last=t0;
await new Promise(res=>{function f(t){n++;worst=Math.max(worst,t-last);last=t;if(t-t0<ms)requestAnimationFrame(f);else res()}requestAnimationFrame(f)});
const i=r.info;return {fps:+(n/((performance.now()-t0)/1000)).toFixed(1),worstFrameMs:Math.round(worst),drawCalls:i.render.calls,triangles:i.render.triangles,lines:i.render.lines,geometries:i.memory.geometries,objects:(()=>{let c=0;w.scene().traverse(()=>c++);return c})()}}'''
async def run():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'])
        ctx=await b.new_context(viewport={'width':1440,'height':900},device_scale_factor=1)
        pg=await ctx.new_page()
        async def route(r):
            u=r.request.url
            if 'globe.gl' in u: await r.fulfill(path=GL,content_type='application/javascript')
            elif u.endswith('/index.html'): await r.fulfill(body=HTML,content_type='text/html')
            elif 'fonts.g' in u: await r.abort()
            else: await r.continue_()
        await pg.route('**/*',route)
        await pg.add_init_script("window.__long=[];new PerformanceObserver(l=>{for(const e of l.getEntries())window.__long.push(Math.round(e.duration))}).observe({type:'longtask',buffered:true})")
        await pg.goto('http://localhost:8765/index.html'); await pg.wait_for_timeout(10000)
        R={}
        R['boot_longtasks_ms']=await pg.evaluate('window.__long.slice()')
        R['A_idle_baseline']=await pg.evaluate(MEASURE,3000)
        # cost of one heatmap redraw (what every click/filter does)
        R['drawPolys_ms']=await pg.evaluate("()=>{const t=performance.now();window.__dp();return Math.round(performance.now()-t)}")
        await pg.evaluate("window.__long=[]"); await pg.click('#list .item >> nth=0'); await pg.wait_for_timeout(2500)
        R['click_story_longtasks_ms']=await pg.evaluate('window.__long.slice()')
        await pg.click('#close'); await pg.wait_for_timeout(1500)
        # B: overlays off (scanline blend, vignette, panel blur)
        await pg.evaluate("()=>{document.querySelector('.scan').style.display='none';document.querySelector('.vignette').style.display='none';document.querySelectorAll('.panel,header').forEach(e=>{e.style.backdropFilter='none';e.style.webkitBackdropFilter='none'})}")
        R['B_overlays_off']=await pg.evaluate(MEASURE,3000)
        # C: no cap/side meshes for countries without news
        await pg.evaluate("()=>{const w=window.__w,H=window.__S.heat;w.polygonSideColor(()=>null).polygonCapColor(f=>{const h=H[f.properties.n];return h?'rgba(255,77,77,.3)':null})}")
        await pg.wait_for_timeout(800)
        R['C_plus_no_empty_caps']=await pg.evaluate(MEASURE,3000)
        # D: arcs off
        await pg.evaluate("()=>window.__w.arcsData([])"); await pg.wait_for_timeout(500)
        R['D_plus_arcs_off']=await pg.evaluate(MEASURE,3000)
        # E: zoom in close to trigger city labels
        await pg.evaluate("window.__long=[]")
        await pg.evaluate("()=>window.__w.pointOfView({lat:48,lng:10,altitude:0.5},0)"); await pg.wait_for_timeout(2500)
        R['zoomin_longtasks_ms']=await pg.evaluate('window.__long.slice()')
        R['E_zoomed_with_labels']=await pg.evaluate(MEASURE,3000)
        R['labels_count']=await pg.evaluate("()=>window.__w.labelsData().length")
        print(json.dumps(R,indent=1))
        await b.close()
asyncio.run(run())
