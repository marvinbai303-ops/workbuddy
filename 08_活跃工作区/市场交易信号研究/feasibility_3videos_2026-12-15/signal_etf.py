import pandas as pd, numpy as np, json, os
OUT='structure_out'
panel=pd.read_csv(os.path.join(OUT,'etf_shares_trading.csv'),index_col=0,parse_dates=True)
idx=pd.read_csv(os.path.join(OUT,'index_000300.csv'),parse_dates=['date']).set_index('date')
# warmup: drop first 25 trading days of each fund
r1={}; r5={}; r20={}
for c in panel.columns:
    s=panel[c].dropna()
    if len(s)==0: continue
    first=s.index[0]; pos=panel.index.get_loc(first)
    valid=panel.index[pos+25:] if pos+25 < len(panel) else panel.index[-0:]
    x=panel[c].where(panel.index>=valid[0]) if len(valid) else panel[c]*np.nan
    l=np.log(x)
    r1[c]=l.diff(); r5[c]=l.diff(5); r20[c]=l.diff(20)
R1=pd.DataFrame(r1); R5=pd.DataFrame(r5); R20=pd.DataFrame(r20)
def wins(df,q=0.005):
    lo=df.stack().quantile(q); hi=df.stack().quantile(1-q)
    return df.clip(lo,hi)
R1c=wins(R1); R5c=wins(R5); R20c=wins(R20)

def cs_z(df, minn=8):
    m=df.mean(axis=1); s=df.std(axis=1,ddof=1); n=df.notna().sum(axis=1)
    z=df.sub(m,axis=0).div(s,axis=0)
    z=z.where(n>=minn,axis=0).mean(axis=1).where(n>=minn)
    return z
def ts_z(df, win=250, minp=120, minn=8):
    zs={}
    for c in df:
        s=df[c]; m=s.rolling(win,min_periods=minp).mean(); sd=s.rolling(win,min_periods=minp).std(ddof=1)
        zs[c]=(s-m)/sd
    Z=pd.DataFrame(zs)
    return Z.mean(axis=1).where(Z.notna().sum(axis=1)>=minn)
def cs_rank(df,minn=8):
    r=df.rank(axis=1,pct=True)*2-1
    return r.where(df.notna().sum(axis=1)>=minn,axis=0).mean(axis=1).where(df.notna().sum(axis=1)>=minn)

S={}
S['cs_z_r1']=cs_z(R1c); S['cs_z_r5']=cs_z(R5c); S['cs_z_r20']=cs_z(R20c)
S['cs_rank_r1']=cs_rank(R1c)
S['ts_z_r1']=ts_z(R1c); S['ts_z_r5']=ts_z(R5c)
sig=pd.DataFrame(S)
sig['n_funds']=R1c.notna().sum(axis=1)
# fixed 20-fund sample: all 20 have valid values
sig['n_all']=panel.notna().sum(axis=1)
fixed_start=sig[sig.n_funds>=20].index.min()
print('fixed 20 starts',fixed_start, 'dynamic >=8 starts',sig[sig.n_funds>=8].index.min())
res={}
def evaluate(name,s,mask_sample,label):
    s=s[mask_sample].dropna()
    d=idx.loc[s.index]
    out={'variant':name,'sample':label,'n':int(len(s)),'start':str(s.index.min().date()),'end':str(s.index.max().date())}
    for k in ['past20','ret','fwd5','fwd20','fwd60']:
        out['corr_'+k]=float(s.corr(d[k]))
        out['spear_'+k]=float(s.rank().corr(d[k].rank()))
    # bands
    for win,minp in [(250,120),(60,40)]:
        m=s.rolling(win,min_periods=minp).mean(); sd=s.rolling(win,min_periods=minp).std()
        for k in [1,2]:
            up=(s>m+k*sd); lo=(s<m-k*sd)
            out[f'win{win}_k{k}_up_days']=int(up.sum()); out[f'win{win}_k{k}_lo_days']=int(lo.sum())
            if up.sum()>0:
                out[f'win{win}_k{k}_up_fwd20']=float(d['fwd20'][up].mean()); out[f'win{win}_k{k}_up_hit']=float((d['fwd20'][up]>0).mean())
            if lo.sum()>0:
                out[f'win{win}_k{k}_lo_fwd20']=float(d['fwd20'][lo].mean()); out[f'win{win}_k{k}_lo_hit_down']=float((d['fwd20'][lo]<0).mean())
    out['uncond_fwd20']=float(d['fwd20'].mean()); out['uncond_hit_up']=float((d['fwd20']>0).mean())
    return out
rows=[]
for name in sig.columns[:6]:
    rows.append(evaluate(name,sig[name],sig['n_funds']>=8,'dynamic>=8'))
    rows.append(evaluate(name,sig[name],sig.index>=fixed_start,'fixed20'))
for r in rows:
    print(r['variant'],r['sample'],'n',r['n'],'corr past20 %.3f ret %.3f fwd5 %.3f fwd20 %.3f fwd60 %.3f'%(r['corr_past20'],r['corr_ret'],r['corr_fwd5'],r['corr_fwd20'],r['corr_fwd60']),
          '| 250d±2 up',r.get('win250_k2_up_days',0),'fwd20 %.4f'%r.get('win250_k2_up_fwd20',np.nan),'lo',r.get('win250_k2_lo_days',0),'fwd20 %.4f'%r.get('win250_k2_lo_fwd20',np.nan))
sig.to_csv(os.path.join(OUT,'etf_signals.csv'))
json.dump(rows,open(os.path.join(OUT,'etf_signal_eval.json'),'w'),ensure_ascii=False,indent=1,default=str)
# current readings
print('\nLatest signals (2026-12-14):')
print(sig.iloc[-1].to_dict())
print('n funds',int(panel.iloc[-1].notna().sum()))
print('uncond fwd20 dynamic',idx['fwd20'].mean(),'2024+',idx.loc[fixed_start:,'fwd20'].mean())
