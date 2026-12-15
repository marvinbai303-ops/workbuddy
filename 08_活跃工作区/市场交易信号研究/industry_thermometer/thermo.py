#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
行业温度计（中证TMT 000998.CSI）复刻与每日增量更新

设计原则
--------
1. 只存「原始日频因子」，不存派生指标。百分位/滚动均值/温度计全部本地重算，
   这样历史窗口天然自洽，新增一天只需追加一行原始值。
2. 每日更新只取「最新交易日」的 10 个原始值，不重取历史。
3. 公式与原 xlsx 逐项对齐，window / 顺序 / 分母均按原表复刻。

原表口径备忘（已逐项验证）
-------------------------
- 表按日期降序排列，第 3 行为最新；窗口 [i, i+N-1] 即「过去 N 个交易日」
- PERCENTRANK.INC(x, arr) 用 (rank-1)/(n-1) 插值口径
- 30 日均值 AVERAGE(B3:B32) 实际跨 30 行 = 29 个间隔；增长率同样滞后 30 行
- 温度计 = 9 项分位数等权平均；PE 权重 1，PB 与超额 PB 权重 0

依赖：仅标准库
"""
import bisect
import csv
import json
import os
import sys
from datetime import datetime

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
RAW_CSV = os.path.join(DATA, "raw_factors.csv")
TEMP_CSV = os.path.join(DATA, "thermometer.csv")
XLSX = os.path.join(BASE, "行业温度计_量价_估值.xlsx")

# 原始因子列（顺序即 CSV 列序）
RAW_COLS = [
    "date",
    "close",        # 000998.CSI 收盘点位
    "amount",       # 000998.CSI 成交额（亿元）
    "turnover",     # 000998.CSI 换手率（%）
    "up_num",       # 指数成份上涨家数
    "down_num",     # 指数成份下跌家数
    "total_num",    # 成分股家数
    "limit_up",     # 指数成份涨停数量
    "limit_dn",     # 指数成份跌停数量
    "pe_ttm",       # 000998.CSI 市盈率 TTM
    "pb",           # 000998.CSI 市净率（整体法 MRQ）
    "ma250",        # 000998.CSI 250 日均线
    "mkt_amount",   # 万得全A 成交额（亿元，700082.TI）
    "mkt_pb",       # 万得全A 市净率（700001.TI，整体法 MRQ）
    "sw_elec",      # 申万电子 801080.SL 成交额（亿元）
    "sw_comp",      # 申万计算机 801750.SL
    "sw_media",     # 申万传媒 801760.SL
    "sw_tele",      # 申万通信 801770.SL
]

# 温度计权重：对应 9 项分位数
WEIGHTS = {
    "f_ret": 1,       # 250 日月跌幅均指滚动百分位
    "f_amtyoy": 1,    # 30 日均成交额增长率 250 日分位
    "f_turn": 1,      # 30 日均换手率 250 日分位
    "f_breadth": 1,   # 30 日上涨占比均值 250 日分位
    "f_dev": 1,       # 偏离年线幅度 250 日分位
    "f_limit": 1,     # 30 日平均(涨停-跌停) 250 日分位
    "f_amt": 1,       # 30 日均成交额 250 日分位
    "f_pe": 1,        # PE 750 日分位
    "f_crowd": 1,     # 行业成交额占比 250 日分位（拥挤度）
}
# 不计入温度计（原表权重为 0），仅作展示
DISPLAY_ONLY = ["f_pb", "f_excess_pb"]


# ---------- Excel 函数复刻 ----------

def pctrank_inc(arr, x):
    """Excel PERCENTRANK.INC(x, arr)：返回 (rank-1)/(n-1)，缺失值返回 None。

    浮点近似相等必须按「命中」处理：30 日均值这类序列常有 1e-16 级差异，
    若走插值分支会把 (hi-lo) 放大成天文数字。容差取 1e-12 相对量。
    """
    if x is None:
        return None
    vals = sorted(v for v in arr if v is not None)
    n = len(vals)
    if n < 2:
        return None
    eps = 1e-12 * max(1.0, abs(x))
    if x < vals[0] - eps or x > vals[-1] + eps:
        return None
    lt = bisect.bisect_left(vals, x - eps)
    if lt >= n:
        lt = n - 1
    if abs(vals[lt] - x) <= eps:
        return lt / (n - 1)
    if lt == 0:
        return 0.0
    lo, hi = vals[lt - 1], vals[lt]
    frac = (x - lo) / (hi - lo) if hi != lo else 0.0
    return (lt - 1 + frac) / (n - 1)


def minmax(arr, x):
    vals = [v for v in arr if v is not None]
    if not vals or x is None:
        return None
    lo, hi = min(vals), max(vals)
    return (x - lo) / (hi - lo) if hi != lo else None


def rolling_avg(desc, i, n):
    """降序序列中 AVERAGE(row_i : row_i+n-1)"""
    seg = [v for v in desc[i:i + n] if v is not None]
    if len(seg) < n:
        return None
    return sum(seg) / n


def lag(desc, i, k):
    return desc[i + k] if i + k < len(desc) else None


def at(seq, j):
    """越界返回 None，避免尾部窗口溢出"""
    return seq[j] if 0 <= j < len(seq) else None


def dg(desc, j, key):
    """降序序列安全取字段"""
    return desc[j].get(key) if 0 <= j < len(desc) else None


def roll30(desc, key, j):
    """降序序列上 AVERAGE(row_j : row_j+29)，不足 30 行返回 None"""
    if j + 30 > len(desc):
        return None
    seg = [desc[j + t].get(key) for t in range(30)]
    if any(v is None for v in seg):
        return None
    return sum(seg) / 30


# ---------- 计算管线 ----------

def compute(rows):
    """rows: 升序 list[dict]。返回升序 list[dict]，含各派生因子与温度计。"""
    asc = sorted(rows, key=lambda r: r["date"])
    # 转降序以对齐原表行序
    desc = list(reversed(asc))
    n = len(desc)
    out_desc = []

    c_all = [x.get("close") for x in desc]
    ma_all = [x.get("ma250") for x in desc]

    # MA250 缺失时用收盘价本地补算（已验证与原表 iFinD 值逐位一致）
    for i in range(n):
        if ma_all[i] is None and i + 250 <= n:
            win = c_all[i:i + 250]
            if all(v is not None for v in win):
                ma_all[i] = sum(win) / 250

    for i in range(n):
        r = dict(desc[i])
        r["ma250"] = ma_all[i]

        # 1) 30 日涨跌幅均值 → 250 日分位
        c = c_all
        ret30 = None
        p_now, p_lag = c[i], lag(c, i, 29)
        if p_now is not None and p_lag:
            ret30 = (p_now - p_lag) / p_lag / 30
        ret_series = []
        for j in range(i, i + 250):
            p0, p1 = at(c, j), at(c, j + 29)
            ret_series.append((p0 - p1) / p1 / 30 if (p0 is not None and p1) else None)
        r["ret30"] = ret30
        r["f_ret"] = pctrank_inc(ret_series, ret30) if ret30 is not None else None
        r["f_ret_mm"] = minmax(ret_series, ret30) if ret30 is not None else None

        # 2) 30 日均成交额 → 30 日增长率 → 250 日分位
        amt = [x.get("amount") for x in desc]
        a30 = rolling_avg(amt, i, 30)
        a30_lag = rolling_avg(amt, i + 30, 30)
        yoy = (a30 - a30_lag) / a30_lag if (a30 is not None and a30_lag) else None
        r["amt30"] = a30
        r["amt_yoy"] = yoy
        # 原表：E 列在 D 列（增长率）上取 250 日分位
        yoy_series = []
        for j in range(i, i + 250):
            a = rolling_avg(amt, j, 30)
            b = rolling_avg(amt, j + 30, 30)
            yoy_series.append((a - b) / b if (a is not None and b) else None)
        r["f_amtyoy"] = pctrank_inc(yoy_series, yoy) if yoy is not None else None

        # 3) 30 日均换手率 → 250 日分位
        tv = [x.get("turnover") for x in desc]
        t30 = rolling_avg(tv, i, 30)
        r["turn30"] = t30
        r["f_turn"] = pctrank_inc([x for x in [rolling_avg(tv, j, 30) for j in range(i, i + 250)]], t30) if t30 is not None else None

        # 4) 上涨占比 → 30 日均值 → 250 日分位
        ratio = None
        u, d, tot = desc[i].get("up_num"), desc[i].get("down_num"), desc[i].get("total_num")
        if u is not None and tot:
            ratio = u / tot
        r["up_ratio"] = ratio
        ratio_series = []
        for j in range(i, i + 280):
            uu, tt = dg(desc, j, "up_num"), dg(desc, j, "total_num")
            ratio_series.append(uu / tt if (uu is not None and tt) else None)
        r30 = sum(v for v in ratio_series[:30] if v is not None) / 30 if all(v is not None for v in ratio_series[:30]) else None
        r["up_ratio30"] = r30
        avg_series = []
        for j in range(i, i + 250):
            seg = ratio_series[j - i:j - i + 30]
            avg_series.append(sum(seg) / 30 if len(seg) == 30 and all(v is not None for v in seg) else None)
        r["f_breadth"] = pctrank_inc(avg_series, r30) if r30 is not None else None

        # 5) 偏离年线（点数）→ 250 日分位
        cl, ma = desc[i].get("close"), ma_all[i]
        dev = (cl - ma) if (cl is not None and ma is not None) else None
        r["dev"] = dev
        dev_series = []
        for j in range(i, i + 250):
            cc, mm = dg(desc, j, "close"), (ma_all[j] if 0 <= j < n else None)
            dev_series.append(cc - mm if (cc is not None and mm is not None) else None)
        r["f_dev"] = pctrank_inc(dev_series, dev) if dev is not None else None

        # 6) 涨停-跌停 → 30 日均 → 250 日分位
        lu, ld = desc[i].get("limit_up"), desc[i].get("limit_dn")
        diff = (lu - ld) if (lu is not None and ld is not None) else None
        r["limit_diff"] = diff
        diff_series = []
        for j in range(i, i + 280):
            a, b = dg(desc, j, "limit_up"), dg(desc, j, "limit_dn")
            diff_series.append(a - b if (a is not None and b is not None) else None)
        d30 = sum(v for v in diff_series[:30] if v is not None) / 30 if all(v is not None for v in diff_series[:30]) else None
        r["limit_diff30"] = d30
        d_avg_series = []
        for j in range(i, i + 250):
            seg = diff_series[j - i:j - i + 30]
            d_avg_series.append(sum(seg) / 30 if len(seg) == 30 and all(v is not None for v in seg) else None)
        r["f_limit"] = pctrank_inc(d_avg_series, d30) if d30 is not None else None

        # 7) 30 日均成交额分位 / 行业成交额占比分位（拥挤度）
        amt_series_30 = [rolling_avg(amt, j, 30) for j in range(i, i + 250)]
        r["f_amt"] = pctrank_inc(amt_series_30, a30) if a30 is not None else None

        mk = [x.get("mkt_amount") for x in desc]
        share = (desc[i].get("amount") / desc[i].get("mkt_amount")) if (desc[i].get("amount") and desc[i].get("mkt_amount")) else None
        r["amt_share"] = share
        share_series = []
        for j in range(i, i + 250):
            b, m = dg(desc, j, "amount"), dg(desc, j, "mkt_amount")
            share_series.append(b / m if (b and m) else None)
        r["f_crowd"] = pctrank_inc(share_series, share) if share is not None else None

        # 8) PE 750 日分位
        pe = [x.get("pe_ttm") for x in desc]
        r["f_pe"] = pctrank_inc(pe[i:i + 750], pe[i]) if pe[i] is not None else None

        # 9) PB / 超额 PB 750 日分位（不计入温度计）
        pb = [x.get("pb") for x in desc]
        mpb = [x.get("mkt_pb") for x in desc]
        ex = (pb[i] - mpb[i]) if (pb[i] is not None and mpb[i] is not None) else None
        r["excess_pb"] = ex
        ex_series = []
        for j in range(i, i + 750):
            a = pb[j] if j < len(pb) else None
            b = mpb[j] if j < len(mpb) else None
            ex_series.append(a - b if (a is not None and b is not None) else None)
        r["f_pb"] = pctrank_inc(pb[i:i + 750], pb[i]) if pb[i] is not None else None
        r["f_excess_pb"] = pctrank_inc(ex_series, ex) if ex is not None else None

        # 10) 温度计
        num = den = 0.0
        ok = True
        for k, w in WEIGHTS.items():
            v = r.get(k)
            if v is None:
                ok = False
                break
            num += v * w
            den += w
        r["thermo"] = (num / den) if (ok and den) else None
        out_desc.append(r)

    return list(reversed(out_desc))


# ---------- 从 xlsx 抽取历史原始值 ----------

def extract_from_xlsx(path=XLSX):
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True)

    def col(sheet, idx, start=3):
        ws = wb[sheet]
        out = {}
        for i in range(start, ws.max_row + 1):
            d = ws.cell(row=i, column=1).value
            v = ws.cell(row=i, column=idx).value
            if isinstance(d, datetime) and isinstance(v, (int, float)):
                out[d.date().isoformat()] = v
        return out

    close = col("250日月跌幅均指滚动百分位", 2)
    amount = col("月均成交额同比增长率250日滚动分位数", 2)
    turnover = col("日均换手率", 2)
    up_num = col("上涨股票占比", 2)
    down_num = col("上涨股票占比", 3)
    total_num = col("上涨股票占比", 4)
    ma250 = col("指数偏离年线幅度", 3)
    limit_up = col("涨停家数和跌停家数", 2)
    limit_dn = col("涨停家数和跌停家数", 3)
    mkt_amount = col("平均成交额", 6)
    sw_elec = col("平均成交额", 12)
    sw_comp = col("平均成交额", 13)
    sw_media = col("平均成交额", 14)
    sw_tele = col("平均成交额", 15)
    pe_ttm = col("pe", 2)
    pb = col("pb", 2)
    mkt_pb = col("pb", 5)

    dates = sorted(set().union(close, amount, turnover, up_num, ma250, limit_up, pe_ttm, pb))
    rows = []
    for d in dates:
        rows.append({
            "date": d,
            "close": close.get(d),
            "amount": amount.get(d),
            "turnover": turnover.get(d),
            "up_num": up_num.get(d),
            "down_num": down_num.get(d),
            "total_num": total_num.get(d),
            "limit_up": limit_up.get(d),
            "limit_dn": limit_dn.get(d),
            "pe_ttm": pe_ttm.get(d),
            "pb": pb.get(d),
            "ma250": ma250.get(d),
            "mkt_amount": mkt_amount.get(d),
            "mkt_pb": mkt_pb.get(d),
            "sw_elec": sw_elec.get(d),
            "sw_comp": sw_comp.get(d),
            "sw_media": sw_media.get(d),
            "sw_tele": sw_tele.get(d),
        })
    return rows


def extract_reference(path=XLSX):
    """原表已算好的分位数与温度计，用于校验复刻精度。"""
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True)
    ws = wb["市场情绪温度计"]
    ref = {}
    for i in range(5, ws.max_row + 1):
        d = ws.cell(row=i, column=1).value
        if not isinstance(d, datetime):
            continue
        ref[d.date().isoformat()] = {
            "thermo": ws.cell(row=i, column=5).value,
            "f_ret": ws.cell(row=i, column=8).value,
            "f_amtyoy": ws.cell(row=i, column=9).value,
            "f_turn": ws.cell(row=i, column=10).value,
            "f_breadth": ws.cell(row=i, column=11).value,
            "f_dev": ws.cell(row=i, column=12).value,
            "f_limit": ws.cell(row=i, column=13).value,
            "f_amt": ws.cell(row=i, column=14).value,
            "f_pe": ws.cell(row=i, column=15).value,
            "f_pb": ws.cell(row=i, column=16).value,
            "f_excess_pb": ws.cell(row=i, column=17).value,
            "f_crowd": ws.cell(row=i, column=18).value,
        }
    return ref


# ---------- 落盘 ----------

def save_raw(rows):
    os.makedirs(DATA, exist_ok=True)
    with open(RAW_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=RAW_COLS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k) for k in RAW_COLS})


def load_raw():
    if not os.path.exists(RAW_CSV):
        return []
    with open(RAW_CSV, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    num = [c for c in RAW_COLS if c != "date"]
    for r in rows:
        for c in num:
            r[c] = None if r[c] in ("", "None") else float(r[c])
    return rows


def save_thermo(rows):
    os.makedirs(DATA, exist_ok=True)
    cols = ["date", "thermo"] + list(WEIGHTS.keys()) + DISPLAY_ONLY + \
           ["close", "amount", "turnover", "up_ratio30", "dev", "limit_diff30", "amt_share"]
    with open(TEMP_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(r[k], 6) if isinstance(r.get(k), float) else r.get(k)) for k in cols})


# ---------- 命令 ----------

def cmd_init():
    print("从 xlsx 抽取历史原始值 ...")
    rows = extract_from_xlsx()
    print("原始行数:", len(rows), "区间:", rows[0]["date"], "~", rows[-1]["date"])
    save_raw(rows)

    print("本地重算 ...")
    calc = compute(load_raw())
    ref = extract_reference()
    keys = ["thermo"] + [k for k in WEIGHTS] + DISPLAY_ONLY
    print("\n复刻精度（对照原表缓存值）")
    print("%-12s %8s %12s %12s" % ("因子", "样本数", "最大绝对误差", "平均绝对误差"))
    for k in keys:
        diffs = [abs(c[k] - ref[c["date"]][k])
                 for c in calc
                 if k in c and c.get(k) is not None
                 and c["date"] in ref and ref[c["date"]].get(k) is not None
                 and isinstance(ref[c["date"]][k], (int, float))]
        if diffs:
            print("%-12s %8d %12.8f %12.8f" % (k, len(diffs), max(diffs), sum(diffs) / len(diffs)))
        else:
            print("%-12s %8d %12s %12s" % (k, 0, "-", "-"))
    save_thermo(calc)
    valid = [c for c in calc if c.get("thermo") is not None]
    print("\n温度计可用区间:", valid[0]["date"], "~", valid[-1]["date"], "共", len(valid), "个交易日")
    print("最新温度计: %.4f" % valid[-1]["thermo"])


def cmd_append(payload_path):
    """payload: {"date":"2026-11-24", "close":..., ...} 只含当日原始值"""
    with open(payload_path, encoding="utf-8") as f:
        new = json.load(f)
    rows = load_raw()
    by_date = {r["date"]: r for r in rows}
    d = new.pop("date")
    if d in by_date:
        by_date[d].update({k: v for k, v in new.items() if v is not None})
        print("覆盖已存在日期:", d)
    else:
        rec = {k: None for k in RAW_COLS}
        rec.update(new)
        rec["date"] = d
        rows.append(rec)
        print("追加新日期:", d)
    rows.sort(key=lambda r: r["date"])
    save_raw(rows)

    calc = compute(load_raw())
    save_thermo(calc)
    valid = [c for c in calc if c.get("thermo") is not None]
    last = valid[-1]
    print("\n=== %s 温度计 ===" % last["date"])
    for k, w in WEIGHTS.items():
        if w:
            print("  %-12s %s" % (k, ("%.3f" % last[k]) if last.get(k) is not None else "-"))
    print("  %-12s %.4f" % ("thermo", last["thermo"]))
    if len(valid) > 1:
        print("  前一日 %s: %.4f  (%+.4f)" % (valid[-2]["date"], valid[-2]["thermo"], last["thermo"] - valid[-2]["thermo"]))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "init"
    if cmd == "init":
        cmd_init()
    elif cmd == "append":
        cmd_append(sys.argv[2])
    elif cmd == "show":
        calc = compute(load_raw())
        valid = [c for c in calc if c.get("thermo") is not None]
        for c in valid[-10:]:
            print("%s  thermo=%.4f  " % (c["date"], c["thermo"]) +
                  " ".join("%s=%s" % (k.replace("f_", ""), ("%.3f" % c[k]) if c.get(k) is not None else "-")
                           for k in WEIGHTS))
    else:
        print("用法: thermo.py [init|append <json>|show]")
