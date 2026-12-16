import pandas as pd, numpy as np, json, os
BASE='raw3'
OUT='structure_out'
os.makedirs(OUT, exist_ok=True)

def load_pe(files, code):
    dfs=[]
    for f in files:
        df=pd.read_csv(os.path.join(BASE,f),encoding='utf-8-sig',dtype={'日期':str})
        col=[c for c in df.columns if 'PE' in c][0]
        df=df.rename(columns={col:'pe'})
        df=df[['日期','pe']]
        df['date']=pd.to_datetime(df['日期'],format='%Y%m%d',errors='coerce')
        df['pe']=pd.to_numeric(df['pe'],errors='coerce')
        dfs.append(df[['date','pe']].dropna())
    x=pd.concat(dfs).drop_duplicates('date').sort_values('date')
    # weekdays only
    x=x[x['date'].dt.weekday<5]
    return x.drop_duplicates('date').set_index('date')['pe']

pe001=load_pe(['pe_700001_2006_2007.csv','pe_700001_2006_2015.csv','pe_700001_2016_2018.csv','pe_700001_20y_part.csv'],'700001')
pe082=load_pe(['pe_700082_2016_2018.csv','pe_700082_10y.csv','pe_700082_5y.csv'],'700082')
print('700001',len(pe001),pe001.index.min().date(),pe001.index.max().date(),'gaps', (pd.Series(pe001.index).diff().dt.days>10).sum())
print('700082',len(pe082),pe082.index.min().date(),pe082.index.max().date())

# B2 percentiles
cur082=pe082.iloc[-1]
def pct(series, val, start):
    s=series[series.index>=pd.Timestamp(start)]
    return float((s<val).mean()*100), float((s<=val).mean()*100), len(s), float(s.min()), float(s.max()), float(s.median())
res_b2={}
for label,start in [('5y','2021-12-15'),('10y','2016-12-15')]:
    p_lt,p_le,n,mn,mx,med=pct(pe082,cur082,start)
    res_b2[label]=dict(pe=float(cur082),pct_below=p_lt,pct_le=p_le,n=n,min=mn,max=mx,median=med)
    print('B2',label,res_b2[label])
res_b2['date']='2026-12-14'; res_b2['index']='700082.TI 同花顺全A(沪深京等权)'
print('700001 current',float(pe001.iloc[-1]))

# bond 10y
dfs=[]
for f in ['cgb10y_2006_2014.csv','cgb10y_20y_part.csv']:
    df=pd.read_csv(os.path.join(BASE,f),encoding='utf-8-sig',dtype={'日期':str})
    col=[c for c in df.columns if '10年' in c][0]
    df=df.rename(columns={col:'y10'})
    df['date']=pd.to_datetime(df['日期'],errors='coerce')
    df['y10']=pd.to_numeric(df['y10'],errors='coerce')
    dfs.append(df[['date','y10']].dropna())
y=pd.concat(dfs).drop_duplicates('date').sort_values('date')
y=y[y['date'].dt.weekday<5].set_index('date')['y10']
print('y10',len(y),y.index.min().date(),y.index.max().date())

df=pd.DataFrame({'pe':pe001}).join(pd.DataFrame({'y10':y}),how='left')
df['y10']=df['y10'].ffill(limit=5)
df=df.dropna()
df['ey']=100.0/df['pe']
df['spread']=df['ey']-df['y10']
df['ret_index']=df['pe'].pct_change()*100  # not price; skip
W=1250
minp=1000
df['mean5']=df['spread'].rolling(W,min_periods=minp).mean()
df['std5']=df['spread'].rolling(W,min_periods=minp).std(ddof=1)
df['z5']=(df['spread']-df['mean5'])/df['std5']
df['up1']=df['mean5']+df['std5']; df['lo1']=df['mean5']-df['std5']
df['up2']=df['mean5']+2*df['std5']; df['lo2']=df['mean5']-2*df['std5']
# rolling 5y percentile of spread
def roll_pct(s):
    arr=s.values; out=np.full(len(arr),np.nan)
    for i in range(len(arr)):
        if i+1>=minp:
            w=arr[max(0,i-W+1):i+1]
            out[i]=(w<=arr[i]).mean()*100
    return pd.Series(out,index=s.index)
df['pct5y']=roll_pct(df['spread'])
df.to_csv(os.path.join(OUT,'b3_spread_daily.csv'))
cur=df.iloc[-1]
print('\nB3 current',df.index[-1].date(),cur.to_dict())
# 20y percentile
print('B3 spread 20y pct', (df['spread']<cur['spread']).mean()*100, 'z5',cur['z5'], 'pct5y',cur['pct5y'])
# crossing events
for name,lev in [('upper2','up2'),('lower2','lo2'),('upper1','up1'),('lower1','lo1')]:
    above=df['spread']>df[lev]
    cross_up=(above & ~above.shift(1).fillna(False))
    cross_dn=(~above & above.shift(1).fillna(False))
    print(name,'days above',int(above.sum()),'cross_up',int(cross_up.sum()),'cross_dn',int(cross_dn.sum()))
# last crossings
def crossings(col,direction='up'):
    s=df[col]; d=df['spread']
    if direction=='up': mask=(d>s)&~(d.shift(1)>s.shift(1))
    else: mask=(d<s)&~(d.shift(1)<s.shift(1))
    return [str(i.date()) for i in df.index[mask.fillna(False)]]
for lev in ['up2','lo2','up1','lo1']:
    print(lev,'up dates tail',crossings(lev,'up')[-6:],'down dates tail',crossings(lev,'down')[-6:])
# 2024H2-2025H1 events
mask=(df.index>=pd.Timestamp('2024-07-01'))&(df.index<=pd.Timestamp('2025-06-30'))
sub=df[mask]
print('\n2024H2-2025H1 spread range',float(sub.spread.min()),float(sub.spread.max()),'max z',float(sub.z5.max()),'min z',float(sub.z5.min()))
print('dates z>1.5',sub[sub.z5>1.5].index.strftime('%Y-%m-%d').tolist()[:20])
print('dates z<-1.5',sub[sub.z5<-1.5].index.strftime('%Y-%m-%d').tolist()[:20])

json.dump({'b2':res_b2,'b3_current':{k:(str(v) if isinstance(v,(pd.Timestamp,)) else float(v) if isinstance(v,(np.floating,int)) else v) for k,v in cur.items()},
           'b3_spread_20y_pct':float((df['spread']<cur['spread']).mean()*100)},open(os.path.join(OUT,'b2_b3_summary.json'),'w'),ensure_ascii=False,indent=1,default=str)
