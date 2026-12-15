#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
温度计「低买高卖」轮动效果研究

S1 单标的时序阈值：温度 < entry 买入、> exit 卖出，逐标的与买入持有对比
S2 横截面轮动：每期（月/周）按温度排序取最冷 K 只等权持有，最热 K 只作对照
S3 分组前瞻收益 + 横截面 IC：检验温度对未来的方向性信息
S4 归因：单因子组合 + 与动量排序的截面相关

执行假设：t 日收盘出信号，t+1 收盘成交；成本按单边 bp 计；两次调仓间权重自然漂移。
"""
import csv
import datetime
import json
import os
from math import sqrt

import numpy as np
import openpyxl

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "out")
SRC = ("/Users/yangguang/Library/Containers/com.tencent.xinWeChat/Data/Documents/"
       "xwechat_files/wxid_tutknq7waqea12_5d21/temp/RWTemp/2026-12/"
       "fad6f8dca7fb9ac82fc39d4d641086f1/ETF轮动池_相关性优化版_20261203(3).xlsx")
TD = 242.0
FACTORS = ["f_ret", "f_amtyoy", "f_amt", "f_dev", "f_crowd"]


def load_wide(fname):
    rows = list(csv.reader(open(os.path.join(OUT, fname), encoding="utf-8")))
    dates = [r[0] for r in rows[1:]]
    codes = rows[0][1:]
    mat = np.array([[float(v) if v != "" else np.nan for v in r[1:]] for r in rows[1:]])
    return dates, codes, mat


def perf(ret):
    ret = np.asarray(ret, dtype=float)
    ret = ret[~np.isnan(ret)]
    n = len(ret)
    if n < 20:
        return {}
    eq = np.cumprod(1 + ret)
    cagr = eq[-1] ** (TD / n) - 1
    vol = ret.std(ddof=1) * sqrt(TD)
    sharpe = (ret.mean() * TD) / vol if vol > 0 else np.nan
    peak = np.maximum.accumulate(eq)
    mdd = float((eq / peak - 1).min())
    dn = ret[ret < 0]
    sortino = (ret.mean() * TD) / (dn.std(ddof=1) * sqrt(TD)) if len(dn) > 5 else np.nan
    return {"cagr": float(cagr), "vol": float(vol), "sharpe": float(sharpe),
            "mdd": mdd, "calmar": float(cagr / abs(mdd)) if mdd < 0 else np.nan,
            "total": float(eq[-1] - 1), "sortino": float(sortino), "n": n}


def monthly_stats(ret, dates):
    agg, order = {}, []
    for r, d in zip(ret, dates):
        if np.isnan(r):
            continue
        k = d[:7]
        if k not in agg:
            agg[k] = 1.0
            order.append(k)
        agg[k] *= (1 + r)
    vals = np.array([agg[k] - 1 for k in order])
    return {"win": float((vals > 0).mean()), "n_month": len(vals),
            "best_m": float(vals.max()), "worst_m": float(vals.min()),
            "monthly": {k: round(float(agg[k] - 1), 6) for k in order}}


def rebalance_flags(dates, freq):
    n = len(dates)
    f = np.zeros(n, dtype=bool)
    if freq == "M":
        for t in range(n - 1):
            f[t] = dates[t][:7] != dates[t + 1][:7]
    elif freq == "Q":
        for t in range(n - 1):
            a, b = dates[t], dates[t + 1]
            f[t] = (a[:4], (int(a[5:7]) - 1) // 3) != (b[:4], (int(b[5:7]) - 1) // 3)
    elif freq == "W":
        for t in range(n - 1):
            d0 = datetime.date.fromisoformat(dates[t])
            f[t] = (d0.weekday() == 4 or
                    datetime.date.fromisoformat(dates[t + 1]).isocalendar()[1]
                    != d0.isocalendar()[1])
    return f


def run_portfolio(close, dates, target_fn, freq, cost, d0):
    n, m = close.shape
    ret = np.zeros(n)
    w = np.zeros(m)
    turnover, holdings = [], []
    rebal = rebalance_flags(dates, freq)
    for t in range(d0, n):
        r = close[t] / close[t - 1] - 1
        ret[t] = float(np.nansum(w * r))
        if w.sum() > 0:
            v = w * (1 + r)
            s = v.sum()
            w = v / s if s > 0 else np.zeros(m)
        if rebal[t]:
            tgt = target_fn(t)
            if tgt is not None:
                to = float(np.abs(tgt - w).sum())
                turnover.append(to)
                ret[t] -= cost * to
                w = tgt.copy()
        holdings.append(float((w > 1e-9).sum()))
    p = perf(ret[d0:])
    p["turnover_yr"] = float(np.sum(turnover) / (n - d0) * TD)
    p["n_rebal"] = len(turnover)
    p["avg_holdings"] = float(np.mean(holdings))
    p["_ret"] = ret
    return p


def yearly(ret, dates, d0):
    agg = {}
    for t in range(d0, len(dates)):
        y = dates[t][:4]
        agg[y] = agg.get(y, 1.0) * (1 + ret[t])
    return {y: float(v - 1) for y, v in agg.items()}


def main():
    dates, codes, close = load_wide("close_wide.csv")
    _, _, thermo = load_wide("thermo_wide.csv")
    _, _, rk = load_wide("rank_wide.csv")
    fac = {k: load_wide("%s_wide.csv" % k)[2] for k in FACTORS}
    n, m = close.shape
    name_of = {}
    for r in csv.DictReader(open(os.path.join(OUT, "thermo_long.csv"), encoding="utf-8")):
        name_of[r["code"]] = r["name"]

    d0 = next(t for t in range(n) if not np.isnan(thermo[t]).any())
    bt = dates[d0:]
    print("回测 %s ~ %s，%d 个交易日，%d 只标的" % (bt[0], bt[-1], n - d0, m))

    wb = openpyxl.load_workbook(SRC, data_only=True)
    ws = wb["宽基指数行情"]
    bname = [ws.cell(row=2, column=c).value for c in range(2, 8)]
    blabel = {ws.cell(row=2, column=c).value: ws.cell(row=1, column=c).value
              for c in range(2, 8)}
    bd, bm = [], []
    for r in range(3, ws.max_row + 1):
        v = ws.cell(row=r, column=1).value
        if v is None or not hasattr(v, "date"):
            continue
        bd.append(v.date().isoformat())
        bm.append([ws.cell(row=r, column=c).value for c in range(2, 8)])
    bpos = {d: i for i, d in enumerate(bd)}
    bmat = np.array(bm, dtype=float)[[bpos[d] for d in dates]]
    bret = {bname[k]: np.concatenate([[0.0], bmat[1:, k] / bmat[:-1, k] - 1])
            for k in range(len(bname))}

    res = {"window": [bt[0], bt[-1]], "n_days": n - d0, "n_indices": m,
           "codes": codes, "names": name_of}

    def ew_all(t):
        ok = ~np.isnan(thermo[t])
        return ok.astype(float) / ok.sum()

    p = run_portfolio(close, dates, ew_all, "M", 0.0, d0)
    res["ew28"] = {k: v for k, v in p.items() if k != "_ret"}
    res["ew28"].update(monthly_stats(p["_ret"][d0:], bt))

    bh = {}
    for j, c in enumerate(codes):
        r = np.concatenate([[0.0], close[1:, j] / close[:-1, j] - 1])
        q = perf(r[d0:])
        bh[c] = {k: q[k] for k in ("cagr", "vol", "sharpe", "mdd", "total")}
        bh[c]["name"] = name_of.get(c, c)
    res["buyhold"] = bh

    bench = {}
    for k in bname:
        q = perf(bret[k][d0:])
        if q:
            bench[blabel.get(k, k)] = {x: q[x] for x in
                                       ("cagr", "vol", "sharpe", "mdd", "total")}
            bench[blabel.get(k, k)]["code"] = k
    res["bench"] = bench

    # ---------------- S1 ----------------
    def timing(entry, exit_, cost=0.0005):
        out = {}
        for j, c in enumerate(codes):
            r = close[:, j]
            th = thermo[:, j]
            state, trades = 0, 0
            ret = np.zeros(n)
            hold_seq = []
            for t in range(d0, n):
                ret[t] = (r[t] / r[t - 1] - 1) if state else 0.0
                if state and th[t] > exit_:
                    state, trades = 0, trades + 1
                    ret[t] -= cost
                elif not state and not np.isnan(th[t]) and th[t] < entry:
                    state, trades = 1, trades + 1
                    ret[t] -= cost
                hold_seq.append(state)
            q = perf(ret[d0:])
            q["trades"] = trades
            q["exposure"] = float(np.mean(hold_seq))
            out[c] = {k: v for k, v in q.items() if k != "eq"}
            out[c]["_ret"] = ret
        return out

    tset, tsum = {}, {}
    grid = [(0.20, 0.75), (0.15, 0.70), (0.25, 0.80), (0.30, 0.70), (0.35, 0.65)]
    for entry, ex in grid:
        key = "entry%.2f_exit%.2f" % (entry, ex)
        d = timing(entry, ex)
        tset[key] = {c: {k: v for k, v in d[c].items() if k != "_ret"} for c in codes}
        exs = [d[c]["cagr"] - bh[c]["cagr"] for c in codes]
        tsum[key] = {
            "mean_cagr": float(np.mean([d[c]["cagr"] for c in codes])),
            "mean_bh": float(np.mean([bh[c]["cagr"] for c in codes])),
            "beat": int(sum(1 for e in exs if e > 0)),
            "mean_excess": float(np.mean(exs)),
            "median_excess": float(np.median(exs)),
            "mean_sharpe": float(np.mean([d[c]["sharpe"] for c in codes])),
            "mean_bh_sharpe": float(np.mean([bh[c]["sharpe"] for c in codes])),
            "mean_mdd": float(np.mean([d[c]["mdd"] for c in codes])),
            "mean_bh_mdd": float(np.mean([bh[c]["mdd"] for c in codes])),
            "mean_exposure": float(np.mean([d[c]["exposure"] for c in codes])),
            "mean_trades": float(np.mean([d[c]["trades"] for c in codes])),
        }
    res["timing_sets"] = tsum
    res["timing_detail"] = tset

    pooled = {}
    for entry, ex in grid:
        key = "entry%.2f_exit%.2f" % (entry, ex)
        d = timing(entry, ex)
        r = np.mean([d[c]["_ret"] for c in codes], axis=0)
        q = perf(r[d0:])
        q.update(monthly_stats(r[d0:], bt))
        pooled[key] = q
        pooled[key]["_ret"] = r
    res["timing_pooled"] = {k: {x: y for x, y in v.items() if x != "_ret"}
                            for k, v in pooled.items()}

    # ---------------- S2 ----------------
    def rank_pick(mat, k, cold=True):
        def fn(t):
            key = mat[t]
            ok = np.where(~np.isnan(key))[0]
            if len(ok) < k + 3:
                return None
            order = ok[np.argsort(key[ok])]
            sel = order[:k] if cold else order[-k:]
            w = np.zeros(m)
            w[sel] = 1.0 / k
            return w
        return fn

    rot = {}
    for freq in ("M", "W"):
        for k in (3, 5, 8):
            for cold in (True, False):
                p = run_portfolio(close, dates, rank_pick(rk, k, cold), freq, 0.0005, d0)
                p.update(monthly_stats(p["_ret"][d0:], bt))
                rot["%s_k%d_%s" % (freq, k, "cold" if cold else "hot")] = {
                    x: v for x, v in p.items() if x not in ("_ret", "_")}
    res["rotation"] = {k: {x: y for x, y in v.items() if x != "_ret"} for k, v in rot.items()}

    cs = {}
    for c in (0.0, 0.0003, 0.0005, 0.001, 0.002, 0.003):
        for cold in (True, False):
            p = run_portfolio(close, dates, rank_pick(rk, 5, cold), "M", c, d0)
            cs["%s@%.4f" % ("cold" if cold else "hot", c)] = {
                "cagr": p["cagr"], "sharpe": p["sharpe"], "mdd": p["mdd"],
                "turnover_yr": p["turnover_yr"]}
    res["cost_sens"] = cs

    # ---------------- S3 ----------------
    def fwd(t, h):
        if t + 1 + h >= n:
            return None
        return close[t + 1 + h] / close[t + 1] - 1

    def bucket_table(mat, h):
        buckets = [[] for _ in range(5)]
        ics = []
        for t in range(d0, n - h - 2):
            key, fw = mat[t], fwd(t, h)
            if fw is None:
                continue
            ok = ~np.isnan(key) & ~np.isnan(fw)
            if ok.sum() < 20:
                continue
            kk, ff = key[ok], fw[ok]
            ex = ff - ff.mean()
            order = np.argsort(kk)
            nb = len(order)
            edges = [int(round(i * nb / 5)) for i in range(6)]
            for b in range(5):
                seg = order[edges[b]:edges[b + 1]]
                if len(seg):
                    buckets[b].append(ex[seg].mean())
            ics.append(np.corrcoef(kk, ff)[0, 1])
        labels = ["Q1_cold", "Q2", "Q3", "Q4", "Q5_hot"]
        out = {}
        for i, lab in enumerate(labels):
            v = np.array(buckets[i], dtype=float)
            out[lab] = {"mean_bp": float(np.nanmean(v) * 1e4),
                        "t": float(np.nanmean(v) / (np.nanstd(v) / sqrt(len(v))))}
        ic = np.array(ics, dtype=float)
        return out, {"mean": float(np.nanmean(ic)), "std": float(np.nanstd(ic)),
                     "n": int(len(ic)),
                     "t": float(np.nanmean(ic) / (np.nanstd(ic) / sqrt(len(ic)))),
                     "ir": float(np.nanmean(ic) / np.nanstd(ic) * sqrt(TD / h))}

    s3 = {}
    for h in (5, 20, 60):
        b, ic = bucket_table(rk, h)
        s3["h%d" % h] = {"buckets": b, "ic": ic}
    res["s3"] = s3

    fic = {}
    for fname, mat in list(fac.items()) + [("thermo", thermo), ("rank", rk)]:
        row = {}
        for h in (20, 60):
            ics = []
            for t in range(d0, n - h - 2, h):
                key, fw = mat[t], fwd(t, h)
                if fw is None:
                    continue
                ok = ~np.isnan(key) & ~np.isnan(fw)
                if ok.sum() < 20:
                    continue
                ics.append(np.corrcoef(key[ok], fw[ok])[0, 1])
            ic = np.array(ics, dtype=float)
            row["h%d" % h] = {"ic": float(np.nanmean(ic)), "n": int(len(ic)),
                              "t": float(np.nanmean(ic) / (np.nanstd(ic) / sqrt(len(ic))))}
        fic[fname] = row
    res["factor_ic_nonoverlap"] = fic

    # ---------------- S4 ----------------
    mom = {}
    for w in (20, 60, 120):
        a = np.full((n, m), np.nan)
        for j in range(m):
            c = close[:, j]
            a[w:, j] = c[w:] / c[:-w] - 1
        mom[w] = a

    single = {}
    for fname, mat in list(fac.items()) + [("thermo", thermo),
                                           ("mom20", mom[20]), ("mom60", mom[60]),
                                           ("mom120", mom[120])]:
        for cold in (True, False):
            p = run_portfolio(close, dates, rank_pick(mat, 5, cold), "M", 0.0005, d0)
            p.update(monthly_stats(p["_ret"][d0:], bt))
            single["%s_%s" % (fname, "cold" if cold else "hot")] = {
                x: v for x, v in p.items() if x != "_ret"}
    res["single_factor"] = single

    corr = {}
    for fname, mat in [("mom20", mom[20]), ("mom60", mom[60])]:
        rs = []
        for t in range(d0, n):
            a, b = rk[t], mat[t]
            ok = ~np.isnan(a) & ~np.isnan(b)
            if ok.sum() > 10:
                rs.append(np.corrcoef(a[ok], b[ok])[0, 1])
        corr[fname] = {"mean": float(np.nanmean(rs)), "min": float(np.nanmin(rs)),
                       "max": float(np.nanmax(rs))}
    res["rank_corr_with_momentum"] = corr

    # 随机 5 只月度基准：判断冷/热组合是否显著偏离"随便抽 5 只"
    rng = np.random.default_rng(20261209)

    def rand_pick(seed_offset):
        state = {"r": np.random.default_rng(20261209 + seed_offset)}

        def fn(t):
            ok = np.where(~np.isnan(thermo[t]))[0]
            sel = state["r"].choice(ok, size=5, replace=False)
            w = np.zeros(m)
            w[sel] = 0.2
            return w
        return fn

    mc_cagr, mc_sharpe = [], []
    for i in range(400):
        p = run_portfolio(close, dates, rand_pick(i), "M", 0.0005, d0)
        mc_cagr.append(p["cagr"])
        mc_sharpe.append(p["sharpe"])
    mc_cagr = np.array(mc_cagr)
    res["mc_random5"] = {
        "n": len(mc_cagr),
        "cagr_mean": float(mc_cagr.mean()), "cagr_std": float(mc_cagr.std()),
        "p05": float(np.percentile(mc_cagr, 5)), "p50": float(np.percentile(mc_cagr, 50)),
        "p95": float(np.percentile(mc_cagr, 95)),
        "sharpe_mean": float(np.mean(mc_sharpe)),
        "sharpe_p05": float(np.percentile(mc_sharpe, 5)),
        "sharpe_p95": float(np.percentile(mc_sharpe, 95)),
        "cold_pct": float((mc_cagr < res["rotation"]["M_k5_cold"]["cagr"]).mean()),
        "hot_pct": float((mc_cagr < res["rotation"]["M_k5_hot"]["cagr"]).mean()),
    }

    # 温度 hot5 与 20 日动量 hot5 的月度重合度
    rebal = np.where(rebalance_flags(dates, "M"))[0]
    ov = []
    for t in rebal:
        if t < d0:
            continue
        a = np.where(~np.isnan(thermo[t]))[0]
        b = np.where(~np.isnan(mom[20][t]))[0]
        if len(a) < 8 or len(b) < 8:
            continue
        sa = set(a[np.argsort(thermo[t][a])][-5:])
        sb = set(b[np.argsort(mom[20][t][b])][-5:])
        ov.append(len(sa & sb) / 5.0)
    res["overlap_thermo_mom20_hot5"] = {"mean": float(np.mean(ov)),
                                        "n": len(ov),
                                        "full": float(np.mean([x == 1.0 for x in ov]))}

    # ---------------- 曲线 / 逐年 ----------------
    keep = {
        "ew28": run_portfolio(close, dates, ew_all, "M", 0.0, d0)["_ret"],
        "cold_M_k5": run_portfolio(close, dates, rank_pick(rk, 5, True), "M", 0.0005, d0)["_ret"],
        "hot_M_k5": run_portfolio(close, dates, rank_pick(rk, 5, False), "M", 0.0005, d0)["_ret"],
        "cold_W_k5": run_portfolio(close, dates, rank_pick(rk, 5, True), "W", 0.0005, d0)["_ret"],
        "cold_M_k3": run_portfolio(close, dates, rank_pick(rk, 3, True), "M", 0.0005, d0)["_ret"],
        "cold_M_k8": run_portfolio(close, dates, rank_pick(rk, 8, True), "M", 0.0005, d0)["_ret"],
        "mom20_M_k5": run_portfolio(close, dates, rank_pick(mom[20], 5, False), "M", 0.0005, d0)["_ret"],
        "pooled_timing": pooled["entry0.20_exit0.75"]["_ret"],
    }
    for code, lab in (("000300.SH", "沪深300"), ("000985.CSI", "中证全指")):
        if code in bret:
            keep[lab] = bret[code]

    curves = {k: [round(float(x), 5) for x in np.cumprod(1 + v[d0:])] for k, v in keep.items()}
    res["curves"] = {"dates": bt, "series": curves}

    yr = {"ew28": yearly(keep["ew28"], dates, d0),
          "cold_M_k5": yearly(keep["cold_M_k5"], dates, d0),
          "hot_M_k5": yearly(keep["hot_M_k5"], dates, d0)}
    for k in ("沪深300", "中证全指"):
        if k in keep:
            yr[k] = yearly(keep[k], dates, d0)
    res["yearly"] = yr

    # 分区间稳健性：池子按 2023-12~2026-12 的相关性/规模筛出，
    # 因此 2023-11 之前属于"选池窗口外"，可用来观察超额是否只存在于窗口内。
    def seg_cagr(ret, a, b):
        sel = [t for t in range(len(dates)) if a <= dates[t] <= b]
        r = np.array([ret[t] for t in sel])
        r = r[~np.isnan(r)]
        if len(r) < 20:
            return None
        return float(np.prod(1 + r) ** (TD / len(r)) - 1)

    segs = {"P1_选池窗口外_2022-01~2023-11": ("2022-01-01", "2023-11-30"),
            "P2_选池窗口内_2023-12~2026-11": ("2023-12-01", "2026-11-30")}
    sub = {}
    for k, (a, b) in segs.items():
        row = {}
        for lab in ("ew28", "cold_M_k5", "hot_M_k5", "沪深300", "中证全指"):
            if lab in keep:
                v = seg_cagr(keep[lab], a, b)
                if v is not None:
                    row[lab] = v
        sub[k] = row
    res["subperiod"] = sub

    # 全池平均温度作为「整体冷热」择时信号：连续仓位 + 阈值全仓
    agg = np.nanmean(thermo, axis=1)
    ew_daily = np.nanmean(np.vstack([
        np.concatenate([[0.0], close[1:, j] / close[:-1, j] - 1]) for j in range(m)]), axis=0)
    pool_t = {"agg_mean": float(np.nanmean(agg[d0:])),
              "agg_min": float(np.nanmin(agg[d0:])),
              "agg_max": float(np.nanmax(agg[d0:])),
              "ew_daily": {k: v for k, v in perf(ew_daily[d0:]).items()}}
    for cut in (0.40, 0.45, 0.50):
        ex = np.nan_to_num((agg < cut).astype(float))
        ex = np.concatenate([[0.0], ex[:-1]])[d0:]
        r = ew_daily[d0:] * ex
        q = perf(r)
        base = perf(ew_daily[d0:] * float(ex.mean()))
        pool_t["cut%.2f" % cut] = {
            "exposure": float(ex.mean()),
            "cagr": q["cagr"], "vol": q["vol"], "sharpe": q["sharpe"], "mdd": q["mdd"],
            "base_cagr": base["cagr"], "base_vol": base["vol"],
            "base_sharpe": base["sharpe"], "base_mdd": base["mdd"]}
    res["pool_timing"] = pool_t

    t = n - 1
    ok = np.where(~np.isnan(thermo[t]))[0]
    order = ok[np.argsort(thermo[t][ok])]
    res["latest"] = {
        "date": dates[t],
        "cold5": [{"code": codes[j], "name": name_of.get(codes[j]),
                   "thermo": float(thermo[t, j]), "rank": float(rk[t, j])} for j in order[:5]],
        "hot5": [{"code": codes[j], "name": name_of.get(codes[j]),
                  "thermo": float(thermo[t, j]), "rank": float(rk[t, j])}
                 for j in order[-5:][::-1]],
    }

    with open(os.path.join(OUT, "study.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1, default=float)

    def line(lab, p):
        print("%-18s CAGR %6.2f%%  波动 %5.2f%%  夏普 %5.2f  回撤 %6.2f%%  月胜率 %4.0f%%  换手 %5.1f" %
              (lab, p["cagr"] * 100, p["vol"] * 100, p["sharpe"], p["mdd"] * 100,
               (p.get("win") or np.nan) * 100, p.get("turnover_yr") or np.nan))

    print("\n【基准】")
    line("等权28只", res["ew28"])
    for k, v in bench.items():
        line(k, v)
    print("\n【S2 横截面轮动】")
    for k, v in rot.items():
        line(k, v)
    print("\n【S4 单因子 top5 月度】")
    for k, v in single.items():
        line(k, v)
    print("\n【S1 时序阈值】")
    for k, s in tsum.items():
        print("%-20s 平均CAGR %6.2f%% (B&H %6.2f%%) 跑赢 %2d/28 超额中位 %+6.2f%% 仓位 %3.0f%% 交易 %.0f次" %
              (k, s["mean_cagr"] * 100, s["mean_bh"] * 100, s["beat"],
               s["median_excess"] * 100, s["mean_exposure"] * 100, s["mean_trades"]))
    for k, v in pooled.items():
        print("  [等权汇总] %-18s " % k, end="")
        line("", v)
    print("\n【S3 分组前瞻超额（bp）】")
    for h in (5, 20, 60):
        d = s3["h%d" % h]
        print("%2d日: " % h + "  ".join("%s %+6.1f" % (k, v["mean_bp"])
                                        for k, v in d["buckets"].items()) +
              "   IC %.4f (t=%.2f)" % (d["ic"]["mean"], d["ic"]["t"]))
    print("\n【单因子非重叠 IC】")
    for k, v in fic.items():
        print("%-10s 20日 %+.4f (t=%5.2f)   60日 %+.4f (t=%5.2f)" %
              (k, v["h20"]["ic"], v["h20"]["t"], v["h60"]["ic"], v["h60"]["t"]))
    print("\n【温度排序 vs 动量排序 截面相关】", res["rank_corr_with_momentum"])
    print("\n【全池平均温度择时】")
    for cut in ("0.40", "0.45", "0.50"):
        q = res["pool_timing"]["cut" + cut]
        print("  温度<%s 才持仓: CAGR %6.2f%% 夏普 %5.2f 回撤 %6.2f%% 仓位 %.0f%%"
              "  | 同仓位等权 %6.2f%% 夏普 %5.2f 回撤 %6.2f%%" %
              (cut, q["cagr"] * 100, q["sharpe"], q["mdd"] * 100, q["exposure"] * 100,
               q["base_cagr"] * 100, q["base_sharpe"], q["base_mdd"] * 100))
    print("\n【分区间年化】")
    for k, v in res["subperiod"].items():
        print("  %-32s " % k + "  ".join("%s %6.2f%%" % (a, b * 100) for a, b in v.items()))
    mc = res["mc_random5"]
    print("\n【随机 5 只月度 400 次模拟】CAGR 均值 %.2f%%  5%%~95%% 分位 %.2f%%~%.2f%%" %
          (mc["cagr_mean"] * 100, mc["p05"] * 100, mc["p95"] * 100))
    print("   最冷5只分位 %.1f%%（越低越差）  最热5只分位 %.1f%%" %
          (mc["cold_pct"] * 100, mc["hot_pct"] * 100))
    print("\n【温度 hot5 与 20 日动量 hot5 月度名单重合度】平均 %.0f%%，完全一致占比 %.0f%%" %
          (res["overlap_thermo_mom20_hot5"]["mean"] * 100,
           res["overlap_thermo_mom20_hot5"]["full"] * 100))
    print("\n写出 out/study.json")


if __name__ == "__main__":
    main()
