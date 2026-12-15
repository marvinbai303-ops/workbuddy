#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""每日刷新 tech_brief/data/thermo_today.json

数据源：../industry_thermometer/data/thermometer.csv（由 thermo.py append 维护）
输出字段：date / thermo / frac / seq(120 日) / ma60 / y2026_hi / y2026_lo /
          delta20 / factors / ret1y / odds / up_mean / dn_mean / odds_n

口径见 FORMAT.md 3.2：
- thermo   = 9 项因子等权分位均值 × 100
- ret1y    = 收盘 / 250 个交易日前收盘 - 1
- odds     = 温度处于当前值 ±5 度样本中，后 60 日上涨组均值 / 下跌组均值绝对值
"""
import csv
import json
import os
import statistics

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.abspath(os.path.join(BASE, "..", "industry_thermometer", "data", "thermometer.csv"))
DST = os.path.join(BASE, "data", "thermo_today.json")

FAC_KEYS = ["f_ret", "f_amtyoy", "f_turn", "f_breadth", "f_dev",
            "f_limit", "f_amt", "f_pe", "f_crowd"]
BAND = 0.05          # ±5 度
HORIZON = 60         # 隐含赔率持有期


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def main():
    rows = [r for r in csv.DictReader(open(SRC, encoding="utf-8")) if r["thermo"]]
    if len(rows) < 300:
        raise SystemExit("thermometer.csv 有效行不足 300，拒绝生成")

    last = rows[-1]
    cur = f(last["thermo"])
    close = [f(r["close"]) for r in rows]

    # 近三年（726 交易日）分位——仅供内部参考，图上不展示
    win = [f(r["thermo"]) for r in rows[-726:]]
    frac = sum(1 for x in win if x < cur) / len(win) * 100

    # 20 日前 / 60 日均值
    prev20 = f(rows[-21]["thermo"]) if len(rows) > 21 else None
    ma60 = statistics.mean([f(r["thermo"]) for r in rows[-60:]])

    # 2026 年内高低
    y = [r for r in rows if r["date"] >= "2026-01-01"]
    hi = max(y, key=lambda r: f(r["thermo"]))
    lo = min(y, key=lambda r: f(r["thermo"]))

    # 近 120 日序列（折线）
    seq = [{"d": r["date"], "t": round(f(r["thermo"]) * 100, 2), "c": f(r["close"])}
           for r in rows[-120:]]

    # 近一年涨幅（250 交易日）
    ret1y = (close[-1] / close[-251] - 1) * 100 if len(close) > 251 and close[-251] else None

    # 隐含赔率
    ups, dns = [], []
    for i, r in enumerate(rows[:-HORIZON]):
        t = f(r["thermo"])
        if t is None or close[i] in (None, 0):
            continue
        if abs(t - cur) <= BAND:
            ret = close[i + HORIZON] / close[i] - 1
            (ups if ret > 0 else dns).append(ret)
    odds = (statistics.mean(ups) / abs(statistics.mean(dns))) if ups and dns else None

    out = dict(
        date=last["date"],
        thermo=round(cur * 100, 2),
        frac=round(frac, 1),
        seq=seq,
        ma60=round(ma60 * 100, 2),
        y2026_hi=[hi["date"], round(f(hi["thermo"]) * 100, 2)],
        y2026_lo=[lo["date"], round(f(lo["thermo"]) * 100, 2)],
        delta20=round((cur - prev20) * 100, 2) if prev20 is not None else 0.0,
        factors={k: round(f(last[k]), 3) for k in FAC_KEYS},
        ret1y=round(ret1y, 2) if ret1y is not None else None,
        odds=round(odds, 2) if odds else None,
        up_mean=round(statistics.mean(ups) * 100, 2) if ups else None,
        dn_mean=round(statistics.mean(dns) * 100, 2) if dns else None,
        odds_n=len(ups) + len(dns),
    )
    json.dump(out, open(DST, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print(f"{out['date']}  温度 {out['thermo']} 度  "
          f"分位 {out['frac']}%  1Y {out['ret1y']}%  赔率 {out['odds']}  "
          f"(n={out['odds_n']})  →  {os.path.relpath(DST, BASE)}")


if __name__ == "__main__":
    main()
