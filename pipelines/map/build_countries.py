import json, sys
from shapely.geometry import shape, mapping
from shapely.ops import unary_union
from shapely import set_precision
src=json.load(open('/home/claude/dl/countries50.geojson'))
dis=json.load(open('/home/claude/dl/disputed50.geojson'))
D={f['properties']['BRK_NAME']:shape(f['geometry']).buffer(0) for f in dis['features']}
C={}
ids={}
def unwrap(r):
    out=[list(r[0])]
    for x,y in r[1:]:
        px=out[-1][0]
        while x-px>180: x-=360
        while x-px<-180: x+=360
        out.append([x,y])
    return out
def fix(g):
    if g['type']=='Polygon': g['coordinates']=[unwrap(r) for r in g['coordinates']]
    else: g['coordinates']=[[unwrap(r) for r in p] for p in g['coordinates']]
    return g
for f in src['features']:
    n=f['properties']['name']
    g=fix(f['geometry']) if n in ('Russia','Fiji') else f['geometry']
    C[n]=shape(g).buffer(0); ids[n]=f.get('id')
def move(piece, frm, to):
    p=D[piece]
    C[frm]=C[frm].difference(p.buffer(0.02)) if frm else None
    C[to]=unary_union([C[to],p]).buffer(0)
move('Crimea','Russia','Ukraine')
move('Golan Heights','Israel','Syria')
for a,b in [('Somaliland','Somalia'),('N. Cyprus','Cyprus'),('Siachen Glacier','India')]:
    C[b]=unary_union([C[b],C.pop(a)]).buffer(0)
# friendly names
REN={'United States of America':'United States','Dem. Rep. Congo':'DR Congo','Central African Rep.':'Central African Republic','Bosnia and Herz.':'Bosnia and Herzegovina','Dominican Rep.':'Dominican Republic','Eq. Guinea':'Equatorial Guinea','S. Sudan':'South Sudan','Solomon Is.':'Solomon Islands','Marshall Is.':'Marshall Islands','N. Mariana Is.':'Northern Mariana Islands','Cayman Is.':'Cayman Islands','Falkland Is.':'Falkland Islands','Faeroe Is.':'Faroe Islands','Cook Is.':'Cook Islands','U.S. Virgin Is.':'U.S. Virgin Islands','British Virgin Is.':'British Virgin Islands','Turks and Caicos Is.':'Turks and Caicos Islands','W. Sahara':'Western Sahara','Fr. Polynesia':'French Polynesia','Fr. S. Antarctic Lands':'French Southern Lands','Heard I. and McDonald Is.':'Heard and McDonald Islands','S. Geo. and the Is.':'South Georgia','St. Vin. and Gren.':'St. Vincent and the Grenadines','Antigua and Barb.':'Antigua and Barbuda','St. Kitts and Nevis':'St. Kitts and Nevis','São Tomé and Principe':'São Tomé and Príncipe','Wallis and Futuna Is.':'Wallis and Futuna','St. Pierre and Miquelon':'St. Pierre and Miquelon','Br. Indian Ocean Ter.':'British Indian Ocean Territory','Indian Ocean Ter.':'Australian Indian Ocean Territories','Ashmore and Cartier Is.':'Ashmore and Cartier Islands','eSwatini':'Eswatini','Macedonia':'North Macedonia','Czechia':'Czechia','Côte d\'Ivoire':'Côte d\'Ivoire'}
feats=[]
for n,g in C.items():
    g=g.simplify(0.03, preserve_topology=True)
    g=set_precision(g,0.01)
    if g.is_empty: continue
    nm=REN.get(n,n)
    c=g.representative_point()
    feats.append({'type':'Feature','properties':{'n':nm,'id':ids.get(n),'c':[round(c.x,2),round(c.y,2)]},'geometry':mapping(g)})
out={'type':'FeatureCollection','features':feats}
s=json.dumps(out,separators=(',',':'))
open('/home/claude/atlas/data/countries.json','w').write(s)
print(len(feats), len(s)//1024,'KB')
print(sorted(f['properties']['n'] for f in feats)[:400])
