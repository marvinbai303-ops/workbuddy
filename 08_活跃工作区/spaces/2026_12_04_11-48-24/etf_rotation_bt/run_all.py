#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, math
import engine as E

def summarize(navs, dts, tby, label, extra=None):
    st = E.stats(navs, dts)
    yrs = len(navs) / 252
    out = dict(label=label, nav=navs[-1], cagr=st['cagr'], vol=st['vol'], sharpe=st['sharpe'],
               mdd=st['mdd'], calmar=st['calmar'], sortino=st['sortino'],
               turnover=sum(tby.values()) / yrs, annual=dict(st['annual']),
               month_win=st['month_win'], r12_min=st['r12_min'], r12_max=st['r12_max'])
    if extra: out.update(extra)
    return out

def line(o):
    return (f"{o['label']:26s} CAGR {o['cagr']*100:6.2f}% VOL {o['vol']*100:5.2f}% "
            f"SR {o['sharpe']:5.2f} MDD {o['mdd']*100:6.2f}% Calmar {o['calmar']:5.2f} TO {o['turnover']*100:5.1f}%")

if __name__ == '__main__':
    res = []
    # 基准
    for b in ['沪深300', '科技100', '800成长', '偏股基金']:
        bn = E.bench(b); st = E.stats(bn, E.DATES[E.SI:])
        o = dict(label=b, nav=bn[-1], cagr=st['cagr'], vol=st['vol'], sharpe=st['sharpe'],
                 mdd=st['mdd'], calmar=st['calmar'], turnover=0, annual=dict(st['annual']),
                 month_win=st['month_win'], r12_min=st['r12_min'], r12_max=st['r12_max'])
        res.append(o); print(line(o))

    variants = [
        ('基准: 半仓轮动+半仓科技100', dict()),
        ('无缓冲(纯Top3)', dict(buffer_rank=99)),
        ('缓冲Rank3', dict(buffer_rank=3)),
        ('两周调仓', dict(rebal_freq='W')),
        ('季度调仓', dict(rebal_freq='Q')),
        ('Top2', dict(top_n=2)),
        ('Top1', dict(top_n=1)),
        ('无均线风控', dict(risk_rot=False)),
        ('科技100也加风控', dict(risk_tech=True)),
        ('100%轮动腿', dict(rot_weight=1.0)),
        ('100%科技100', dict(rot_weight=0.0)),
        ('残余仓位补科技100', dict(tech_residual=True)),
        ('换手上限300%', dict(turnover_cap=3.0)),
    ]
    for label, kw in variants:
        navs, tr, tby, dts = E.run(**kw)
        o = summarize(navs, dts, tby, label)
        res.append(o); print(line(o))
    json.dump(res, open('results.json', 'w'), ensure_ascii=False, indent=1)
