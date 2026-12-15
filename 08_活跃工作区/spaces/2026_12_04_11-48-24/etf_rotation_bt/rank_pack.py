#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""rank 打分专题：数据打包"""
import json, math, statistics as st
import engine as E

B = dict(abs_mom=False, lag=1, budget_ratio=0.93, cost_rate=0.0005)
CFG = [
    ('raw', '原始收益率打分（现行）', {}),
    ('rank', '截面百分位打分', dict(score_mode='rank')),
    ('zscore', 'Z-Score 标准化打分', dict(score_mode='zscore')),
    ('winsor', '5%/95% 缩尾打分', dict(score_mode='winsor')),
    ('opt', '优化版：rank + 趋势过滤', dict(score_mode='rank', regime_ma=200, risk_rot=False)),
    ('opt_stop', '优化版：rank + 趋势过滤（保留逐只止损）', dict(score_mode='rank', regime_ma=200)),
]
res = {}
for key, label, kw in CFG:
    p = dict(B); p.update(kw)
    navs, tr, tby, dts = E.run(**p)
    res[key] = dict(navs=navs, tby=tby, tr=tr, dts=dts, label=label)

dts = res['raw']['dts']
yrs = len(dts) / 252
out = dict(meta=dict(start=dts[0], end=dts[-1], years=round(yrs, 3), days=len(dts)))

# 指标
rows = []
for key, label, _ in CFG:
    nv = res[key]['navs']; s = E.stats(nv, dts); to = sum(res[key]['tby'].values()) / yrs
    rows.append(dict(key=key, label=label, nav=nv[-1], cagr=s['cagr'], vol=s['vol'], sharpe=s['sharpe'],
                     mdd=s['mdd'], mdd_date=s['mdd_date'], calmar=s['calmar'], turnover=to,
                     annual=dict(s['annual']), month_win=s['month_win'], sortino=s['sortino']))
out['rows'] = rows
out['bench'] = {}
for b in ['沪深300', '科技100', '800成长', '偏股基金']:
    bn = E.bench(b); s = E.stats(bn, dts)
    out['bench'][b] = dict(nav=bn[-1], cagr=s['cagr'], vol=s['vol'], sharpe=s['sharpe'],
                           mdd=s['mdd'], annual=dict(s['annual']))

# 子区间
i_split = dts.index('2023-07-31')
def cg(nv, a, b): return (nv[b] / nv[a]) ** (252 / (b - a)) - 1
for r in rows:
    nv = res[r['key']]['navs']
    r['h1'] = cg(nv, 0, i_split); r['h2'] = cg(nv, i_split, len(nv) - 1)

# 净值序列（周频）
series = []
for i in range(0, len(dts), 5):
    series.append([dts[i]] + [round(res[k]['navs'][i], 4) for k, _, _ in CFG] + [round(E.bench('科技100')[i], 4)])
series.append([dts[-1]] + [round(res[k]['navs'][-1], 4) for k, _, _ in CFG] + [round(E.bench('科技100')[-1], 4)])
out['series'] = series
out['series_cols'] = [k for k, _, _ in CFG] + ['科技100']

# 回撤（优化版 vs raw）
dd = []
for k in ['raw', 'opt']:
    nv = res[k]['navs']; peak = nv[0]; arr = []
    for v in nv:
        peak = max(peak, v); arr.append(v / peak - 1)
    dd.append(arr)
out['dd'] = [[dts[i]] + [round(dd[0][i], 4), round(dd[1][i], 4)] for i in range(0, len(dts), 5)]

# 打分机制统计
w20s, std20s, std60s, rhos, overlaps = [], [], [], [], []
pairs = []
for i in range(E.SI, E.N):
    if not E.ME[i]: continue
    names, m20, m60 = [], [], []
    for k in E.IND_NAMES:
        s = E.IND[k]
        if None in (s[i], s[i - 20], s[i - 60]): continue
        names.append(k); m20.append(s[i] / s[i - 20] - 1); m60.append(s[i] / s[i - 60] - 1)
    if len(names) < 20: continue
    s20 = st.pstdev(m20); s60 = st.pstdev(m60)
    rho = sum((a - sum(m20) / len(m20)) * (b - sum(m60) / len(m60)) for a, b in zip(m20, m60)) / (len(m20) - 1) / (s20 * s60)
    std20s.append(s20); std60s.append(s60); rhos.append(rho)
    w20s.append(s20 / (s20 + s60))
    raw = [0.5 * a + 0.5 * b for a, b in zip(m20, m60)]
    def rp(v):
        o = sorted(range(len(v)), key=lambda z: v[z]); r = [0] * len(v)
        for j, z in enumerate(o): r[z] = j / (len(v) - 1)
        return r
    rk = [0.5 * a + 0.5 * b for a, b in zip(rp(m20), rp(m60))]
    tr_ = [names[j] for j in sorted(range(len(raw)), key=lambda z: -raw[z])[:3]]
    tk_ = [names[j] for j in sorted(range(len(rk)), key=lambda z: -rk[z])[:3]]
    overlaps.append(len(set(tr_) & set(tk_)))
    if len(pairs) < 8:
        pairs.append(dict(date=E.DATES[i][:7], raw=tr_, rank=tk_, overlap=len(set(tr_) & set(tk_)),
                          std20=round(s20, 4), std60=round(s60, 4)))

s20 = st.mean(std20s); s60 = st.mean(std60s); rho = st.mean(rhos)
v20 = 0.25 * s20 ** 2; v60 = 0.25 * s60 ** 2; cov = 0.5 * rho * s20 * s60
vt = v20 + v60 + cov
out['mech'] = dict(std20=s20, std60=s60, rho=rho, w20=s20 / (s20 + s60),
                   share20=v20 / vt, share60=v60 / vt, sharecov=cov / vt,
                   overlap=st.mean(overlaps), same3=overlaps.count(3) / len(overlaps),
                   same0=overlaps.count(0) / len(overlaps), n=len(overlaps),
                   pairs=pairs)
out['overlap_dist'] = {k: overlaps.count(k) / len(overlaps) for k in range(4)}

# 参数敏感性（优化版）
sweep = []
for w in [100, 120, 150, 180, 200, 250, 300]:
    p = dict(B, score_mode='rank', regime_ma=w, risk_rot=False)
    nv, tr, tby, _ = E.run(**p); s = E.stats(nv, dts)
    sweep.append(dict(label=f'趋势MA{w}', cagr=s['cagr'], vol=s['vol'], sharpe=s['sharpe'], mdd=s['mdd'],
                      turnover=sum(tby.values()) / yrs))
for code in ['沪深300', '偏股基金', '800成长', '科技100']:
    p = dict(B, score_mode='rank', regime_ma=200, risk_rot=False, regime_code=code)
    nv, tr, tby, _ = E.run(**p); s = E.stats(nv, dts)
    sweep.append(dict(label=f'参照{code}', cagr=s['cagr'], vol=s['vol'], sharpe=s['sharpe'], mdd=s['mdd'],
                      turnover=sum(tby.values()) / yrs))
for br in [0.93, 1.1, 1.5, 3.0]:
    p = dict(B, score_mode='rank', regime_ma=200, risk_rot=False, budget_ratio=br)
    nv, tr, tby, _ = E.run(**p); s = E.stats(nv, dts)
    sweep.append(dict(label=f'换手预算×{br}', cagr=s['cagr'], vol=s['vol'], sharpe=s['sharpe'], mdd=s['mdd'],
                      turnover=sum(tby.values()) / yrs))
out['sweep'] = sweep

# 换手对比
for r in rows:
    r['to_by_year'] = dict(res[r['key']]['tby'])

json.dump(out, open('rank_report_data.json', 'w'), ensure_ascii=False, indent=1)
for r in rows:
    print(f"{r['label'][:26]:28s} CAGR {r['cagr']*100:6.2f}% VOL {r['vol']*100:5.1f}% SR {r['sharpe']:5.2f} "
          f"MDD {r['mdd']*100:6.2f}% TO {r['turnover']*100:5.0f}% H1 {r['h1']*100:5.1f}% H2 {r['h2']*100:5.1f}%")
print('mechanism:', {k: (round(v, 3) if isinstance(v, float) else v) for k, v in out['mech'].items() if k != 'pairs'})
print('overlap dist', out['overlap_dist'])
