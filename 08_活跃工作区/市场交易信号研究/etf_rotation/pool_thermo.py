#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ETF 轮动池 · 批量温度计（量价 5 因子降级版）

口径说明
--------
沿用 industry_thermometer/thermo.py 的公式语义（Excel PERCENTRANK.INC、
30 行滚动均值、窗口 [t-W+1, t] 只含历史），但对本池只保留「工作簿内可直接
计算的因子」，缺 4 项（换手率 / 上涨家数 / 涨跌停 / PE）：

  f_ret     30 日涨跌幅/30            → 250 日分位   [原表 1 号因子]
  f_amtyoy  30 日均成交额环比增长率    → 250 日分位   [原表 2 号]
  f_amt     30 日均成交额              → 250 日分位   [原表 7 号]
  f_dev     收盘 - MA250（点数）       → 250 日分位   [原表 5 号]
  f_crowd   本指数成交额 / 池内合计     → 250 日分位   [原表 9 号，分母降级为池内合计]

thermo = 5 项等权平均；coverage = 5/9。
缺少的 4 项全部需要成分股级或估值级数据，工作簿内没有，不做插补。
"""
import csv
import datetime
import json
import os

import numpy as np
import openpyxl

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = ("/Users/yangguang/Library/Containers/com.tencent.xinWeChat/Data/Documents/"
       "xwechat_files/wxid_tutknq7waqea12_5d21/temp/RWTemp/2026-12/"
       "fad6f8dca7fb9ac82fc39d4d641086f1/ETF轮动池_相关性优化版_20261203(3).xlsx")
OUT = os.path.join(BASE, "out")

FACTORS = ["f_ret", "f_amtyoy", "f_amt", "f_dev", "f_crowd"]


def read_panel(wb, sheet):
    ws = wb[sheet]
    names = [ws.cell(row=1, column=c).value for c in range(2, 30)]
    codes = [ws.cell(row=2, column=c).value for c in range(2, 30)]
    dates, mat = [], []
    for r in range(3, ws.max_row + 1):
        d = ws.cell(row=r, column=1).value
        if not isinstance(d, datetime.datetime):
            continue
        dates.append(d.date())
        mat.append([ws.cell(row=r, column=c).value for c in range(2, 30)])
    arr = np.array([[np.nan if v is None else float(v) for v in row] for row in mat])
    return dates, names, codes, arr


def roll_mean(x, n):
    """长度不变，前 n-1 个为 NaN。等价 AVERAGE(row_i : row_i+n-1) 升序版。"""
    out = np.full(len(x), np.nan)
    if len(x) < n:
        return out
    c = np.concatenate([[0.0], np.cumsum(np.where(np.isnan(x), 0.0, x))])
    cnt = np.concatenate([[0], np.cumsum(~np.isnan(x))])
    s = c[n:] - c[:-n]
    k = cnt[n:] - cnt[:-n]
    vals = np.where(k == n, s / n, np.nan)
    out[n - 1:] = vals
    return out


def pct_rank_roll(x, w=250):
    """滚动 PERCENTRANK.INC：count(window < x)/(w-1)，窗口含当期。"""
    out = np.full(len(x), np.nan)
    if len(x) < w:
        return out
    win = np.lib.stride_tricks.sliding_window_view(x, w)  # (N-w+1, w)
    cur = win[:, -1:]
    bad = np.isnan(win).any(axis=1) | np.isnan(cur[:, 0])
    lt = (win < cur).sum(axis=1).astype(float)
    res = lt / (w - 1)
    res[bad] = np.nan
    out[w - 1:] = res
    return out


def compute(wb):
    dates, names, codes, close = read_panel(wb, "行业指数行情")
    dates2, names2, codes2, amount = read_panel(wb, "行业指数成交额")
    assert dates == dates2 and names == names2, "行情页与成交额页日期/标的不一致"

    N, M = close.shape
    pool_amt = amount.sum(axis=1)                      # 池内合计成交额（拥挤度分母）
    res = {}

    for j in range(M):
        c = close[:, j]
        a = amount[:, j]
        out = {"close": c}

        ma250 = roll_mean(c, 250)
        out["ma250"] = ma250
        dev = c - ma250

        ret30 = np.full(N, np.nan)
        ret30[29:] = (c[29:] - c[:-29]) / c[:-29] / 30.0

        a30 = roll_mean(a, 30)
        yoy = np.full(N, np.nan)
        base = a30[:-30]
        yoy[30:] = np.where(base > 0, (a30[30:] - base) / base, np.nan)

        share = np.where(pool_amt > 0, a / pool_amt, np.nan)

        out["ret30"] = ret30
        out["amt30"] = a30
        out["amt_yoy"] = yoy
        out["share"] = share
        out["dev"] = dev

        out["f_ret"] = pct_rank_roll(ret30)
        out["f_amtyoy"] = pct_rank_roll(yoy)
        out["f_amt"] = pct_rank_roll(a30)
        out["f_dev"] = pct_rank_roll(dev)
        out["f_crowd"] = pct_rank_roll(share)

        mats = np.vstack([out[k] for k in FACTORS])
        out["thermo"] = np.nanmean(mats, axis=0)
        out["thermo"] = np.where(np.isnan(mats).any(axis=0), np.nan, out["thermo"])
        # 横截面分位（当日全池 thermo 的百分位，0=最冷）
        res[codes[j]] = out

    # 横截面排名
    all_th = np.vstack([res[codes[j]]["thermo"] for j in range(M)])  # (M,N)
    for j in range(M):
        res[codes[j]]["rank_pct"] = np.full(N, np.nan)
        res[codes[j]]["rank_abs"] = np.full(N, np.nan)
    for t in range(N):
        col = all_th[:, t]
        ok = ~np.isnan(col)
        n = ok.sum()
        if n < 5:
            continue
        order = np.argsort(np.argsort(col[ok]))  # 0 = 最冷
        for k, j in enumerate(np.where(ok)[0]):
            res[codes[j]]["rank_abs"][t] = order[k]
            res[codes[j]]["rank_pct"][t] = order[k] / (n - 1)

    return dates, names, codes, close, amount, res


def main():
    os.makedirs(OUT, exist_ok=True)
    wb = openpyxl.load_workbook(SRC, data_only=True)
    dates, names, codes, close, amount, res = compute(wb)

    # 长表
    path = os.path.join(OUT, "thermo_long.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["date", "code", "name", "close", "amount", "thermo", "rank_pct",
                    "f_ret", "f_amtyoy", "f_amt", "f_dev", "f_crowd",
                    "ma250", "dev", "ret30", "amt30", "amt_yoy", "share"])
        for j, code in enumerate(codes):
            r = res[code]
            for t, d in enumerate(dates):
                row = [d.isoformat(), code, names[j], close[t, j], amount[t, j],
                       r["thermo"][t], r["rank_pct"][t]]
                row += [r[k][t] for k in FACTORS]
                row += [r["ma250"][t], r["dev"][t], r["ret30"][t], r["amt30"][t],
                        r["amt_yoy"][t], r["share"][t]]
                w.writerow(["" if (isinstance(v, float) and np.isnan(v)) else
                            (round(v, 6) if isinstance(v, (float, np.floating)) else v)
                            for v in row])

    # 宽表（thermo / close / rank / 单因子各一份，供回测直接读）
    wide = [("thermo", "thermo_wide.csv"), ("close", "close_wide.csv"),
            ("rank_pct", "rank_wide.csv")] + [(k, "%s_wide.csv" % k) for k in FACTORS]
    for key, fname in wide:
        with open(os.path.join(OUT, fname), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["date"] + codes)
            for t, d in enumerate(dates):
                vals = []
                for code in codes:
                    v = res[code][key][t]
                    vals.append("" if (isinstance(v, float) and np.isnan(v)) else
                                (round(float(v), 6) if key != "close" else float(v)))
                w.writerow([d.isoformat()] + vals)

    meta = {"source": os.path.basename(SRC), "n_dates": len(dates),
            "start": dates[0].isoformat(), "end": dates[-1].isoformat(),
            "n_indices": len(codes), "factors": FACTORS, "coverage": "5/9"}
    with open(os.path.join(OUT, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    # 打印可用区间
    th = np.vstack([res[c]["thermo"] for c in codes])
    ok = ~np.isnan(th).all(axis=0)
    first = dates[int(np.argmax(ok))]
    n_all = (~np.isnan(th)).sum(axis=0)
    print("标的数 %d，日期 %s~%s，共 %d 个交易日" %
          (len(codes), dates[0], dates[-1], len(dates)))
    print("温度计首个可用日: %s；全池同时可用日: %s"
          % (dates[int(np.argmax(n_all > 0))], first))
    print("最新一日可用标的数: %d" % int(n_all[-1]))
    print("写出:", path)


if __name__ == "__main__":
    main()
