"""Merge helper parts + leaders list + party colours into atlas/data/politics.json, with validation."""
import json, glob, re, sys
names=set(json.load(open('/home/claude/atlas/data/country-names.json')))
AL={'Cape Verde':'Cabo Verde'}
lead={}
for l in open('/home/claude/pol/leaders.txt',encoding='utf-8'):
    if not l.strip(): continue
    c,hs,hg=[x.strip() for x in l.split(' | ')]
    c=AL.get(c,c)
    def sp(x):
        if x=='—': return None
        t,n=x.split(': ',1); return {'title':t,'name':n}
    lead[c]={'headOfState':sp(hs),'headOfGovernment':sp(hg)}
OV=json.load(open('/home/claude/pol/overrides.json'))
colors={}
try: colors=json.load(open('/home/claude/pol/colors.json'))   # {"Country|Party name": "#hex"}
except FileNotFoundError: pass
POS={'far-left','left','centre-left','centre','centre-right','right','far-right','big-tent',None}
out={}; problems=[]
for f in sorted(glob.glob('/home/claude/pol/parts/G*.json')):
    for d in json.load(open(f)):
        c=d.get('country')
        if c not in names: problems.append(f'{f}: unknown country {c}'); continue
        if c in lead: d['leaders']=lead[c]
        ov=OV.get(c,{})
        if ov.get('leaders'): d['leaders']=ov['leaders']
        if ov.get('cabinet'): d['cabinet']=ov['cabinet']
        if ov.get('elections_next'): d.setdefault('elections',{})['next']=ov['elections_next']
        for nm,ch in (ov.get('chambers_replace') or {}).items():
            d['chambers']=[ch if x.get('name')==nm else x for x in d.get('chambers') or []]
            if not any(x.get('name')==nm for x in d['chambers']): d['chambers'].insert(0,ch)
        if ov.get('notes_add'): d['notes']=(ov['notes_add']+' '+(d.get('notes') or '')).strip()
        if ov.get('sources_add'): d['sources']=ov['sources_add']+[u for u in d.get('sources') or [] if u not in ov['sources_add']]
        for ch in d.get('chambers') or []:
            ps=ch.get('parties') or []
            for p in ps:
                if p.get('position') not in POS: p['position']=None
                p['seats']=int(p.get('seats') or 0)
                col=colors.get(f"{c}|{p['name']}")
                if col and re.fullmatch(r'#[0-9a-fA-F]{6}|#[0-9a-fA-F]{3}',col): p['color']=col
            s=sum(p['seats'] for p in ps)
            if ch.get('total') and s!=ch['total']: problems.append(f"{c} / {ch.get('name')}: seats sum {s} != total {ch['total']}")
            if not ch.get('total'): ch['total']=s
            ch['majority']=ch.get('majority') or ch['total']//2+1
        out[c]=d
missing=sorted(n for n in names if n not in out)

import glob as _g
SIDE={}
for _f in sorted(_g.glob('/home/claude/pol/side_out/*.json')):
    try: SIDE.update(json.load(open(_f)))
    except Exception as e: print('bad side file',_f,e)
SIDE_OV=json.load(open('/home/claude/pol/side_overrides.json')) if __import__('os').path.exists('/home/claude/pol/side_overrides.json') else {}
side_stats={'labelled':0,'missing':0,'bad':0}
for c,d in out.items():
    sd=dict(SIDE.get(c,{}));
    for k,v in SIDE_OV.get(c,{}).items():
        if isinstance(v,dict):
            chm=next((ch for ch in d.get('chambers') or [] if ch['name']==k),None)
            res={}
            for pk,pv in v.items():
                hit=[p['name'] for p in (chm['parties'] if chm else []) if pk in (p['name'],p.get('short'))]
                if hit: res[hit[0]]=pv
                else: print('side override: no party',c,k,pk)
            sd[k]={**sd.get(k,{}),**res}
        else: sd[k]=v
    if sd.get('_ruling'): d['ruling']=sd['_ruling']
    if sd.get('_note') and c in SIDE_OV and '_note' in SIDE_OV[c]: d['notes']=((d.get('notes') or '')+' '+sd['_note']).strip()
    if sd.get('_coalition'): d['coalition']=sd['_coalition']
    for ch in d.get('chambers') or []:
        m=sd.get(ch['name'],{})
        for p in ch['parties']:
            v=m.get(p['name'])
            if v in ('gov','support','opp','none'): p['side']=v;side_stats['labelled']+=1
            else:
                side_stats['bad' if v else 'missing']+=1
print('sides:',side_stats)
json.dump({'updated':'2026-12-03','countries':out},open('/home/claude/atlas/data/politics.json','w'),ensure_ascii=False,separators=(',',':'))
print(len(out),'countries written'); print('missing:',missing); print('problems:',len(problems)); print('\n'.join(problems[:80]))
