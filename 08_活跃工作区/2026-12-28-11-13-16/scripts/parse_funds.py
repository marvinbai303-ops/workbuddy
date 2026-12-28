# -*- coding: utf-8 -*-
"""Parse iFinD CSV exports into a clean daily fund metrics table."""
import csv, os
from collections import defaultdict

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(BASE, "data", "funds")

# Dates are detected from the data: weekdays >= 2026-11-23 that have completed daily metrics
# (iFinD intraday rows for the current day repeat the prior close and leave amount/turnover blank).
from datetime import datetime
START_DATE = "20261123"

# position-based schemas of the second table returned by iFinD
SH = dict(code=0, name=1, date=2, aum=3, turnover=5, nav_chg=6, shares=7, close=8, amount=10, nav=11)
SZ = dict(code=0, name=1, date=2, nav=3, amount=5, shares=7, aum=8, turnover=10, close=11, nav_chg=12)


def f(x):
    x = (x or "").strip()
    if x in ("", "\t", "-", "--"):
        return None
    try:
        return float(x)
    except Exception:
        return None


def main():
    all_rows = []
    for fn, schema in [("daily_sh.csv", SH), ("daily_sz.csv", SZ)]:
        lines = open(os.path.join(D, fn), "rb").read().decode("utf-8-sig").splitlines()
        # data starts after the 9-row overview block
        for line in lines[10:]:
            r = next(csv.reader([line]))
            if len(r) < 14:
                continue
            date = r[schema["date"]].strip()
            if date < START_DATE or datetime.strptime(date, "%Y%m%d").weekday() >= 5:
                continue
            shares = f(r[schema["shares"]])
            aum = f(r[schema["aum"]])
            if shares is not None and shares > 1e6:
                shares = shares / 1e8
            if aum is not None and aum > 1e6:
                aum = aum / 1e8
            amt = f(r[schema["amount"]])
            if amt is not None and amt > 1e5:  # iFinD 成交额原始单位为元
                amt = amt / 1e8
            rec = {
                "date": date, "code": r[schema["code"]].split(".")[0],
                "name": r[schema["name"]].strip(),
                "aum_yi": round(aum, 4) if aum is not None else None,
                "shares_yi": round(shares, 4) if shares is not None else None,
                "nav": f(r[schema["nav"]]),
                "nav_chg_pct": f(r[schema["nav_chg"]]),
                "close": f(r[schema["close"]]),
                "amount_yi": round(amt, 4) if amt is not None else None,
                "turnover_pct": f(r[schema["turnover"]]),
            }
            all_rows.append(rec)
    # keep only completed trading days: at least 10 funds report turnover amount
    by_date_amt = defaultdict(int)
    for x in all_rows:
        if x["amount_yi"] is not None:
            by_date_amt[x["date"]] += 1
    valid_dates = {d for d, n in by_date_amt.items() if n >= 10}
    all_rows = [x for x in all_rows if x["date"] in valid_dates]
    seen = {}
    for x in all_rows:
        seen[(x["code"], x["date"])] = x
    rows = sorted(seen.values(), key=lambda x: (x["code"], x["date"]))
    out = os.path.join(D, "daily_funds.csv")
    cols = ["date", "code", "aum_yi", "shares_yi", "nav", "nav_chg_pct", "close", "amount_yi", "turnover_pct"]
    with open(out, "w", newline="", encoding="utf-8") as fp:
        w = csv.DictWriter(fp, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)
    cnt = defaultdict(int)
    for r in rows: cnt[r["code"]] += 1
    print("codes:", len(cnt), "rows:", len(rows))
    print(dict(cnt))
    for r in rows:
        if None in (r["aum_yi"], r["shares_yi"], r["nav"], r["close"]):
            print("NULL", r)
    # last day snapshot
    last = [r for r in rows if r["date"] == "20261225"]
    print("2026-12-25 total aum:", round(sum(r["aum_yi"] for r in last), 2), "total shares:", round(sum(r["shares_yi"] for r in last), 2))


if __name__ == "__main__":
    main()
