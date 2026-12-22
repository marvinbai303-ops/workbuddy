# -*- coding: utf-8 -*-
"""Backtest the 3-layer system on CSI300 (T+20/60/120, point-in-time daily features)."""
import pandas as pd, numpy as np, json, os
OUT='out'; os.makedirs(OUT,exist_ok=True)
df=pd.read_csv('data/feature_panel.csv',index_col=0,parse_dates=True)
for h in [1,3,5,10,20,60,120]:
    df[f'fwd{h}']=df['close'].shift(-h)/df['close']-1
# v1 composites already in panel; add v1.1 core
df['C_core']=0.50*df['s_B3']+0.25*df['s_B2']+0.25*df['s_E1']
# v1 composite per spec: 0.30E+0.45S+0.25V
df['C_v1']=0.30*df['s_E']+0.45*df['s_S']+0.25*df['s_V']
df.to_csv('data/feature_panel_bt.csv',encoding='utf-8-sig')

START, END = '2022-01-04', '2026-06-12'
d=df.loc[START:END].copy()
hs=[5,10,20,60,120]
H_PRIMARY=[20,60,120]

def rank_ic(x,y):
    m=pd.concat([x,y],axis=1).dropna()
    if len(m)<30: return None
    return float(m.iloc[:,0].rank().corr(m.iloc[:,1].rank())), int(len(m))

def nw_ols_t(y,x,lag):
    m=pd.concat([y.rename('y'),x.rename('x')],axis=1).dropna()
    n=len(m); X=np.column_stack([np.ones(n),m['x'].values]); yy=m['y'].values
    b=np.linalg.lstsq(X,yy,rcond=None)[0]; e=yy-X@b
    XtX_inv=np.linalg.inv(X.T@X)
    S=np.zeros((2,2))
    for i in range(n):
        xi=X[i]; S+= (e[i]**2)*np.outer(xi,xi)
    for l in range(1,lag+1):
        w=1-l/(lag+1); G=np.zeros((2,2))
        for i in range(l,n):
            G+= (1.0)* (e[i]*X[i])[:,None] @ (e[i-l]*X[i-l])[None,:]
        S+=w*(G+G.T)
    V=XtX_inv@S@XtX_inv
    se=np.sqrt(np.diag(V))
    return float(b[1]), float(b[1]/se[1]), n

# ---------- layer IC matrix ----------
rows=[]
scores=['s_E1','s_E2','s_E','s_B2','s_B3','s_B6','s_S','s_p','s_gap','s_mcl','s_V','C_v1','C_strat','C_fast','C_equal','C_core']
for sc in scores:
    for h in hs:
        y=f'fwd{h}'; r=rank_ic(d[sc],d[y])
        if r is None: continue
        ic,n=r; b,t,n2=nw_ols_t(d[y].rank(pct=True),d[sc].rank(pct=True),lag=h)
        rows.append(dict(score=sc,horizon=h,ic=round(ic,3),nw_t=round(t,2),n=n))
icm=pd.DataFrame(rows); icm.to_csv(OUT+'/layer_ic_matrix.csv',index=False,encoding='utf-8-sig')
print('=== IC matrix (rank IC / NW-t) ===')
piv=icm.pivot(index='score',columns='horizon',values='ic'); pivt=icm.pivot(index='score',columns='horizon',values='nw_t')
for sc in scores:
    print(f'{sc:8s}', ' '.join(f'h{h}:{piv.loc[sc,h]:+.3f}({pivt.loc[sc,h]:+.2f})' for h in hs))

# ---------- quintiles ----------
qrows=[]
for sc in ['s_E1','s_B2','s_B3','s_B6','s_E','s_S','s_V','C_v1','C_strat','C_core']:
    s=d[sc]
    q=pd.qcut(s.rank(method='first'),5,labels=False)+1
    for h in H_PRIMARY:
        g=d.groupby(q)[f'fwd{h}'].mean()*100
        qrows.append(dict(score=sc,horizon=h,**{f'Q{i}':round(g.get(i,np.nan),2) for i in [1,2,3,4,5]},long_short=round(g.get(5,np.nan)-g.get(1,np.nan),2)))
qdf=pd.DataFrame(qrows); qdf.to_csv(OUT+'/quintile_stats.csv',index=False,encoding='utf-8-sig')
print('\n=== quintile Q1/Q5/LS (fwd %) ===')
print(qdf[qdf.score.isin(['s_B3','s_E1','s_B2','s_B6','s_V','C_v1','C_strat','C_core'])].to_string(index=False))

# ---------- regime thresholds ----------
def regime_stats(sc, th=0.2):
    out=[]
    s=d[sc]
    for name,mask in [('bull',s>=th),('neutral',(s>-th)&(s<th)),('bear',s<=-th)]:
        x=d[mask]
        row=dict(score=sc,regime=name,n=len(x),share_pct=round(100*len(x)/s.notna().sum(),1))
        for h in H_PRIMARY:
            row[f'mean_h{h}']=round(x[f'fwd{h}'].mean()*100,2) if len(x) else None
            row[f'win_h{h}']=round((x[f'fwd{h}']>0).mean()*100,1) if len(x) else None
        out.append(row)
    return out
reg=[]
for sc in ['C_v1','C_strat','C_core']:
    reg+=regime_stats(sc)
regdf=pd.DataFrame(reg); regdf.to_csv(OUT+'/regime_stats.csv',index=False,encoding='utf-8-sig')
print('\n=== regime stats (threshold ±0.20) ===')
print(regdf.to_string(index=False))

# ---------- yearly IC ----------
yr=[]
for y in range(2022,2027):
    x=d[d.index.year==y]
    if len(x)<60: continue
    for sc in ['s_E1','s_E2','s_B2','s_B3','s_B6','s_S','s_V','C_v1','C_core']:
        r=rank_ic(x[sc],x['fwd60'])
        if r: yr.append(dict(year=y,score=sc,ic_fwd60=round(r[0],3),n=r[1]))
ydf=pd.DataFrame(yr).pivot(index='year',columns='score',values='ic_fwd60')
ydf.to_csv(OUT+'/yearly_ic_fwd60.csv',encoding='utf-8-sig')
print('\n=== yearly IC fwd60 ===')
print(ydf.to_string())

# ---------- random snapshot ----------
rng=np.random.default_rng(20261217)
cand=d.index[d[['s_E','s_S','s_V','s_B2','s_B3','s_B6','s_E1','s_E2','C_v1','C_core']].notna().all(axis=1)]
ri=int(rng.integers(0,len(cand)))
snap_date=cand[ri]
snap=df.loc[snap_date]
print('\n=== random snapshot ===')
print('seed 20261217 -> date',snap_date.date(),'idx pos',ri,'of',len(cand))
keys=['close','pe300','E1_pct','y10','dy20','E2_z','pe700082','B2_pct','z5','etf_sig','p','p_pct','q','gap','gap_z','trin','mcl','mcl_pct','vr','s_E1','s_E2','s_E','s_B2','s_B3','s_B6','s_S','s_p','s_gap','s_mcl','s_V','C_v1','C_strat','C_core','fwd20','fwd60','fwd120']
print(snap[keys].to_dict())
# context: next dates returns
snap_out={k:(str(v) if isinstance(v,pd.Timestamp) else (None if pd.isna(v) else float(v))) for k,v in snap[keys].items()}
json.dump({'seed':20261217,'date':str(snap_date.date()),'sample_n':int(len(cand)),'reading':snap_out},open(OUT+'/random_snapshot.json','w'),ensure_ascii=False,indent=1)

# ---------- simple strategy sim (weekly rebalance, C_core) ----------
px=df['close']; ret=px.pct_change()
idx=df.index
# Friday signal (or last trading day of week) applied next trading day's return
week=idx.to_series().dt.to_period('W')
sig_w=df['C_core'].groupby(week).last()
sig_w.index=sig_w.index.to_timestamp()
# map each date to most recent completed week signal (previous week) to avoid lookahead
d2=pd.DataFrame({'ret':ret}).dropna()
d2['week']=d2.index.to_period('W')
pos_map=df['C_core'].groupby(week).apply(lambda s: s.iloc[-1] if len(s) else np.nan)
# position for week W uses signal at last day of week W-1; approximate via shift
pos_map=pos_map.shift(1)
d2['pos']=0.5+0.5*d2['week'].map(pos_map).clip(-1,1)
d2['pos']=d2['pos'].fillna(0.5)
d2['strat']=d2['pos']*d2['ret']
d2['bh']=d2['ret']
d2=d2.loc['2022-01-04':'2026-06-12']
def perf(r):
    r=r.dropna(); nav=(1+r).cumprod(); years=len(r)/242
    ann=nav.iloc[-1]**(1/years)-1; vol=r.std()*np.sqrt(242); dd=(nav/nav.cummax()-1).min()
    return dict(total_pct=round((nav.iloc[-1]-1)*100,2),ann_pct=round(ann*100,2),vol_pct=round(vol*100,2),sharpe=round(ann/vol,2) if vol>0 else None,maxdd_pct=round(dd*100,2))
sim=dict(strategy=perf(d2['strat']),buyhold=perf(d2['bh']),avg_pos=round(float(d2['pos'].mean()*100),1),min_pos=round(float(d2['pos'].min()*100),1),max_pos=round(float(d2['pos'].max()*100),1),turnover_weekly_trades=int((d2['pos'].diff().abs()>0.05).sum()))
d2[['ret','pos','strat','bh']].to_csv(OUT+'/strategy_sim_daily.csv',encoding='utf-8-sig')
json.dump(sim,open(OUT+'/strategy_sim_summary.json','w'),ensure_ascii=False,indent=1)
print('\n=== simple weekly sim (no cost) ===')
print(json.dumps(sim,ensure_ascii=False,indent=1))
