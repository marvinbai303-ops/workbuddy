#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, math, collections
import engine as E

BASE = dict(abs_mom=False, lag=1, budget_ratio=0.93, cost_rate=0.0005)
navs, tr, tby, dts = E.run(**BASE)
st = E.stats(navs, dts)
yrs = len(navs) / 252
out = {}
out['meta'] = dict(start=dts[0], end=dts[-1], days=len(navs), years=round(yrs, 3),
                   n_ind=len(E.IND_NAMES), rf=0.02, cost_bp=5)
out['main'] = dict(nav=navs[-1], cagr=st['cagr'], vol=st['vol'], sharpe=st['sharpe'],
                   mdd=st['mdd'], mdd_date=st['mdd_date'], calmar=st['calmar'],
                   sortino=st['sortino'], month_win=st['month_win'],
                   annual=dict(st['annual']), turnover=sum(tby.values()) / yrs,
                   turnover_by_year=dict(tby), r12_min=st['r12_min'], r12_max=st['r12_max'])

# 基准
bm = {}
for b in ['沪深300', '科技100', '800成长', '偏股基金']:
    bn = E.bench(b); bs = E.stats(bn, dts); cm = E.compare(navs, bn)
    bm[b] = dict(nav=bn[-1], cagr=bs['cagr'], vol=bs['vol'], sharpe=bs['sharpe'], mdd=bs['mdd'],
                 mdd_date=bs['mdd_date'], calmar=bs['calmar'], annual=dict(bs['annual']),
                 excess=cm['excess'], ir=cm['ir'], te=cm['te'], beta=cm['beta'],
                 upcap=cm['upcap'], dncap=cm['dncap'], month_win=bs['month_win'],
                 r12_min=bs['r12_min'], r12_max=bs['r12_max'])
out['bench'] = bm

# 50/50 科技100+现金 基线
def tech_cash():
    s = E.BM['科技100']; w = 0.5; nav = 1.0; arr = [1.0]
    for i in range(E.SI + 1, E.N):
        rr = s[i] / s[i - 1] - 1
        r = w * rr; nav *= (1 + r); w = w * (1 + rr) / (1 + r); arr.append(nav)
        if E.ME[i] or i == E.N - 1: w = 0.5
    return arr
tc = tech_cash(); ts = E.stats(tc, dts)
out['baseline_tech_cash'] = dict(nav=tc[-1], cagr=ts['cagr'], vol=ts['vol'], sharpe=ts['sharpe'], mdd=ts['mdd'], calmar=ts['calmar'])

# 业绩归因：按真实日频权重
navs2, tr2, tby2, dts2, wl = E.run(**dict(BASE, log_w=True))
c_tech = c_rot = 0.0
for k in range(1, len(navs2)):
    i = E.SI + k
    for name, ww in wl[k - 1].items():
        if name == 'CASH' or ww <= 0: continue
        p0, p1 = E.PRICE[name][i - 1], E.PRICE[name][i]
        if not p0 or not p1: continue
        r = p1 / p0 - 1
        if name == '科技100': c_tech += r * ww
        else: c_rot += r * ww
import math as _m
logret = sum(_m.log(navs2[i] / navs2[i - 1]) for i in range(1, len(navs2))) / yrs
import statistics
avg_t = statistics.mean([x.get('科技100', 0) for x in wl])
avg_r = statistics.mean([sum(v for kk, v in x.items() if kk not in ('CASH', '科技100')) for x in wl])
avg_c = statistics.mean([x.get('CASH', 0) for x in wl])
ab = {}
for i in range(1, len(wl)):
    i2 = E.SI + i
    for name, ww in wl[i - 1].items():
        if name == 'CASH' or ww <= 0: continue
        p0, p1 = E.PRICE[name][i2 - 1], E.PRICE[name][i2]
        if not p0 or not p1: continue
        y = dts2[i][:4]
        d = ab.setdefault(y, [0.0, 0.0, 0.0])
        r = p1 / p0 - 1
        if name == '科技100': d[0] += r * ww
        else: d[1] += r * ww
out['attrib'] = dict(tech_half=c_tech / yrs, rotation=c_rot / yrs, total=logret,
                     sum=c_tech / yrs + c_rot / yrs,
                     avg_tech=avg_t, avg_rot=avg_r, avg_cash=avg_c)
out['attrib_year'] = {y: [round(v[0], 4), round(v[1], 4)] for y, v in ab.items()}

# 年度基准表
ann = {}
for y in st['annual']:
    ann[y] = dict(strategy=st['annual'][y])
    for b in bm:
        ann[y][b] = bm[b]['annual'].get(y)
    ann[y]['tech_cash'] = None
out['annual_table'] = ann

# 净值曲线（周频采样）
series = []
for i in range(0, len(navs), 5):
    series.append([dts[i], round(navs[i], 4)] + [round(E.bench(b)[i], 4) for b in ['沪深300', '科技100', '800成长', '偏股基金']])
series.append([dts[-1], round(navs[-1], 4)] + [round(E.bench(b)[-1], 4) for b in ['沪深300', '科技100', '800成长', '偏股基金']])
out['series'] = series

# 回撤
peak, dds = navs[0], []
for i, v in enumerate(navs):
    peak = max(peak, v); dds.append([dts[i], round(v / peak - 1, 4)])
out['dd'] = dds[::5]

# 持仓频次
freq = collections.Counter()
for t in tr:
    if t['tag'] in ('rebal', 'init'):
        for k in t['hold']:
            if k != '科技100': freq[k] += 1
out['hold_freq'] = [[k, E.CODE.get(k, ''), v] for k, v in freq.most_common(12)]
out['n_rebal'] = sum(1 for t in tr if t['tag'] == 'rebal')
out['n_risk'] = sum(1 for t in tr if t['tag'] == 'risk')

# 滚动12月超额 vs 沪深300/科技100
roll = []
bn300 = E.bench('沪深300'); btech = E.bench('科技100')
for i in range(252, len(navs), 5):
    r_s = navs[i] / navs[i - 252] - 1
    roll.append([dts[i], round(r_s, 4), round(bn300[i] / bn300[i - 252] - 1, 4), round(btech[i] / btech[i - 252] - 1, 4)])
out['rolling12'] = roll

json.dump(out, open('report_data.json', 'w'), ensure_ascii=False, indent=1)
print(json.dumps({k: out[k] for k in ['meta', 'main', 'baseline_tech_cash', 'attrib']}, ensure_ascii=False, indent=1))
print('bench:')
for b, v in bm.items():
    print(' ', b, {k: round(v[k], 4) if isinstance(v[k], float) else v[k] for k in ['cagr', 'vol', 'sharpe', 'mdd', 'excess', 'ir', 'beta']})
print('rebal', out['n_rebal'], 'risk', out['n_risk'])
