import json, subprocess, os, concurrent.futures as cf
B=json.load(open('指增raw/blocks.json'))
need={"000300.SH","000905.SH","000852.SH","932000.CSI","883418.TI","930950.CSI"}
codes=[f['code'] for b in B['blocks'] if b['bench'] in need for f in b['funds']]
print(len(codes))
def one(c):
    out=f'指增raw/ths_fund_{c}.json'
    if os.path.exists(out) and os.path.getsize(out)>500: return c,'skip'
    raw=subprocess.run(['hithink-finance','fund','nav','--thscode',c+'.OF','--range','tyear',
                        '--format','json'],capture_output=True,text=True,timeout=120).stdout
    try:
        d=json.loads(raw); n=len((d.get('data') or {}).get('item') or [])
    except Exception:
        return c,'PARSE_FAIL'
    if n==0: return c,'EMPTY'
    open(out,'w').write(raw); return c,f'ok {n}'
with cf.ThreadPoolExecutor(6) as ex:
    for c,s in ex.map(one,codes): print(c,s,flush=True)
