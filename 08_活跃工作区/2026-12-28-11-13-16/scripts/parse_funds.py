# -*- coding: utf-8 -*-
"""Parse iFinD CSV exports into a clean daily fund metrics table.

Usage:
  python3 scripts/parse_funds.py                # full rebuild from data/funds/daily_sh.csv + daily_sz.csv
  python3 scripts/parse_funds.py --incremental  # merge recent-window CSVs (incr_sh.csv / incr_sz.csv) into existing daily_funds.csv
"""
import csv, os, sys
from collections import defaultdict
from datetime import datetime

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(BASE, "data", "funds")

# Dates are detected from the data: weekdays >= 2026-11-23 that have completed daily metrics
# (iFinD intraday rows for the current day repeat the prior close and leave amount/turnover blank).
START_DATE = "20261123"

# position-based schemas of the second table returned by iFinD
SH = dict(code=0, name=1, date=2, aum=3, turnover=5, nav_chg=6, shares=7, close=8, amount=10, nav=11)
SZ = dict(code=0, name=1, date=2, nav=3, amount=5, shares=7, aum=8, turnover=10, close=11, nav_chg=12)

COLS = ["date", "code", "aum_yi", "shares_yi", "nav", "nav_chg_pct", "close", "amount_yi", "turnover_pct"]


def f(x):
    x = (x or "").strip()
    if x in ("", "\t", "-", "--"):
        return None
    try:
        return float(x)
    except Exception:
        return None


def parse_file(path, schema):
    rows = []
    lines = open(path, "rb").read().decode("utf-8-sig").splitlines()
    # iFinD CSV = 9-row overview block + detail table (no second header row)
    start = 10  # standard iFinD export: 9-row overview block + detail rows without header
    for i, l in enumerate(lines):
        if l.startswith("证券代码,") and ("收盘价" in l or "基金份额" in l or "基金规模" in l):
            start = i + 1
            break
    for line in lines[start:]:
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
        rows.append({
            "date": date, "code": r[schema["code"]].split(".")[0],
            "name": r[schema["name"]].strip(),
            "aum_yi": round(aum, 4) if aum is not None else None,
            "shares_yi": round(shares, 4) if shares is not None else None,
            "nav": f(r[schema["nav"]]),
            "nav_chg_pct": f(r[schema["nav_chg"]]),
            "close": f(r[schema["close"]]),
            "amount_yi": round(amt, 4) if amt is not None else None,
            "turnover_pct": f(r[schema["turnover"]]),
        })
    return rows


def valid_only(rows):
    """Keep only completed trading days: at least 10 funds report turnover amount."""
    by_date_amt = defaultdict(int)
    for x in rows:
        if x["amount_yi"] is not None:
            by_date_amt[x["date"]] += 1
    valid_dates = {d for d, n in by_date_amt.items() if n >= 10}
    return [x for x in rows if x["date"] in valid_dates]


def write_out(rows):
    out = os.path.join(D, "daily_funds.csv")
    with open(out, "w", newline="", encoding="utf-8") as fp:
        w = csv.DictWriter(fp, fieldnames=COLS, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k) for k in COLS})
    cnt = defaultdict(int)
    for r in rows:
        cnt[r["code"]] += 1
    last_date = max(r["date"] for r in rows)
    last = [r for r in rows if r["date"] == last_date]
    print("codes:", len(cnt), "rows:", len(rows), "last_date:", last_date)
    print("last-day total aum:", round(sum(r["aum_yi"] for r in last), 2), "total shares:", round(sum(r["shares_yi"] for r in last), 2))
    return out


def main():
    incremental = "--incremental" in sys.argv
    if incremental:
        new_rows = []
        for fn, schema in [("incr_sh.csv", SH), ("incr_sz.csv", SZ)]:
            p = os.path.join(D, fn)
            if os.path.exists(p) and os.path.getsize(p) > 20:
                new_rows += parse_file(p, schema)
            else:
                print("WARN missing/empty", p)
        new_rows = valid_only(new_rows)
        if not new_rows:
            print("no completed new rows found in incremental files; existing daily_funds.csv unchanged")
            return
        existing = {}
        p_out = os.path.join(D, "daily_funds.csv")
        if os.path.exists(p_out):
            for r in csv.DictReader(open(p_out, encoding="utf-8")):
                existing[(r["code"], r["date"])] = r
        for x in new_rows:
            existing[(x["code"], x["date"])] = x
        rows = sorted(existing.values(), key=lambda x: (x["code"], x["date"]))
        print("incremental rows parsed:", len(new_rows), "dates:", sorted({x["date"] for x in new_rows}))
        write_out(rows)
    else:
        all_rows = []
        for fn, schema in [("daily_sh.csv", SH), ("daily_sz.csv", SZ)]:
            all_rows += parse_file(os.path.join(D, fn), schema)
        all_rows = valid_only(all_rows)
        seen = {}
        for x in all_rows:
            seen[(x["code"], x["date"])] = x
        rows = sorted(seen.values(), key=lambda x: (x["code"], x["date"]))
        write_out(rows)
        for r in rows:
            if None in (r["aum_yi"], r["shares_yi"], r["nav"], r["close"]):
                print("NULL", r)


if __name__ == "__main__":
    main()
