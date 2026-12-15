import numpy as np, pandas as pd, json, os

OUT = "/Users/yangguang/WorkBuddy/2026-12-14-15-56-47/守正出奇风险平价"
ANN = 252
LOOKBACK = 252

_df = pd.read_csv(os.path.join(OUT, "nav_returns.csv"), parse_dates=["date"]).set_index("date")
R2 = _df[["r_chugao", "r_shouzheng"]].copy(); R2.columns = ["出奇组合", "守正组合"]
R4 = _df[["r_B", "r_C", "r_D", "r_E"]].copy(); R4.columns = ["富国曹晋", "易方达郑希", "财通金梓才", "东吴刘元海"]

def erc_weights(cov, max_iter=20000, tol=1e-14):
    n = cov.shape[0]; w = np.ones(n)/n
    for _ in range(max_iter):
        mrc = cov@w; rc = w*mrc; tgt = rc.sum()/n
        wn = w*np.sqrt(np.maximum(tgt,1e-20)/np.maximum(rc,1e-20)); wn = wn/wn.sum()
        if np.max(np.abs(wn-w))<tol: return wn
        w = wn
    return w

def inv_vol_weights(cov):
    s = np.sqrt(np.diag(cov)); w = 1.0/s; return w/w.sum()

def month_end_dates(idx):
    s = pd.Series(idx, index=idx); return set(s.groupby([idx.year, idx.month]).max())

# ---- 复刻引擎（局部定义，避免依赖脚本副作用） ----
def bt(R, weight_fn, rebal_dates, cost=0.0, start=None, lookback=252):
    idx_all = R.index; Rb = R.values; n_all, k = Rb.shape
    t0 = int(idx_all.get_loc(start))
    w = weight_fn(Rb[t0-lookback+1:t0+1]).copy()
    navs=[1.0]; out=[]; wts=[]; to=0.0
    for t in range(t0+1, n_all):
        r = Rb[t]; pr=float(w@r); nav=navs[-1]*(1+pr)
        w = w*(1+r)/(1+pr); w = w/w.sum()
        if idx_all[t] in rebal_dates:
            wt = weight_fn(Rb[t-lookback+1:t+1]); turn=np.abs(wt-w).sum()
            if cost>0 and turn>0: nav*= (1-turn*cost)
            to+=turn; w=wt.copy()
        navs.append(nav); out.append(idx_all[t]); wts.append(w.copy())
    return pd.Series(navs,index=[idx_all[t0]]+out), pd.DataFrame(wts,index=out,columns=R.columns), to

def stats(nav, rf=0.0):
    r=nav.pct_change().dropna(); n=len(r); yrs=n/ANN
    return dict(cagr=nav.iloc[-1]**(1/yrs)-1, vol=r.std(ddof=1)*np.sqrt(ANN),
                sharpe=(r.mean()*ANN-rf)/(r.std(ddof=1)*np.sqrt(ANN)),
                mdd=(nav/nav.cummax()-1).min())

start = R2.index[LOOKBACK]; end = R2.index[-1]
rebal = month_end_dates(R2.loc[start:].index)

print("区间:", start.date(), end.date())
print("\n========== 一、参数敏感性（两资产风险平价） ==========")
rows=[]
for lb in [60,120,252,504]:
    for freq,rd in [("月度",month_end_dates(R2.loc[R2.index[lb]:].index)),
                    ("季度",set(pd.Series(R2.index).groupby([R2.index.year,R2.index.quarter]).max()))]:
        s = R2.index[lb]
        nav,wh,to = bt(R2, lambda x: inv_vol_weights(np.cov(x.T,ddof=1)), rd, 0.0, s, lb)
        st = stats(nav); st.update(窗口=lb, 频率=freq, 年换手=to/(len(nav)/ANN), 均值出奇权重=wh.iloc[:,0].mean())
        rows.append(st)
        print(f"  回看{lb:3d}日 {freq}: 年化{st['cagr']:6.2%} 波动{st['vol']:6.2%} 夏普{st['sharpe']:5.2f} 回撤{st['mdd']:7.2%} 年换手{st['年换手']:5.1f} 平均出奇权重{st['均值出奇权重']:5.1%}")
pd.DataFrame(rows).to_csv(os.path.join(OUT,"sensitivity.csv"),index=False,encoding="utf-8-sig")

print("\n========== 二、交易成本敏感性（252日/月度） ==========")
for c in [0.0, 0.0005, 0.001, 0.002]:
    nav,_,to = bt(R2, lambda x: inv_vol_weights(np.cov(x.T,ddof=1)), rebal, c, start, 252)
    st=stats(nav); print(f"  单边成本{c*10000:4.0f}bp: 年化{st['cagr']:6.2%} 夏普{st['sharpe']:5.2f} 回撤{st['mdd']:7.2%}")

print("\n========== 三、极值参考：样本内最优夏普权重（含前视，仅作上界） ==========")
best=(None,-9)
for w in np.arange(0,1.001,0.01):
    rr = R2.loc[start:].values @ np.array([w,1-w])
    v=rr.std(ddof=1)*np.sqrt(ANN); s=(np.mean(rr)*ANN)/v
    if s>best[1]: best=((w,1-w),s,rr)
(w, s, rr)=best
cagr_best=(1+rr).prod()**(ANN/len(rr))-1
print(f"  出奇{w[0]:.0%}/守正{w[1]:.0%}: 年化波动{v:.2%} 夏普{s:.2f} 年化收益{cagr_best:.2%}")
w2 = inv_vol_weights(np.cov(R2.loc[start:].values.T,ddof=1))
rr2 = R2.loc[start:].values@w2
print(f"  全样本静态RP 出奇{w2[0]:.1%}/守正{w2[1]:.1%}: 年化波动{rr2.std(ddof=1)*np.sqrt(ANN):.2%} 夏普{(rr2.mean()*ANN)/(rr2.std(ddof=1)*np.sqrt(ANN)):.2f} 年化收益{(1+rr2).prod()**(ANN/len(rr2))-1:.2%}")

print("\n========== 四、分年度收益 ==========")
curves={}
specs={
 "RP(252/月)":(R2,lambda x: inv_vol_weights(np.cov(x.T,ddof=1))),
 "等权50/50":(R2,lambda x: np.array([.5,.5])),
 "100%出奇":(R2,lambda x: np.array([1.,0.])),
 "100%守正":(R2,lambda x: np.array([0.,1.])),
 "四基金RP":(R4,lambda x: erc_weights(np.cov(x.T,ddof=1))),
 "四基金等权":(R4,lambda x: np.array([.25]*4)),
}
tab={}
for k,(R,fn) in specs.items():
    nav,wh,to = bt(R,fn,rebal,0.0,start,252); curves[k]=nav
    yr=(1+nav.pct_change().dropna()).groupby(nav.pct_change().dropna().index.year).prod()-1
    tab[k]=yr
yrdf=pd.DataFrame(tab); print((yrdf*100).round(2).to_string())
yrdf.to_csv(os.path.join(OUT,"yearly.csv"),encoding="utf-8-sig")

print("\n========== 五、滚动相关性与风险贡献 ==========")
rc = R2["出奇组合"].rolling(252).corr(R2["守正组合"]).dropna()
print(f"  252日滚动相关: 均值{rc.mean():.3f} 区间[{rc.min():.3f},{rc.max():.3f}] 最新{rc.iloc[-1]:.3f}")
nav,wh,_ = bt(R2, lambda x: inv_vol_weights(np.cov(x.T,ddof=1)), rebal, 0.0, start, 252)
wbar=wh.mean().values
cov=R2.loc[start:].cov().values
mrc=cov@wbar; rc_share=wbar*mrc/ (wbar@mrc)
print(f"  平均权重: 出奇{wbar[0]:.3f} 守正{wbar[1]:.3f} | 事后风险贡献: 出奇{rc_share[0]:.1%} 守正{rc_share[1]:.1%}")
print(f"  权重区间: 出奇[{wh.iloc[:,0].min():.3f},{wh.iloc[:,0].max():.3f}]")
print(f"  组合实现波动: {nav.pct_change().dropna().std()*np.sqrt(ANN):.2%}  (出奇33.35% 守正17.70% 简单加权约{0.366*33.35+0.634*17.70:.2f}%)")

print("\n========== 六、分段表现 ==========")
segs=[("2021-01-15","2022-12-31"),("2023-01-01","2024-12-31"),("2025-01-01","2026-11-30")]
for a,b in segs:
    print(f"  -- {a}~{b}")
    for k in ["RP(252/月)","等权50/50","100%出奇","100%守正"]:
        s=curves[k].loc[a:b]; s=s/s.iloc[0]; r=s.pct_change().dropna()
        print(f"     {k:10s} 收益{s.iloc[-1]-1:7.2%} 波动{r.std()*np.sqrt(ANN):6.2%} 夏普{(r.mean()*ANN)/(r.std()*np.sqrt(ANN)):5.2f} 回撤{(s/s.cummax()-1).min():7.2%}")

pd.DataFrame(curves).to_csv(os.path.join(OUT,"curves_all.csv"),encoding="utf-8-sig")
print("\n输出完成")
