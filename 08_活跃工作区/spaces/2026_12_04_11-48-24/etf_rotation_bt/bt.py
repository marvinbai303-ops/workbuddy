#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ETF 轮动池回测引擎 (纯标准库实现)"""
import csv, math, json, os, datetime
from collections import OrderedDict

BASE = os.path.dirname(os.path.abspath(__file__))

def load(fn):
    rows = [r for r in csv.reader(open(os.path.join(BASE, fn), encoding='utf-8')) if r[0] not in ('None',)]
    hdr = rows[0]
    names = [h.split('|')[0] for h in hdr[1:]]
    codes = [h.split('|')[1] for h in hdr[1:]]
    dates = [r[0] for r in rows[1:]]
    data = {}
    for j, n in enumerate(names, start=1):
        data[n] = [float(r[j]) if r[j] not in ('', None) else None for r in rows[1:]]
    return dates, names, codes, data

DATES, IND_NAMES, IND_CODES, IND = load('行业指数行情.csv')
_, BM_NAMES, BM_CODES, BM = load('宽基指数行情.csv')
N = len(DATES)
PRICE = dict(IND); PRICE.update(BM)
CODE = dict(zip(IND_NAMES, IND_CODES)); CODE.update(dict(zip(BM_NAMES, BM_CODES)))
TECH = '科技100'

def ma(s, i, w):
    if i + 1 < w: return None
    seg = s[i - w + 1:i + 1]
    if any(v is None for v in seg): return None
    return sum(seg) / w

def mom(s, i, w):
    if i < w: return None
    a, b = s[i], s[i - w]
    if a is None or b is None or b == 0: return None
    return a / b - 1.0

def month_end_flags(dates):
    f = [False] * len(dates)
    for i in range(len(dates)):
        f[i] = (i == len(dates) - 1) or (dates[i][:7] != dates[i + 1][:7])
    return f

ME = month_end_flags(DATES)

def stats(nav, dates, rf=0.02):
    if len(nav) < 3: return {}
    yrs = (len(nav) - 1) / 252.0
    rets = [nav[i] / nav[i - 1] - 1 for i in range(1, len(nav))]
    cagr = (nav[-1] / nav[0]) ** (1 / yrs) - 1
    vol = (sum((r - sum(rets) / len(rets)) ** 2 for r in rets) / (len(rets) - 1)) ** 0.5 * math.sqrt(252)
    sharpe = (cagr - rf) / vol if vol > 0 else 0
    peak, mdd, mdd_i = nav[0], 0.0, 0
    for i, v in enumerate(nav):
        peak = max(peak, v); dd = v / peak - 1
        if dd < mdd: mdd, mdd_i = dd, i
    calmar = cagr / abs(mdd) if mdd < 0 else 0
    down = [r for r in rets if r < 0]
    ds = (sum((r - sum(down) / len(down)) ** 2 for r in down) / (len(down) - 1)) ** 0.5 * math.sqrt(252) if len(down) > 1 else 0
    sortino = (cagr - rf) / ds if ds > 0 else 0
    win = sum(1 for r in rets if r > 0) / len(rets)
    yr = OrderedDict()
    for i in range(1, len(nav)):
        y = dates[i][:4]
        if y not in yr: yr[y] = [nav[i - 1], nav[i]]
        else: yr[y][1] = nav[i]
    annual = {y: v[1] / v[0] - 1 for y, v in yr.items()}
    mret, cur = [], None
    for i in range(1, len(nav)):
        m = dates[i][:7]
        if cur is None or m != cur[0]:
            if cur: mret.append(nav[i - 1] / cur[1] - 1)
            cur = (m, nav[i - 1])
    mret.append(nav[-1] / cur[1] - 1)
    return dict(total=nav[-1] / nav[0] - 1, cagr=cagr, vol=vol, sharpe=sharpe, mdd=mdd,
                calmar=calmar, sortino=sortino, win=win, annual=annual, months=len(mret),
                month_win=sum(1 for r in mret if r > 0) / len(mret), mdd_date=dates[mdd_i],
                rets=rets)

# ---------------- 策略核心 ----------------
def run(top_n=3, sleeve=0.50, single_cap=0.25, buffer_rank=5, turnover_budget=2.0,
        rebal_freq='M', risk_on_rotation=True, risk_on_tech=False, tech_residual=False,
        exec_lag=0, mom_fast=20, mom_slow=60, ma_short=20, ma_long=60,
        abs_mom_filter=True, seed_budget=True, verbose=False):
    si = max(mom_slow, ma_long)
    navs, nav = [], 1.0
    w = {}
    trades_log, weights_log = [], []
    tby = {}
    ledger = 0.5 if seed_budget else 0.0
    prev_month = None
    pending_target = None

    def price_ret(i):
        r = 0.0
        for k, ww in w.items():
            if k == 'CASH' or ww == 0: continue
            p0, p1 = PRICE[k][i - 1], PRICE[k][i]
            if p0 and p1: r += ww * (p1 / p0 - 1)
        return r

    def execute(targets, i, tag='', force=False, priority=None):
        nonlocal w, ledger, nav
        cur = {k: v for k, v in w.items() if k != 'CASH' and v > 1e-9}
        tgt = {k: v for k, v in targets.items() if k != 'CASH' and v > 1e-9}
        names = set(cur) | set(tgt)
        def cost_of(t):
            return 0.5 * sum(abs(t.get(k, 0) - cur.get(k, 0)) for k in set(cur) | set(t))
        c = cost_of(tgt)
        # 预算不足时按优先级从低到高撤回可选改动
        guard = 0
        while c > ledger + 1e-9 and not force and guard < 60:
            guard += 1
            cand = [k for k in set(cur) | set(tgt) if abs(tgt.get(k, 0) - cur.get(k, 0)) > 1e-9]
            if not cand: break
            cand.sort(key=lambda k: priority.get(k, 0))
            k = cand[0]
            if k in cur: tgt[k] = cur[k]
            else: tgt.pop(k, None)
            c = cost_of(tgt)
        # 现金
        s = sum(tgt.values())
        if s > 1.0:
            for k in tgt: tgt[k] /= s
            s = 1.0
        neww = dict(tgt); neww['CASH'] = max(0.0, 1.0 - s)
        if abs(c) > 1e-9:
            ledger = max(0.0, ledger - c)
            y = DATES[i][:4]
            tby[y] = tby.get(y, 0.0) + c
        w = neww
        trades_log.append(dict(date=DATES[i], cost=round(c, 6), tag=tag,
                               hold={k: round(v, 4) for k, v in tgt.items()}))
        return c

    def make_scores(i):
        out = {}
        for k in IND_NAMES:
            s = IND[k]
            mf, ms = mom(s, i, mom_fast), mom(s, i, mom_slow)
            if mf is None or ms is None: continue
            sc = 0.5 * mf + 0.5 * ms
            m20, m60 = ma(s, i, ma_short), ma(s, i, ma_long)
            below = bool(m20 and m60 and s[i] < m20 and s[i] < m60)
            out[k] = dict(score=sc, below=below, m20=mf, m60=ms)
        return out

    def build_target(i, sc):
        ranked = sorted([k for k in sc if (sc[k]['score'] > 0 or not abs_mom_filter) and not sc[k]['below']
                         ], key=lambda k: -sc[k]['score'])
        cur_rot = [k for k in w if k != 'CASH' and k != TECH and w[k] > 1e-9]
        sel = [k for k in cur_rot if k in ranked and ranked.index(k) < buffer_rank]
        for k in ranked:
            if len(sel) >= top_n: break
            if k not in sel: sel.append(k)
        sel = sel[:top_n]
        tgt = {}
        if sel:
            per = min(sleeve / len(sel), single_cap)
            for k in sel: tgt[k] = per
        if tech_residual:
            tgt[TECH] = sleeve + max(0.0, sleeve - sum(tgt.values()))
        else:
            tgt[TECH] = sleeve
        if TECH in w and abs(w[TECH] - tgt[TECH]) < 0.05 and not tech_residual:
            tgt[TECH] = w[TECH]
        return tgt, sel, ranked

    for i in range(si, N):
        first = (i == si)
        if not first:
            r = price_ret(i)
            nav *= (1 + r)
            if abs(r) > 1e-12:
                nw = {}
                for k, ww in w.items():
                    if k == 'CASH': nw[k] = ww / (1 + r)
                    else:
                        p0, p1 = PRICE[k][i - 1], PRICE[k][i]
                        rr = (p1 / p0 - 1) if (p0 and p1) else 0.0
                        nw[k] = ww * (1 + rr) / (1 + r)
                w = nw
            navs.append(nav)
        else:
            navs.append(1.0)

        m = DATES[i][:7]
        if m != prev_month:
            ledger = min(ledger + turnover_budget / 12.0, turnover_budget / 4.0)
            prev_month = m

        if first:
            # 初始建仓 50/50
            sc = make_scores(i)
            tgt, sel, ranked = build_target(i, sc)
            prio = {k: (sc[k]['score'] if k in sc else 0) for k in set(list(w) + list(tgt))}
            prio[TECH] = -1e9
            execute(tgt, i, tag='init', force=True, priority=prio)
            weights_log.append(dict(date=DATES[i], w=dict(w)))
            continue

        # 每日风控
        risk = []
        for k in [x for x, v in w.items() if x != 'CASH' and v > 1e-9]:
            if k == TECH and not risk_on_tech: continue
            if k != TECH and not risk_on_rotation: continue
            s = PRICE[k]
            m20, m60 = ma(s, i, ma_short), ma(s, i, ma_long)
            if m20 and m60 and s[i] < m20 and s[i] < m60:
                risk.append(k)
            
        if risk:
            tgt = {k: (0.0 if k in risk else v) for k, v in w.items() if k != 'CASH'}
            prio = {k: (1e9 if k in risk else 0) for k in tgt}
            execute(tgt, i, tag='risk', force=True, priority=prio)

        # 调仓日
        if rebal_freq == 'M': do = ME[i]
        elif rebal_freq == 'Q': do = ME[i] and DATES[i][5:7] in ('03', '06', '09', '12')
        elif rebal_freq == 'W': do = datetime.date.fromisoformat(DATES[i]).weekday() == 4
        else: do = ME[i]
        if do:
            sc = make_scores(i)
            tgt, sel, ranked = build_target(i, sc)
            prio = {}
            for k in set(list(w) + list(tgt)):
                prio[k] = sc[k]['score'] if k in sc else -1e9
            prio[TECH] = -1e8
            execute(tgt, i, tag='rebal', priority=prio)
        weights_log.append(dict(date=DATES[i], w=dict(w)))
    return navs, trades_log, tby, weights_log, DATES[si:]

def bench_nav(code, si):
    s = BM[code]
    b = s[si]
    return [v / b for v in s[si:]]

if __name__ == '__main__':
    si = max(60, 60)
    navs, tr, tby, wl, dts = run()
    st = stats(navs, dts)
    yrs = len(navs) / 252
    print(f"区间 {dts[0]} ~ {dts[-1]}  {len(navs)} 交易日  {yrs:.2f}年")
    print(f"净值 {navs[-1]:.4f} 年化 {st['cagr']*100:.2f}% 波动 {st['vol']*100:.2f}% 夏普 {st['sharpe']:.2f} 回撤 {st['mdd']*100:.2f}% Calmar {st['calmar']:.2f}")
    print(f"年化单边换手 {sum(tby.values())/yrs*100:.1f}%")
    print("分年换手:", {k: round(v, 3) for k, v in tby.items()})
    print("年度收益:", {k: round(v*100, 1) for k, v in st['annual'].items()})
    for b in ['沪深300', '科技100', '800成长', '偏股基金']:
        bn = bench_nav(b, si); bs = stats(bn, dts)
        print(f"{b:8s} 年化 {bs['cagr']*100:6.2f}% 波动 {bs['vol']*100:5.2f}% 夏普 {bs['sharpe']:5.2f} 回撤 {bs['mdd']*100:6.2f}%")
