#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json
import engine3 as E3

_t = E3.run()
dts = _t[3]
SI_V4 = E3.DATES.index(dts[0])
yrs = len(dts) / 252

def bench4(code):
    s_ = E3.PRICE[code]; b_ = s_[SI_V4]
    return [v / b_ for v in s_[SI_V4:]]

def static_mix(a, b, wa):
    sa, sb = E3.PRICE[a], E3.PRICE[b]
    w = wa; nav = 1.0; arr = [1.0]
    for i in range(SI_V4 + 1, E3.N):
        ra = sa[i] / sa[i - 1] - 1; rb = sb[i] / sb[i - 1] - 1
        r = w * ra + (1 - w) * rb; nav *= 1 + r; arr.append(nav)
        if E3.ME[i] or i == E3.N - 1: w = wa
        else:
            va = w * (1 + ra); vb = (1 - w) * (1 + rb); w = va / (va + vb)
    return arr

def pack(navs, tby=None, label=''):
    s = E3.stats(navs, dts)
    return dict(label=label, nav=navs[-1], cagr=s['cagr'], vol=s['vol'], sharpe=s['sharpe'], mdd=s['mdd'],
                mdd_date=s['mdd_date'], calmar=s['calmar'], annual=dict(s['annual']), month_win=s['month_win'],
                turnover=(sum(tby.values()) / yrs) if tby else 0.0)

out = dict(meta=dict(start=dts[0], end=dts[-1], years=round(yrs, 3), days=len(dts)))

runs = {}
navs, tr, tby, _ = E3.run(); runs['main'] = (navs, tby, 'A 主方案：MA120 / 无缓冲')
navs, tr, tby, _ = E3.run(regime_buf=0.02); runs['buf2'] = (navs, tby, 'B 主方案 + 2%缓冲')
navs, tr, tby, _ = E3.run(regime_buf=0.03); runs['buf3'] = (navs, tby, 'C 主方案 + 3%缓冲')
navs, tr, tby, _ = E3.run(regime_buf=0.02, throttle=True); runs['thr'] = (navs, tby, 'D 2%缓冲 + 200%换手节流')
navs, tr, tby, _ = E3.run(tech_w=0.0, rot_w=1.0, top_n=3, min_equity=1.0, regime_buf=0.02)
runs['notech'] = (navs, tby, 'E 无科技100 + 2%缓冲')
runs['static50'] = (static_mix('科技100', '红利低波', 0.5), None, 'F 静态：科技100 / 红利低波 50/50')
runs['static40'] = (static_mix('科技100', '红利低波', 0.4), None, '静态：科技100 / 红利低波 40/60')

out['tbl'] = {}
for k, (nv, tb, lb) in runs.items():
    out['tbl'][k] = pack(nv, tb, lb)
for c in ['科技100', '红利低波', '中证全指', '沪深300', '偏股基金']:
    out['tbl'][c] = pack(bench4(c), None, c)

keys = ['main', 'buf2', 'notech', 'static50']
b = {c: bench4(c) for c in ['科技100', '红利低波', '中证全指']}
ser = []
for i in range(0, len(dts), 5):
    ser.append([dts[i]] + [round(runs[k][0][i], 4) for k in keys] + [round(b[c][i], 4) for c in ['科技100', '红利低波', '中证全指']])
ser.append([dts[-1]] + [round(runs[k][0][-1], 4) for k in keys] + [round(b[c][-1], 4) for c in ['科技100', '红利低波', '中证全指']])
out['series'] = ser
out['cols'] = keys + ['科技100', '红利低波', '中证全指']

dd = {}
for k in ['main', 'static50']:
    nv = runs[k][0]; peak = nv[0]; a = []
    for v in nv:
        peak = max(peak, v); a.append(v / peak - 1)
    dd[k] = a
out['dd'] = [[dts[i]] + [round(dd['main'][i], 4), round(dd['static50'][i], 4)] for i in range(0, len(dts), 5)]

sweep = []
for bb in [0, 0.01, 0.015, 0.02, 0.025, 0.03, 0.035, 0.04, 0.05]:
    nv, tr, tb, _ = E3.run(regime_buf=bb); s = E3.stats(nv, dts)
    sweep.append(dict(label=f'{bb*100:.1f}%', cagr=s['cagr'], vol=s['vol'], sharpe=s['sharpe'],
                      mdd=s['mdd'], turnover=sum(tb.values()) / yrs))
out['sweep'] = sweep
conf = []
for c in [1, 2, 3]:
    nv, tr, tb, _ = E3.run(confirm=c); s = E3.stats(nv, dts)
    conf.append(dict(label=f'连续{c}月确认', cagr=s['cagr'], vol=s['vol'], sharpe=s['sharpe'],
                     mdd=s['mdd'], turnover=sum(tb.values()) / yrs))
out['confirm'] = conf

navs, tr, tby, dts2, wl, rh = E3.run(log_w=True)
on_map = {d[:7]: on for d, on in rh}
row = []; prev = navs[0]
mon_last = {}
for i in range(1, len(dts2)):
    mon_last[dts2[i][:7]] = navs[i]
for m in sorted(mon_last):
    v = mon_last[m]
    row.append([m, round(v / prev - 1, 4), bool(on_map.get(m))])
    prev = v
out['monthly'] = [r for r in row if r[0][:4] in ('2021', '2022', '2023')]
json.dump(out, open('v4_data.json', 'w'), ensure_ascii=False, indent=1)
for k, v in out['tbl'].items():
    print(f"{k:10s}{v['label'][:34]:36s}{v['cagr']*100:7.2f}%{v['vol']*100:6.1f}%{v['sharpe']:6.2f}{v['mdd']*100:7.1f}%{v['turnover']*100:6.0f}%")
print('sweep', [(s['label'], round(s['cagr']*100, 2)) for s in sweep])
print('confirm', [(s['label'], round(s['cagr']*100, 2)) for s in conf])
