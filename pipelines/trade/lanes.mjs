/* Trade lanes for the Trade routes mode: shortest sea routes between major ports on Eurostat's searoute maritime network
   (20 km version, as packaged by the npm module searoute-ts, EUPL-1.2), cut into unique pieces.
   The lanes show where the sea routes run and which chokepoints they pass. They are NOT traffic counts.

   node pipelines/trade/lanes.mjs <folder with node_modules/searoute-ts> [out.json]
   Setup once, outside the repo: npm i searoute-ts@2.3.3 */
import {createRequire} from 'module';import fs from 'fs';import path from 'path';import {fileURLToPath,pathToFileURL} from 'url';
const here=path.dirname(fileURLToPath(import.meta.url)),lib=path.resolve(process.argv[2]),out=process.argv[3]||path.join(here,'../../site/data/trade-lanes.json');
const base=path.join(lib,'node_modules/searoute-ts/dist');
const {seaRoute}=await import(pathToFileURL(path.join(base,'esm/index.js')).href);
const M=createRequire(import.meta.url)(path.join(base,'data/marnet-20km.cjs'));const net=[M,M.default,...Object.values(M)].map(x=>typeof x==='string'&&x[0]==='{'?JSON.parse(x):x).find(x=>x&&x.features);
/* the simplified network sends Lombok traffic through the shallow Alas Strait next door, which big ships don't use: take that link out */
net.features=net.features.filter(f=>!f.geometry.coordinates.some(([x,y])=>x>116.5&&x<116.95&&y>-9.3&&y<-8));
const G=JSON.parse(fs.readFileSync(path.join(here,'gates.json'))).gates;
/* port: [lng, lat] */
const P={Shanghai:[122.2,30.9],Shenzhen:[114.2,22.4],Tianjin:[118,38.9],Qingdao:[120.5,36],Busan:[129.1,35],Tokyo:[139.8,35.2],Vladivostok:[131.9,42.9],Kaohsiung:[120.2,22.5],Manila:[120.7,14.5],Singapore:[103.8,1.2],Jakarta:[106.9,-5.9],Balikpapan:[117,-1.4],HoChiMinh:[107.1,10.2],
 Colombo:[79.8,6.9],Mumbai:[72.7,18.9],Karachi:[66.9,24.7],RasTanura:[50.3,26.8],RasLaffan:[51.8,25.9],Basra:[48.8,29.6],JebelAli:[55,25.1],Jeddah:[39,21.5],Mombasa:[39.8,-4.1],Durban:[31.2,-29.9],CapeTown:[18.3,-33.8],Lagos:[3.3,6.3],Luanda:[13.1,-8.8],
 Piraeus:[23.5,37.8],Novorossiysk:[37.8,44.6],Odesa:[31,46.3],Genoa:[8.9,44.2],Algeciras:[-5.4,36],Rotterdam:[3.9,52],Hamburg:[8.2,54],StPetersburg:[28.5,60],Gdansk:[18.9,54.6],Gothenburg:[11.6,57.6],
 NewYork:[-73.8,40.4],Houston:[-94.5,29.2],LosAngeles:[-118.3,33.6],Vancouver:[-124.8,48.4],Colon:[-79.9,9.5],Balboa:[-79.5,8.8],Santos:[-46.2,-24.1],BuenosAires:[-56.5,-35.5],Valparaiso:[-71.8,-33],Callao:[-77.3,-12.1],
 PortHedland:[118.5,-20],Gladstone:[151.6,-23.7],Sydney:[151.5,-33.9],Melbourne:[144.7,-38.5],Darwin:[130.6,-12.2]};
const R=[['Shanghai','Rotterdam'],['Shenzhen','Hamburg'],['Shanghai','LosAngeles'],['Shenzhen','LosAngeles'],['Busan','LosAngeles'],['Tokyo','LosAngeles'],['Qingdao','Vancouver'],['Tianjin','Vancouver'],['Shanghai','Houston'],['Tokyo','NewYork'],['Shanghai','NewYork'],
 ['Tianjin','Busan'],['Tianjin','Singapore'],['Shanghai','Busan'],['Vladivostok','Busan'],['Vladivostok','Shanghai'],['Kaohsiung','Shanghai'],['Manila','Shenzhen'],['Manila','Tokyo'],['HoChiMinh','Shanghai'],['Tokyo','Singapore'],['Kaohsiung','Tokyo'],
 ['RasTanura','Shanghai'],['RasTanura','Tokyo'],['RasLaffan','Busan'],['RasTanura','Mumbai'],['Basra','Rotterdam'],['Basra','Karachi'],['RasLaffan','Genoa'],['JebelAli','Colombo'],['RasTanura','Houston',['suez','babelmandeb']],['JebelAli','Mombasa'],['Jeddah','Singapore'],['Jeddah','Piraeus'],
 ['Shanghai','Rotterdam',['suez','babelmandeb','panama']],['Singapore','CapeTown'],['Santos','Shanghai'],['Santos','Rotterdam'],['Santos','Singapore'],['BuenosAires','Shanghai'],['Durban','Mumbai'],['CapeTown','Rotterdam'],['Luanda','Shanghai'],['Lagos','Rotterdam'],['Lagos','Houston'],['Jakarta','Durban'],
 ['Piraeus','Rotterdam'],['Novorossiysk','Piraeus'],['Odesa','Algeciras'],['Novorossiysk','Mumbai'],['Genoa','NewYork'],['Algeciras','Santos'],['StPetersburg','Rotterdam',['kiel']],['Gdansk','Rotterdam',['kiel']],['Gdansk','Gothenburg'],['StPetersburg','Mumbai',['kiel']],
 ['NewYork','Rotterdam'],['Houston','Rotterdam'],['Houston','Algeciras'],['Colon','NewYork'],['Colon','Rotterdam'],['Colon','Algeciras'],['Callao','NewYork'],['Valparaiso','Shanghai'],['Valparaiso','Santos'],['Callao','Rotterdam'],['LosAngeles','Rotterdam'],['Houston','Santos'],['Vancouver','Balboa'],
 ['PortHedland','Shanghai'],['PortHedland','Tokyo'],['PortHedland','Qingdao'],['Balikpapan','Shanghai'],['Balikpapan','Singapore'],['Gladstone','Tokyo'],['Gladstone','Mumbai'],['Sydney','Singapore'],['Sydney','LosAngeles'],['Melbourne','Colombo'],['Darwin','Shanghai'],['Gladstone','Singapore'],['Melbourne','Singapore']];
const rad=Math.PI/180;
/* km from point g to the segment a-b (flat, local scale; fine at strait size) */
function segKm(g,a,b){const k=Math.cos(g[1]*rad),d=x=>((x+540)%360)-180,ax=d(a[0]-g[0])*k,ay=a[1]-g[1],bx=ax+d(b[0]-a[0])*k,by=b[1]-g[1],dx=bx-ax,dy=by-ay,L=dx*dx+dy*dy,t=L?Math.max(0,Math.min(1,-(ax*dx+ay*dy)/L)):0;return Math.hypot(ax+t*dx,ay+t*dy)*111.2}
const routes=[];
for(const [a,b,restrictions] of R){const f=seaRoute(P[a],P[b],{network:net,...(restrictions?{restrictions}:{})});
 const g=f.geometry,c=(g.type==='MultiLineString'?g.coordinates.flat():g.coordinates).map(([x,y])=>[+((((x+540)%360)+360)%360-180).toFixed(2),+y.toFixed(2)]).filter((p,i,A)=>!i||p[0]!==A[i-1][0]||p[1]!==A[i-1][1]);
 const via=G.filter(o=>{for(let i=1;i<c.length;i++)if(segKm([o.lng,o.lat],c[i-1],c[i])<=(o.near||45))return true;return false}).map(o=>o.id);
 routes.push({a,b,c,via})}
/* unique edges, each with the chokepoints of every route that uses it; then join runs with the same set into pieces */
const E=new Map(),K=p=>p[0]+','+p[1];
for(const r of routes)for(let i=1;i<r.c.length;i++){const u=K(r.c[i-1]),v=K(r.c[i]),k=u<v?u+'|'+v:v+'|'+u;let e=E.get(k);if(!e)E.set(k,e={a:r.c[i-1],b:r.c[i],via:new Set()});for(const v of r.via)e.via.add(v)}
const adj=new Map();for(const e of E.values()){e.key=[...e.via].sort().join();for(const p of [e.a,e.b]){const k=K(p);if(!adj.has(k))adj.set(k,[]);adj.get(k).push(e)}}
const pieces=[];for(const e of E.values()){if(e.done)continue;e.done=true;const c=[e.a,e.b];
 for(const end of [1,0])for(;;){const p=end?c[c.length-1]:c[0],N=adj.get(K(p));if(N.length!==2)break;const n=N.find(x=>!x.done);if(!n||n.key!==e.key)break;n.done=true;const q=K(n.a)===K(p)?n.b:n.a;end?c.push(q):c.unshift(q)}
 pieces.push({c,via:[...e.via]})}
if(process.argv.includes('-v')){for(const r of routes)console.log(r.a+'-'+r.b,'|',r.via.join(' '));
 for(const o of G){const d=routes.map(r=>{let m=1e9;for(let i=1;i<r.c.length;i++)m=Math.min(m,segKm([o.lng,o.lat],r.c[i-1],r.c[i]));return [Math.round(m),r.a+'-'+r.b]}).sort((a,b)=>a[0]-b[0]);console.log(o.id,o.near||45,d.filter(x=>x[0]<400).slice(0,40).map(x=>x[0]).join(' '))}}
const cnt=Object.fromEntries(G.map(g=>[g.id,routes.filter(r=>r.via.includes(g.id)).length]));console.log(cnt);
const none=G.filter(g=>!cnt[g.id]).map(g=>g.id);if(none.length){console.error('no lane through:',none.join(', '));process.exitCode=1}
/* points as delta-encoded 1/100 degree, like the border files; the ends of touching pieces are the same point */
const enc=c=>{const o=[];let x=0,y=0;for(const [a,b] of c){const X=Math.round(a*100),Y=Math.round(b*100);o.push(X-x,Y-y);x=X;y=Y}return o};
const D={source:'Shortest sea routes between major ports on the Eurostat searoute maritime network (20 km), not traffic counts',url:'https://github.com/eurostat/searoute',licence:'EUPL-1.2',q:100,
 ids:G.map(g=>g.id),lanes:pieces.map(p=>({v:p.via.map(v=>G.findIndex(g=>g.id===v)).sort((a,b)=>a-b),p:enc(p.c)}))};
fs.writeFileSync(out,JSON.stringify(D));console.log(routes.length,'routes',pieces.length,'pieces',pieces.reduce((n,p)=>n+p.c.length,0),'points',fs.statSync(out).size,'bytes ->',out);
