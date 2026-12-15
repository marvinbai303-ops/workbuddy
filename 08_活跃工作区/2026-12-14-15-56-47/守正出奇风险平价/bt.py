import numpy as np, pandas as pd, json, os

OUT = "/Users/yangguang/WorkBuddy/2026-12-14-15-56-47/守正出奇风险平价"
df = pd.read_csv(os.path.join(OUT, "nav_returns.csv"), parse_dates=["date"]).set_index("date")
ANN = 252

R2 = df[["r_chugao", "r_shouzheng"]].copy()            # 两个组合（净值层）
R4 = df[["r_B", "r_C", "r_D", "r_E"]].copy()           # 四只基金（底层）
R2.columns = ["出奇组合", "守正组合"]
R4.columns = ["富国曹晋", "易方达郑希", "财通金梓才", "东吴刘元海"]

# ---------- ERC 求解 ----------
def erc_weights(cov, max_iter=20000, tol=1e-14):
    n = cov.shape[0]
    w = np.ones(n) / n
    for _ in range(max_iter):
        mrc = cov @ w
        rc = w * mrc
        tgt = rc.sum() / n
        w_new = w * np.sqrt(np.maximum(tgt, 1e-20) / np.maximum(rc, 1e-20))
        w_new = w_new / w_new.sum()
        if np.max(np.abs(w_new - w)) < tol:
            return w_new
        w = w_new
    return w

def inv_vol_weights(cov):
    s = np.sqrt(np.diag(cov))
    w = 1.0 / s
    return w / w.sum()

# ---------- 回测引擎 ----------
def backtest(R, weight_fn, rebal_dates, cost=0.0, start=None):
    idx_all = R.index
    Rb = R.values
    n_all, k = Rb.shape
    t0 = 0 if start is None else int(idx_all.get_loc(start))
    w_target = weight_fn(Rb[max(0, t0 - LOOKBACK + 1):t0 + 1])
    w_hold = w_target.copy()
    outs, wts, navs = [], [], [1.0]
    turnover_tot, n_rebal = 0.0, 0
    for t in range(t0 + 1, n_all):
        r = Rb[t]
        pr = float(np.dot(w_hold, r))
        nav = navs[-1] * (1 + pr)
        w_hold = w_hold * (1 + r) / (1 + pr)
        w_hold = w_hold / w_hold.sum()
        if idx_all[t] in rebal_dates:
            w_target = weight_fn(Rb[max(0, t - LOOKBACK + 1):t + 1])
            turn = np.abs(w_target - w_hold).sum()
            if cost > 0 and turn > 0:
                nav *= (1 - turn * cost)
            turnover_tot += turn
            n_rebal += 1
            w_hold = w_target.copy()
        navs.append(nav)
        outs.append(idx_all[t])
        wts.append(w_hold.copy())
    return (pd.Series(navs, index=[idx_all[t0]] + outs),
            pd.DataFrame(wts, index=outs, columns=R.columns),
            turnover_tot, n_rebal)

def metrics(nav, name, rf=0.0):
    r = nav.pct_change().dropna()
    n = len(r)
    yrs = n / ANN
    cagr = nav.iloc[-1] ** (1/yrs) - 1
    vol = r.std(ddof=1) * np.sqrt(ANN)
    sharpe = (r.mean()*ANN - rf) / vol
    dn = nav / nav.cummax() - 1
    mdd = dn.min()
    m = (1+r).groupby([r.index.year, r.index.month]).prod() - 1
    mdd_dur = 0
    peak = nav.cummax()
    under = (nav < peak)
    cur = 0
    for u in under:
        cur = cur + 1 if u else 0
        mdd_dur = max(mdd_dur, cur)
    return dict(策略=name, 年化收益=cagr, 年化波动=vol, 夏普=sharpe,
                最大回撤=mdd, 卡玛=cagr/abs(mdd) if mdd < 0 else np.nan,
                月胜率=(m > 0).mean(), 最好月=m.max(), 最差月=m.min(),
                累计收益=nav.iloc[-1]-1, 交易日数=n,
                回撤持续交易日=mdd_dur,
                期数=yrs)

# ---------- 再平衡日 ----------
def month_end_dates(idx):
    s = pd.Series(idx, index=idx)
    return set(s.groupby([idx.year, idx.month]).max())

results = []
curves = {}
weights = {}

LOOKBACK = 252
# 公共起点：两资产/四资产都需要 252 个观测
first_valid = max(R2.index[0], R4.index[0])
start_date = R2.loc[first_valid:].index[LOOKBACK]  # 第253个交易日
rebal = month_end_dates(R2.loc[start_date:].index)

specs = [
    ("A. 两资产风险平价（出奇+守正, 252日, 月度再平衡）", R2, lambda x: inv_vol_weights(np.cov(x.T, ddof=1))),
    ("B. 两资产等权 50/50（月度再平衡）", R2, lambda x: np.array([0.5, 0.5])),
    ("C. 100% 出奇组合", R2, lambda x: np.array([1.0, 0.0])),
    ("D. 100% 守正组合", R2, lambda x: np.array([0.0, 1.0])),
    ("E. 四基金风险平价（替代25/25/25/25, 252日, 月度再平衡）", R4, lambda x: erc_weights(np.cov(x.T, ddof=1))),
    ("F. 四基金等权 25%（原出奇组合口径）", R4, lambda x: np.array([0.25]*4)),
]

for name, R, fn in specs:
    nav, wh, to, nr = backtest(R, fn, rebal, cost=0.0, start=start_date)
    curves[name] = nav
    weights[name] = wh
    m = metrics(nav, name)
    m["年换手率"] = to / (len(nav)/ANN)
    results.append(m)
    print(f"{name:58s} 年化{m['年化收益']:7.2%} 波动{m['年化波动']:7.2%} 夏普{m['夏普']:5.2f} 回撤{m['最大回撤']:7.2%}")

res = pd.DataFrame(results)
res.to_csv(os.path.join(OUT, "metrics.csv"), index=False, encoding="utf-8-sig")
pd.DataFrame(curves).to_csv(os.path.join(OUT, "curves.csv"), encoding="utf-8-sig")

print("\n区间:", start_date.date(), "->", R2.index[-1].date(), " 交易日:", len(curves[specs[0][0]]))
print("\n平均权重:")
for name, _, _ in specs[:2] + specs[4:]:
    print(f"  {name[:12]:12s}", np.round(weights[name].mean().values, 4), list(weights[name].columns))

# 事后风险贡献校验（两资产RP）
navA = curves[specs[0][0]]
whA = weights[specs[0][0]]
print("\n两资产RP：出奇权重区间", round(whA.iloc[:,0].min(),4), "-", round(whA.iloc[:,0].max(),4))
print("四基金RP：权重均值", np.round(weights[specs[4][0]].mean().values,4))

# 期间收益/波动归因
for name in [specs[0][0], specs[4][0]]:
    nav = curves[name]; r = nav.pct_change().dropna()
    print(f"\n{name[:14]} 期间累计 {nav.iloc[-1]-1:.2%} 年化波动 {r.std()*np.sqrt(252):.2%}")

json.dump({"start": str(start_date.date()), "end": str(R2.index[-1].date())},
          open(os.path.join(OUT, "meta.json"), "w"))
print("\n样本期相关系数矩阵(日):\n", R2.corr().round(4))
print("\n四基金相关:\n", R4.corr().round(4))
print("\n四基金年化波动:", (R4.std(ddof=1)*np.sqrt(252)).round(4).to_dict())
