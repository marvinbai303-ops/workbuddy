#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v4：80%股票仓位下限 + 中证全指MA120择时 + 红利低波填仓 + 动量行业"""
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
_, BM_NAMES, BM_CODES, BM = load('宽基指数行情2.csv')
_, _, _, ZZ = load('中证全指.csv')
ZZQZ = ZZ['中证全指']
N = len(DATES)
PRICE = dict(IND); PRICE.update(BM); PRICE['中证全指'] = ZZQZ
CODE = dict(zip(IND_NAMES, IND_CODES)); CODE.update(dict(zip(BM_NAMES, BM_CODES)))
CODE['中证全指'] = '000985.CSI'
TECH = '科技100'
DEF = '红利低波'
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
    down = [r for r in rets if r < 0]
    ds = (sum((r - sum(down) / len(down)) ** 2 for r in down) / max(1, len(down) - 1)) ** 0.5 * math.sqrt(252) if len(down) > 1 else 0
    yr = OrderedDict()
    for i in range(1, len(nav)):
        y = dates[i][:4]
        if y not in yr: yr[y] = [nav[i - 1], nav[i]]
        else: yr[y][1] = nav[i]
    mret, cur = [], None
    for i in range(1, len(nav)):
        m = dates[i][:7]
        if cur is None or m != cur[0]:
            if cur: mret.append(nav[i - 1] / cur[1] - 1)
            cur = (m, nav[i - 1])
    mret.append(nav[-1] / cur[1] - 1)
    r12 = [nav[i] / nav[i - 252] - 1 for i in range(252, len(nav))]
    return dict(total=nav[-1] / nav[0] - 1, cagr=cagr, vol=vol, sharpe=sharpe, mdd=mdd,
                mdd_date=dates[mdd_i], calmar=cagr / abs(mdd) if mdd < 0 else 0,
                sortino=(cagr - rf) / ds if ds > 0 else 0,
                annual=OrderedDict((y, v[1] / v[0] - 1) for y, v in yr.items()),
                month_win=sum(1 for r in mret if r > 0) / len(mret),
                r12_min=min(r12) if r12 else None, r12_max=max(r12) if r12 else None)

def compare(nav_s, nav_b):
    rs = [nav_s[i] / nav_s[i - 1] - 1 for i in range(1, len(nav_s))]
    rb = [nav_b[i] / nav_b[i - 1] - 1 for i in range(1, len(nav_b))]
    n = min(len(rs), len(rb)); rs, rb = rs[:n], rb[:n]
    ex = [a - b for a, b in zip(rs, rb)]
    yrs = n / 252.0
    cs = (nav_s[n] / nav_s[0]) ** (1 / yrs) - 1
    cb = (nav_b[n] / nav_b[0]) ** (1 / yrs) - 1
    mue = sum(ex) / n
    te = (sum((x - mue) ** 2 for x in ex) / (n - 1)) ** 0.5 * math.sqrt(252)
    mb = sum(rb) / n
    cov = sum((a - mb) * (b - mb) for a, b in zip(rs, rb)) / (n - 1)
    var = sum((b - mb) ** 2 for b in rb) / (n - 1)
    return dict(excess=cs - cb, ir=(mue * 252) / te if te > 0 else 0, te=te,
                beta=cov / var if var else 0)

def run(tech_w=0.50, rot_w=0.50, top_n=3, single_cap=0.25, min_equity=0.80,
        regime_ma=120, regime_buf=0.0, score_mode='rank', mom_fast=20, mom_slow=60,
        per_name_stop=False, turnover_cap=2.0, budget_ratio=0.93, cost_rate=0.0005,
        lag=1, log_w=False, def_cap=0.60, throttle=False, shift=1.0, confirm=1):
    si = max(mom_slow, regime_ma, 60)
    nav, navs = 1.0, []
    w = {}
    trades, tby = [], {}
    wlog = []
    ledger = turnover_cap / 4.0
    cum = 0.0
    prev_month = None
    pending = None
    prev_on = None
    ta = tech_w / (tech_w + rot_w) if (tech_w + rot_w) > 0 else 0.5
    ra = 1 - ta
    regime_hist = []
    sig_hist = []
    state_on = None

    def pret(i):
        r = 0.0
        for k, ww in w.items():
            if k == 'CASH' or ww == 0: continue
            p0, p1 = PRICE[k][i - 1], PRICE[k][i]
            if p0 and p1: r += ww * (p1 / p0 - 1)
        return r

    def apply(targets, i, tag):
        nonlocal w, ledger, cum
        cur = {k: v for k, v in w.items() if k != 'CASH' and v > 1e-9}
        tgt = {k: v for k, v in targets.items() if k != 'CASH' and v > 1e-9}
        c = 0.5 * sum(abs(tgt.get(k, 0) - cur.get(k, 0)) for k in set(cur) | set(tgt))
        s = sum(tgt.values())
        if s > 1.0 + 1e-12:
            for k in tgt: tgt[k] /= s
            s = 1.0
        neww = dict(tgt); neww['CASH'] = max(0.0, 1.0 - s)
        drag = 1.0 - cost_rate * 2 * c
        if c > 1e-9 and tag != 'init':
            ledger = max(0.0, ledger - c); cum += c
            y = DATES[i][:4]; tby[y] = tby.get(y, 0.0) + c
        if c > 1e-9:
            trades.append(dict(date=DATES[i], cost=round(c, 5), tag=tag,
                               hold={k: round(v, 4) for k, v in tgt.items()}))
        w = neww
        return drag

    def scores(i):
        out = {}
        for k in IND_NAMES:
            s = IND[k]
            mf, ms = mom(s, i, mom_fast), mom(s, i, mom_slow)
            if mf is None or ms is None: continue
            out[k] = dict(mf=mf, ms=ms)
        if score_mode == 'rank':
            for f in ('mf', 'ms'):
                order = sorted(out, key=lambda k: out[k][f])
                rk = {k: j / max(1, len(order) - 1) for j, k in enumerate(order)}
                for k in out: out[k][f + '_n'] = rk[k]
            for k in out: out[k]['score'] = 0.5 * out[k]['mf_n'] + 0.5 * out[k]['ms_n']
        else:
            for k in out: out[k]['score'] = 0.5 * out[k]['mf'] + 0.5 * out[k]['ms']
        return out

    def regime(i):
        m = ma(ZZQZ, i, regime_ma)
        if not m: return True
        thr_hi = m * (1 + regime_buf)
        return ZZQZ[i] > thr_hi

    def target_of(i, sc, on):
        tgt = {TECH: ta}
        if not on:
            tgt[DEF] = tgt.get(DEF, 0) + ra * shift
            if shift < 1.0:
                ranked = sorted(sc, key=lambda k: -sc[k]['score'])
                sel = ranked[:top_n]
                per = min(ra * (1 - shift) / max(1, len(sel)), single_cap)
                for k in sel: tgt[k] = per
        else:
            ranked = sorted(sc, key=lambda k: -sc[k]['score'])
            sel = ranked[:top_n]
            if sel:
                per = min(ra / len(sel), single_cap)
                for k in sel: tgt[k] = per
            rest = ra - sum(min(ra / max(1, len(sel)), single_cap) for _ in sel) if sel else ra
            if rest > 1e-9: tgt[DEF] = tgt.get(DEF, 0) + rest
        # 80% 股票仓位下限
        eq = sum(v for k, v in tgt.items() if k != 'CASH')
        if eq < min_equity - 1e-9:
            tgt[DEF] = tgt.get(DEF, 0) + (min_equity - eq)
        # 红利低波单资产上限
        if tgt.get(DEF, 0) > def_cap:
            tgt[DEF] = def_cap
        s = sum(tgt.values())
        if s > 1.0:
            for k in tgt: tgt[k] /= s
        return tgt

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
            drag = apply(pending[0], i, 'rebal'); nav *= drag; navs[-1] = nav; pending = None
        m = DATES[i][:7]
        if m != prev_month:
            ledger = min(ledger + turnover_cap * budget_ratio / 12.0,
                         turnover_cap * 0.15 + turnover_cap * budget_ratio / 6.0)
            prev_month = m

        if i == si:
            sc = scores(i)
            raw = regime(i)
            sig_hist.append(raw)
            state_on = raw
            on = raw
            tgt = target_of(i, sc, on)
            drag = apply(tgt, i, 'init'); nav *= drag; navs[-1] = nav
            ledger = turnover_cap * budget_ratio / 12.0
            regime_hist.append((DATES[i], on))
            continue

        if per_name_stop:
            risk = []
            for k in [x for x, v in w.items() if x != 'CASH' and v > 1e-9 and x not in (TECH, DEF)]:
                s = PRICE[k]
                m20, m60 = ma(s, i, 20), ma(s, i, 60)
                if m20 and m60 and s[i] < m20 and s[i] < m60: risk.append(k)
            if risk:
                keep = {k: v for k, v in w.items() if k not in risk and k != 'CASH'}
                drag = apply(keep, i, 'risk'); nav *= drag; navs[-1] = nav

        if not ME[i]:
            continue
        sc = scores(i)
        raw = regime(i)
        sig_hist.append(raw)
        if len(sig_hist) >= confirm and all(x == raw for x in sig_hist[-confirm:]):
            state_on = raw
        on = state_on
        regime_hist.append((DATES[i], on))
        tgt = target_of(i, sc, on)
        changed = (prev_on is None) or (on != prev_on)
        prev_on = on
        c_est = 0.5 * sum(abs(tgt.get(k, 0) - w.get(k, 0)) for k in set(list(w) + list(tgt)) if k != 'CASH')
        if throttle and not changed and c_est > ledger + 1e-9:
            continue
        if lag:
            pending = (tgt, i)
        else:
            drag = apply(tgt, i, 'rebal'); nav *= drag; navs[-1] = nav
    res = (navs, trades, tby, DATES[si:])
    if log_w:
        res = res + (wlog, regime_hist)
    return res

def bench(code):
    s = PRICE[code]; b = s[SI]
    return [v / b for v in s[SI:]]

if __name__ == '__main__':
    navs, tr, tby, dts = run()
    st = stats(navs, dts); yrs = len(navs) / 252
    print(f"{dts[0]}~{dts[-1]} {yrs:.2f}y NAV {navs[-1]:.3f} CAGR {st['cagr']*100:.2f}% VOL {st['vol']*100:.2f}% SR {st['sharpe']:.2f} MDD {st['mdd']*100:.2f}% Calmar {st['calmar']:.2f}")
    print(f"年化单边换手 {sum(tby.values())/yrs*100:.1f}%", {k: round(v, 2) for k, v in tby.items()})
    print("年度", {k: round(v*100, 1) for k, v in st['annual'].items()})
