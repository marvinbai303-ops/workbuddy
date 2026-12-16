import pandas as pd, numpy as np, json, os
OUT='structure_out'
panel=pd.read_csv(os.path.join(OUT,'etf_shares_trading.csv'),index_col=0,parse_dates=True)
idx=pd.read_csv(os.path.join(OUT,'index_000300.csv'),parse_dates=['date']).set_index('date')
r1={};r5={};r20={}
for c in panel.columns:
    s=panel[c].dropna()
    if len(s)==0: continue
    pos=panel.index.get_loc(s.index[0]); st=panel.index[pos+25] if pos+25<len(panel) else None
    if st is None: continue
    x=panel[c].where(panel.index>=st); l=np.log(x)
    r1[c]=l.diff(); r5[c]=l.diff(5); r20[c]=l.diff(20)
def wins(df,q=0.005):
    return df.clip(df.stack().quantile(q),df.stack().quantile(1-q))
R={'r1':wins(pd.DataFrame(r1)),'r5':wins(pd.DataFrame(r5)),'r20':wins(pd.DataFrame(r20))}
def ts_z(df,win,minp,minn=8):
    z={}
    for c in df:
        s=df[c]; m=s.rolling(win,min_periods=minp).mean(); sd=s.rolling(win,min_periods=minp).std(ddof=1)
        z[c]=(s-m)/sd
    Z=pd.DataFrame(z); return Z.mean(axis=1).where(Z.notna().sum(axis=1)>=minn)
sig={}
for k in ['r1','r5','r20']:
    for win in [120,250]:
        sig[f'ts{win}_{k}']=ts_z(R[k],win,win//2)
sig=pd.DataFrame(sig); sig['n_funds']=R['r1'].notna().sum(axis=1)
sig.to_csv(os.path.join(OUT,'etf_signals_full.csv'))
print('n_funds start',sig[sig.n_funds>=8].index.min(),'all20',sig[sig.n_funds>=20].index.min())

def ols(y,X):
    d=pd.concat([y,X],axis=1).dropna(); yv=d.iloc[:,0].values; Xv=np.column_stack([np.ones(len(d)),d.iloc[:,1:].values])
    b=np.linalg.lstsq(Xv,yv,rcond=None)[0]; e=yv-Xv@b; n,k=Xv.shape; s2=e@e/(n-k)
    V=s2*np.linalg.inv(Xv.T@Xv); se=np.sqrt(np.diag(V)); t=b/se
    return b,t,n

def stats(name,s,mask):
    s=s[mask].dropna(); d=idx.loc[s.index]
    out={'name':name,'n':len(s),'start':str(s.index.min().date()),'end':str(s.index.max().date())}
    for k in ['past20','ret','fwd5','fwd20','fwd60']:
        out['corr_'+k]=round(float(s.corr(d[k])),3)
    # OLS fwd20 ~ signal + past20
    b,t,n=ols(d['fwd20'],pd.DataFrame({'sig':s,'past20':d['past20']}))
    out['ols_fwd20_sig_t']=round(float(t[1]),2); out['ols_fwd20_past20_t']=round(float(t[2]),2)
    out['uncond_fwd20']=round(float(d['fwd20'].mean())*100,2); out['uncond_fwd5']=round(float(d['fwd5'].mean())*100,2)
    for win,minp in [(250,120),(60,40)]:
        m=s.rolling(win,min_periods=minp).mean(); sd=s.rolling(win,min_periods=minp).std()
        for k in [1,2]:
            up=(s>m+k*sd); lo=(s<m-k*sd)
            out[f'w{win}_k{k}']={'up_days':int(up.sum()),'lo_days':int(lo.sum()),
                'up_fwd5':round(float(d['fwd5'][up].mean())*100,2) if up.sum() else None,
                'up_fwd20':round(float(d['fwd20'][up].mean())*100,2) if up.sum() else None,
                'up_hit20':round(float((d['fwd20'][up]>0).mean())*100,1) if up.sum() else None,
                'lo_fwd5':round(float(d['fwd5'][lo].mean())*100,2) if lo.sum() else None,
                'lo_fwd20':round(float(d['fwd20'][lo].mean())*100,2) if lo.sum() else None,
                'lo_hit_down20':round(float((d['fwd20'][lo]<0).mean())*100,1) if lo.sum() else None}
            # crossings
            for direction,cond,prev in [('cross_up',s>m+k*sd,s.shift(1)<=m.shift(1)+k*sd.shift(1)),('cross_dn',s<m-k*sd,s.shift(1)>=m.shift(1)-k*sd.shift(1))]:
                ev=cond & prev
                out[f'w{win}_k{k}'][direction+'_n']=int(ev.sum())
                if ev.sum(): out[f'w{win}_k{k}'][direction+'_fwd20']=round(float(d['fwd20'][ev].mean())*100,2)
    # index position at extremes (250d rolling percentile of index close)
    pct=idx['close'].rolling(250,min_periods=120).apply(lambda w:(w<=w[-1]).mean()*100,raw=True).reindex(s.index)
    m=s.rolling(250,min_periods=120).mean(); sd=s.rolling(250,min_periods=120).std()
    up=s>m+2*sd; lo=s<m-2*sd
    if up.sum(): out['idx_pct_at_up2']=round(float(pct[up].mean()),1)
    if lo.sum(): out['idx_pct_at_lo2']=round(float(pct[lo].mean()),1)
    out['idx_pct_all']=round(float(pct.mean()),1)
    return out
rows=[]
for name in sig.columns[:6]:
    rows.append(stats(name,sig[name],sig['n_funds']>=8))
for name in sig.columns[:6]:
    rows.append(stats(name+' [20fund]',sig[name],sig['n_funds']>=20))
for r in rows:
    print('\n',r['name'],'n',r['n'],'corr ret/past20/fwd5/fwd20/fwd60',r['corr_ret'],r['corr_past20'],r['corr_fwd5'],r['corr_fwd20'],r['corr_fwd60'],'OLS t sig/past',r['ols_fwd20_sig_t'],r['ols_fwd20_past20_t'])
    print('  w250k2',r['w250_k2'],'| idxpct up2/lo2/all',r.get('idx_pct_at_up2'),r.get('idx_pct_at_lo2'),r['idx_pct_all'])
    print('  w250k1 up_fwd20',r['w250_k1']['up_fwd20'],'lo_fwd20',r['w250_k1']['lo_fwd20'],'| w60k2 up',r['w60_k2']['up_fwd20'],'lo',r['w60_k2']['lo_fwd20'])
json.dump(rows,open(os.path.join(OUT,'etf_eval_full.json'),'w'),ensure_ascii=False,indent=1)
