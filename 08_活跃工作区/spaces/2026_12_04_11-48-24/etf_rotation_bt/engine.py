#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ETF 半仓轮动回测引擎 v3 —— 换手预算内做「整只替换」，避免残缺持仓"""
import csv, math, os, datetime
from collections import OrderedDict

BASE = os.path.dirname(os.path.abspath(__file__))

def load(fn):
    rows = [r for r in csv.reader(open(os.path.join(BASE, fn), encoding='utf-8')) if r[0] != 'None']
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
SI = 60

def ma(s, i, w):
    if i + 1 < w: return None
    seg = s[i - w + 1:i + 1]
    if any(v is None for v in seg): return None
    return sum(seg) / w

def mom(s, i, w):
    if i < w: return None
    a, b = s[i], s[i - w]
    if not a or not b: return None
    return a / b - 1.0

ME = [(i == len(DATES) - 1) or (DATES[i][:7] != DATES[i + 1][:7]) for i in range(len(DATES))]

def stats(nav, dates, rf=0.02):
    if len(nav) < 3: return {}
    yrs = (len(nav) - 1) / 252.0
    rets = [nav[i] / nav[i - 1] - 1 for i in range(1, len(nav))]
    cagr = (nav[-1] / nav[0]) ** (1 / yrs) - 1
    mu = sum(rets) / len(rets)
    vol = (sum((r - mu) ** 2 for r in rets) / (len(rets) - 1)) ** 0.5 * math.sqrt(252)
    sharpe = (cagr - rf) / vol if vol > 0 else 0
    peak, mdd, mdd_i = nav[0], 0.0, 0
    for i, v in enumerate(nav):
        peak = max(peak, v); dd = v / peak - 1
        if dd < mdd: mdd, mdd_i = dd, i
    calmar = cagr / abs(mdd) if mdd < 0 else 0
    down = [r for r in rets if r < 0]
    ds = (sum((r - sum(down) / len(down)) ** 2 for r in down) / max(1, len(down) - 1)) ** 0.5 * math.sqrt(252) if len(down) > 1 else 0
    yr = OrderedDict()
    for i in range(1, len(nav)):
        y = dates[i][:4]
        if y not in yr: yr[y] = [nav[i - 1], nav[i]]
        else: yr[y][1] = nav[i]
    annual = OrderedDict((y, v[1] / v[0] - 1) for y, v in yr.items())
    mret, cur = [], None
    for i in range(1, len(nav)):
        m = dates[i][:7]
        if cur is None or m != cur[0]:
            if cur: mret.append(nav[i - 1] / cur[1] - 1)
            cur = (m, nav[i - 1])
    mret.append(nav[-1] / cur[1] - 1)
    r12 = [nav[i] / nav[i - 252] - 1 for i in range(252, len(nav))]
    return dict(total=nav[-1] / nav[0] - 1, cagr=cagr, vol=vol, sharpe=sharpe, mdd=mdd,
                calmar=calmar,
                sortino=(cagr - rf) / ds if ds > 0 else 0,
                win=sum(1 for r in rets if r > 0) / len(rets), annual=annual,
                month_win=sum(1 for r in mret if r > 0) / len(mret),
                mdd_date=dates[mdd_i], rets=rets,
                r12_min=min(r12) if r12 else None, r12_max=max(r12) if r12 else None,
                r12_win=(sum(1 for x in r12 if x > 0) / len(r12)) if r12 else None)

def compare(nav_s, nav_b):
    rs = [nav_s[i] / nav_s[i - 1] - 1 for i in range(1, len(nav_s))]
    rb = [nav_b[i] / nav_b[i - 1] - 1 for i in range(1, len(nav_b))]
    n = min(len(rs), len(rb)); rs, rb = rs[:n], rb[:n]
    ex = [a - b for a, b in zip(rs, rb)]
    yrs = n / 252.0
    cagr_s = (nav_s[n] / nav_s[0]) ** (1 / yrs) - 1
    cagr_b = (nav_b[n] / nav_b[0]) ** (1 / yrs) - 1
    mu_e = sum(ex) / n
    te = (sum((x - mu_e) ** 2 for x in ex) / (n - 1)) ** 0.5 * math.sqrt(252)
    mb = sum(rb) / n
    cov = sum((a - mb) * (b - mb) for a, b in zip(rs, rb)) / (n - 1)
    var = sum((b - mb) ** 2 for b in rb) / (n - 1)
    up = [(a, b) for a, b in zip(rs, rb) if b > 0]
    dn = [(a, b) for a, b in zip(rs, rb) if b < 0]
    return dict(excess=cagr_s - cagr_b, ir=(mu_e * 252) / te if te > 0 else 0, te=te,
                beta=cov / var if var else 0,
                upcap=(sum(a for a, b in up) / len(up)) / (sum(b for a, b in up) / len(up)) if up else 0,
                dncap=(sum(a for a, b in dn) / len(dn)) / (sum(b for a, b in dn) / len(dn)) if dn else 0)

def run(rot_weight=0.50, top_n=3, single_cap=0.25, buffer_rank=0, turnover_cap=2.0,
        rebal_freq='M', risk_rot=True, risk_tech=False, tech_residual=False,
        mom_fast=20, mom_slow=60, ma_short=20, ma_long=60, abs_mom=True,
        score_mode='raw', reserve=0.06, tech_band=0.05, lag=0, warmup=None, swap_margin=0.0,
        cost_rate=0.0005, budget_ratio=0.90, log_w=False,
        regime_ma=0, regime_code='沪深300', tech_regime_ma=0):
    si = warmup if warmup else max(mom_slow, min(ma_long, 120))
    nav, navs = 1.0, []
    w = {}
    trades, tby = [], {}
    wlog = []
    ledger = turnover_cap / 4.0
    cum = 0.0
    prev_month = None
    tech_w = 1.0 - rot_weight
    pending = None

    def allowed(i): return turnover_cap * (i - si) / 252.0

    def pret(i):
        r = 0.0
        for k, ww in w.items():
            if k == 'CASH' or ww == 0: continue
            p0, p1 = PRICE[k][i - 1], PRICE[k][i]
            if p0 and p1: r += ww * (p1 / p0 - 1)
        return r

    def apply(targets, i, tag=''):
        nonlocal w, ledger, cum
        cur = {k: v for k, v in w.items() if k != 'CASH' and v > 1e-9}
        tgt = {k: v for k, v in targets.items() if k != 'CASH' and v > 1e-9}
        c = 0.5 * sum(abs(tgt.get(k, 0) - cur.get(k, 0)) for k in set(cur) | set(tgt))
        s = sum(tgt.values())
        if s > 1.0 + 1e-12:
            for k in tgt: tgt[k] /= s
            s = 1.0
        neww = dict(tgt); neww['CASH'] = max(0.0, 1.0 - s)
        if c > 1e-9 and tag != 'init':
            ledger = max(0.0, ledger - c); cum += c
            y = DATES[i][:4]; tby[y] = tby.get(y, 0.0) + c
        if c > 1e-9:
            nonlocal_nav = 1.0 - cost_rate * 2 * c
            trades.append(dict(date=DATES[i], cost=round(c, 5), tag=tag,
                               hold={k: round(v, 4) for k, v in tgt.items()}))
            w = neww
            return c, nonlocal_nav
        return c, 1.0

    def scores(i):
        out = {}
        for k in IND_NAMES:
            s = IND[k]
            mf, ms = mom(s, i, mom_fast), mom(s, i, mom_slow)
            if mf is None or ms is None: continue
            m20, m60 = ma(s, i, ma_short), ma(s, i, ma_long)
            out[k] = dict(mf=mf, ms=ms, below=bool(m20 and m60 and s[i] < m20 and s[i] < m60))
        ok = [k for k in out if not out[k]['below']]
        if score_mode == 'rank':
            for f in ('mf', 'ms'):
                order = sorted(ok, key=lambda k: out[k][f])
                rk = {k: j / max(1, len(order) - 1) for j, k in enumerate(order)}
                for k in out: out[k][f + '_n'] = rk.get(k, 0.0)
            for k in out: out[k]['score'] = 0.5 * out[k]['mf_n'] + 0.5 * out[k]['ms_n']
        elif score_mode == 'zscore':
            for f in ('mf', 'ms'):
                vals = [out[k][f] for k in ok] or [0.0]
                mu = sum(vals) / len(vals)
                sd = (sum((v - mu) ** 2 for v in vals) / max(1, len(vals) - 1)) ** 0.5 or 1.0
                for k in out: out[k][f + '_n'] = (out[k][f] - mu) / sd
            for k in out: out[k]['score'] = 0.5 * out[k]['mf_n'] + 0.5 * out[k]['ms_n']
        elif score_mode == 'winsor':
            for f in ('mf', 'ms'):
                vals = sorted(out[k][f] for k in ok)
                lo = vals[int(0.05 * (len(vals) - 1))] if vals else 0.0
                hi = vals[int(0.95 * (len(vals) - 1))] if vals else 0.0
                for k in out: out[k][f + '_n'] = min(max(out[k][f], lo), hi)
            for k in out: out[k]['score'] = 0.5 * out[k]['mf_n'] + 0.5 * out[k]['ms_n']
        else:
            for k in out: out[k]['score'] = 0.5 * out[k]['mf'] + 0.5 * out[k]['ms']
        return out

    def target_list(i, sc):
        ranked = sorted([k for k in sc if (sc[k]['score'] > 0 or not abs_mom) and not sc[k]['below']],
                        key=lambda k: -sc[k]['score'])
        cur_rot = [k for k in w if k not in ('CASH', TECH) and w[k] > 1e-9]
        sel = []
        if buffer_rank and buffer_rank > 0:
            sel = [k for k in cur_rot if k in ranked and ranked.index(k) < buffer_rank]
        for k in ranked:
            if len(sel) >= top_n: break
            if k not in sel: sel.append(k)
        return sel[:top_n], ranked

    for i in range(si, N):
        if i > si:
            r = pret(i); nav *= (1 + r)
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
        if log_w: wlog.append(dict(w))
        if pending is not None and i > pending[1]:
            _c, _dr = apply(pending[0], i, tag='rebal'); nav *= _dr; navs[-1] = nav; pending = None
        m = DATES[i][:7]
        if m != prev_month:
            ledger = min(ledger + turnover_cap * budget_ratio / 12.0, turnover_cap * 0.15 + turnover_cap * budget_ratio / 6.0); prev_month = m

        if i == si:
            sc = scores(i)
            sel, _ = target_list(i, sc)
            tgt = {}
            if sel:
                per = min(rot_weight / len(sel), single_cap)
                for k in sel: tgt[k] = per
            tgt[TECH] = tech_w
            _c, _dr = apply(tgt, i, tag='init')
            nav *= _dr
            ledger = turnover_cap * budget_ratio / 12.0
            continue

        # ---- 风控：同时跌破 MA20 与 MA60 → 卖出 ----
        risk = []
        for k in [x for x, v in w.items() if x != 'CASH' and v > 1e-9]:
            if k == TECH and not risk_tech: continue
            if k != TECH and not risk_rot: continue
            s = PRICE[k]
            m20, m60 = ma(s, i, ma_short), ma(s, i, ma_long)
            if m20 and m60 and s[i] < m20 and s[i] < m60: risk.append(k)
        if risk:
            keep = {k: v for k, v in w.items() if k not in risk and k != 'CASH'}
            _c, _dr = apply(keep, i, tag='risk')
            nav *= _dr

        # ---- 调仓日 ----
        if rebal_freq == 'M': do = ME[i]
        elif rebal_freq == 'Q': do = ME[i] and DATES[i][5:7] in ('03', '06', '09', '12')
        elif rebal_freq == 'W': do = datetime.date.fromisoformat(DATES[i]).weekday() == 4
        else: do = ME[i]
        if not do: continue

        sc = scores(i)
        sel, ranked = target_list(i, sc)
        cur_rot = [k for k in w if k not in ('CASH', TECH) and w[k] > 1e-9]
        to_sell = sorted([k for k in cur_rot if k not in sel], key=lambda k: sc[k]['score'] if k in sc else -9)
        to_buy = sorted([k for k in sel if k not in cur_rot], key=lambda k: -sc[k]['score'])
        rw_eff = rot_weight
        if regime_ma:
            sref = PRICE[regime_code]
            mref = ma(sref, i, regime_ma)
            if mref and sref[i] < mref: rw_eff = 0.0
        per = min(rot_weight / max(1, len(sel)), single_cap) if sel else 0.0
        budget_left = ledger

        def build(fin):
            wper = min(rw_eff / max(1, len(fin)), single_cap) if fin else 0.0
            t = {k: wper for k in fin}
            rest = rw_eff - sum(t.values())
            tw_ = tech_w + (rest if tech_residual else 0.0)
            if tech_regime_ma:
                st_ = PRICE[TECH]
                mt_ = ma(st_, i, tech_regime_ma)
                if mt_ and st_[i] < mt_: tw_ = 0.0
            if TECH in w and abs(w[TECH] - tw_) < tech_band and not tech_residual and not tech_regime_ma:
                tw_ = w[TECH]
            t[TECH] = tw_
            c_ = 0.5 * sum(abs(t.get(k, 0) - w.get(k, 0)) for k in set(list(w) + list(t)) if k != 'CASH')
            return t, c_

        final = list(cur_rot)
        # 1) 补足空位：逐个尝试，按真实成本判断
        for nb in list(to_buy):
            if len(final) >= top_n: break
            _, c0 = build(final + [nb])
            if c0 <= budget_left + 1e-9:
                final.append(nb); to_buy.remove(nb)
        # 2) 替换：用新入选替换不在 sel 的低分持仓，无更优替代则不动
        removable = sorted([k for k in final if k not in sel],
                           key=lambda k: sc[k]['score'] if k in sc else -9)
        for old in list(removable):
            if not to_buy: break
            nb = to_buy[0]
            if swap_margin and (sc.get(nb, {}).get('score', -9) - sc.get(old, {}).get('score', -9)) < swap_margin:
                break
            trial = [k for k in final if k != old] + [nb]
            _, c0 = build(trial)
            if c0 <= budget_left + 1e-9:
                final = trial; to_buy.pop(0)
        tgt, c = build(final)
        if c <= budget_left + 1e-9 or c < 1e-9:
            if lag:
                pending = (tgt, i)
            else:
                _c, _dr = apply(tgt, i, tag='rebal')
                nav *= _dr
    if log_w:
        return navs, trades, tby, DATES[si:], wlog
    return navs, trades, tby, DATES[si:]

def bench(code):
    s = BM[code]; b = s[SI]
    return [v / b for v in s[SI:]]

if __name__ == '__main__':
    navs, tr, tby, dts = run()
    st = stats(navs, dts); yrs = len(navs) / 252
    print(f"{dts[0]}~{dts[-1]} {yrs:.2f}y NAV {navs[-1]:.3f} CAGR {st['cagr']*100:.2f}% VOL {st['vol']*100:.2f}% SR {st['sharpe']:.2f} MDD {st['mdd']*100:.2f}% Calmar {st['calmar']:.2f}")
    print(f"年化单边换手 {sum(tby.values())/yrs*100:.1f}%", {k: round(v, 2) for k, v in tby.items()})
    print("年度", {k: round(v*100, 1) for k, v in st['annual'].items()})
    for b in ['沪深300', '科技100', '800成长', '偏股基金']:
        bs = stats(bench(b), dts); cm = compare(navs, bench(b))
        print(f"{b:6s} CAGR {bs['cagr']*100:6.2f}% VOL {bs['vol']*100:5.2f}% SR {bs['sharpe']:5.2f} MDD {bs['mdd']*100:6.2f}% | 超额 {cm['excess']*100:6.2f}% IR {cm['ir']:5.2f} beta {cm['beta']:.2f}")
