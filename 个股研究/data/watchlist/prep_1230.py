import json,glob,datetime,statistics as st

D="2026-12-29"
bars={}
for f in glob.glob('raw/hist_1230_b*.json'):
    d=json.load(open(f,encoding='utf-8'))
    for it in d['data']['item']:
        code=it['thscode'].split('.')[0]
        rows=[]
        for r in it['item']:
            dt=datetime.datetime.utcfromtimestamp(r['date_ms']/1000+8*3600).strftime('%Y-%m-%d')
            rows.append(dict(date=dt,o=r['open_price'],h=r['high_price'],l=r['low_price'],c=r['close_price'],v=r['volume'],amt=r['turnover']))
        rows.sort(key=lambda x:x['date'])
        bars[code]=rows

raw=json.load(open('mx_zixuan_我的自选股列表_raw.json',encoding='utf-8'))
dl=raw['data']['allResults']['result']['dataList']
def pick(r,sub,dt=D):
    for k in r:
        if sub in k and f'{{{dt}}}' in k: return r[k]
    for k in r:
        if sub in k: return r[k]
    return None
def num(s):
    if s is None: return None
    s=str(s).strip()
    if s in ('','-','--'): return None
    try:
        if s.endswith('万亿'): return float(s[:-2])*10000
        if s.endswith('亿'): return float(s[:-1])
        if s.endswith('万'): return float(s[:-1])*1e-4
        return float(s.replace(',',''))
    except: return None

features={}; three={}; hist3={}; snap={}
for r in dl:
    code=r['SECURITY_CODE']
    b=bars.get(code)
    assert b and b[-1]['date']==D, (code, b[-1]['date'] if b else None)
    # snapshot
    last=b[-1]; prev=b[-2]
    fcap=num(pick(r,'CIRCULATION_MARKET_VALUE'))
    mcap=num(pick(r,'TOAL_MARKET_VALUE'))
    pe=num(pick(r,'PE_D'))
    turn_raw=num(pick(r,'TURNOVER_RATE'))
    lb=num(pick(r,'LIANGBI'))
    pb=num(pick(r,'_PB'))
    close=last['c']; chg=round((close/prev['c']-1)*100,2)
    amp=round((last['h']-last['l'])/prev['c']*100,2)
    amt=round(last['amt']/1e8,2)
    float_sh=fcap*1e8/close if fcap else None
    turn=round(last['v']/float_sh*100,2) if float_sh else turn_raw
    snap[code]=dict(code=code,name=r['SECURITY_SHORT_NAME'],mkt=r.get('MARKET_SHORT_NAME'),
        price=round(close,2),chg=chg,high=round(last['h'],2),low=round(last['l'],2),turn=turn,lb=lb,
        amt=amt,pe=pe,pb=pb,mcap=mcap,fcap=fcap,amp=amp)
    # features
    n=len(b)
    tos=[x['v']/float_sh*100 for x in b] if float_sh else None
    today_turn=tos[-1] if tos else None
    def pct(w,v):
        eq=sum(1 for x in w if x==v); lt=sum(1 for x in w if x<v)
        return round((lt+0.5*eq)/len(w)*100,1)
    tp={}
    for N in (10,20,60):
        w=tos[-N:] if len(tos)>=N else tos
        tp[str(N)]=pct(w,tos[-1])
    covered = n>=250
    prev250=b[-251:-1] if len(b)>250 else b[:-1]
    yhigh_prev=max(x['h'] for x in prev250) if prev250 else None
    newHigh = bool(covered and last['h']>=yhigh_prev) if covered else None
    yhigh=max(x['h'] for x in b[-250:])
    features[code]=dict(turnPct=tp,newHigh=newHigh,yhigh=round(yhigh,2),nhist=n,covered=covered,turnToday=round(today_turn,2) if today_turn else None)
    # three day
    l3=b[-3:]; pre=b[-4]['c'] if len(b)>=4 else None
    cum=1.0; ok=True
    for x in l3:
        pass
    prevc=pre
    for x in l3:
        if prevc is None: ok=False;break
        prevc=x['c']
    if pre:
        cum=(l3[-1]['c']/pre-1)*100
        amp3=(max(x['h'] for x in l3)-min(x['l'] for x in l3))/pre*100
        three[code]=dict(cum3=round(cum,2),amp3=round(amp3,2))
    rows=[]
    prevc=None
    for i,x in enumerate(b):
        if i>0: prevc=b[i-1]['c']
        rows.append(dict(date=x['date'],close=round(x['c'],2),
            chg=round((x['c']/prevc-1)*100,2) if prevc else None,
            amp=round((x['h']-x['l'])/prevc*100,2) if prevc else None,
            amt=round(x['amt']/1e8,2)))
    hist3[code]=rows[-3:]

json.dump(dict(features=features,three=three),open('stock_features.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
json.dump(hist3,open('history_3d.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
json.dump(snap,open('snapshot_1229.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('stocks',len(snap),'features',len(features),'three',len(three))
print('no three',[c for c in snap if c not in three])
print('newHigh true',[ (c,snap[c]['name']) for c in snap if features[c]['newHigh']])
print('not covered',[(c,snap[c]['name'],features[c]['nhist']) for c in snap if not features[c]['covered']])
for c in list(snap)[:5]:
    print(c,snap[c]['name'],snap[c]['chg'],snap[c]['amp'],snap[c]['turn'],features[c]['turnPct'],three.get(c))
