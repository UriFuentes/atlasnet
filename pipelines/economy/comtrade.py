import json,subprocess,time,os
os.makedirs('/home/claude/econ/raw/ct',exist_ok=True)
R=json.load(open('/home/claude/econ/raw/ct_reporters.json'))['results']
R=[r for r in R if not r.get('isGroup') and (r.get('entryExpiredDate') is None)]
for r in R:
    code=r['reporterCode'];f=f'/home/claude/econ/raw/ct/{code}.json'
    if os.path.exists(f) and os.path.getsize(f)>200: continue
    for yr in (2024,2023,2022):
        u=f"https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode={code}&period={yr}&cmdCode=TOTAL&flowCode=X,M&partner2Code=0&customsCode=C00&motCode=0"
        out=subprocess.run(['curl','-s','--max-time','60',u],capture_output=True,text=True).stdout
        try: d=json.loads(out)
        except Exception: time.sleep(5);continue
        if d.get('data'): json.dump({'year':yr,'data':d['data']},open(f,'w'));break
        time.sleep(1.2)
    time.sleep(1.2)
print('done',len(os.listdir('/home/claude/econ/raw/ct')))
