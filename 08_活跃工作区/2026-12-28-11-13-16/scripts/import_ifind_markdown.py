# -*- coding: utf-8 -*-
"""Import the small inline iFinD markdown tables (recent 5 trading days) into daily_funds.csv.

Workflow (daily incremental update):
  1) Two iFinD MCP calls (9 SH funds, 9 SZ funds) over the recent ~5 trading days.
  2) Save the detail markdown table of each answer verbatim to:
       data/funds/incr_sh.md   (沪市 9 只)
       data/funds/incr_sz.md   (深市 9 只)
  3) python3 scripts/import_ifind_markdown.py
The script maps columns by header names (order-agnostic), normalises units, keeps only
completed trading days, and merges rows into data/funds/daily_funds.csv.
"""
import os, re, csv, sys, glob
from collections import defaultdict

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(BASE, "data", "funds")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parse_funds import valid_only, write_out, START_DATE

NUM_RE = re.compile(r"^-?[\d,]+(?:\.\d+)?%?$")


def num(x):
    x = (x or "").strip().replace("\t", "").replace(" ", "").replace(",", "")
    if x in ("", "-", "—", "--"):
        return None
    pct = x.endswith("%")
    x = x.rstrip("%")
    try:
        v = float(x)
        return v
    except Exception:
        return None


def parse_md_tables(text):
    """Return list of tables; each table is list of rows (list of cell strings)."""
    tables, cur = [], []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("|") and s.endswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c.replace(" ", "")) for c in cells if c != ""):
                continue  # separator row
            cur.append(cells)
        else:
            if cur:
                tables.append(cur); cur = []
    if cur:
        tables.append(cur)
    return tables


def pick_col(header, includes, excludes=()):
    for i, h in enumerate(header):
        if all(k in h for k in includes) and not any(k in h for k in excludes):
            return i
    return None


def parse_md_file(path):
    text = open(path, encoding="utf-8").read()
    out = []
    for tb in parse_md_tables(text):
        if len(tb) < 2:
            continue
        header = tb[0]
        if not any("证券代码" in h for h in header):
            continue
        ci = {
            "code": pick_col(header, ["证券代码"]),
            "name": pick_col(header, ["证券简称"]),
            "date": pick_col(header, ["日期"]),
            "aum": pick_col(header, ["基金规模"]),
            "shares": pick_col(header, ["基金份额"], ["净值", "增长率"]),
            "nav": pick_col(header, ["单位净值"], ["增长率", "累计", "币种", "日期"]),
            "nav_chg": pick_col(header, ["单位净值增长率"]),
            "close": pick_col(header, ["收盘价"]),
            "amount": pick_col(header, ["成交额"]),
            "turnover": pick_col(header, ["换手率"]),
        }
        need = ["code", "date", "aum", "shares", "nav", "close"]
        if any(ci[k] is None for k in need):
            # likely the overview table (净值日期) – skip
            continue
        for r in tb[1:]:
            if len(r) <= max(v for v in ci.values() if v is not None):
                continue
            code_raw = r[ci["code"]]
            m = re.match(r"(\d{6})", code_raw)
            if not m:
                continue
            date = r[ci["date"]].replace("-", "").strip()
            if not re.fullmatch(r"20\d{6}", date):
                continue
            aum = num(r[ci["aum"]])
            shares = num(r[ci["shares"]])
            amt = num(r[ci["amount"]]) if ci["amount"] is not None else None
            # normalise units to 亿元 / 亿份
            if aum is not None and aum > 1e6: aum /= 1e8
            if shares is not None and shares > 1e6: shares /= 1e8
            if amt is not None and amt > 1e5: amt /= 1e8
            rec = {
                "date": date, "code": m.group(1), "name": r[ci["name"]].strip() if ci["name"] is not None else "",
                "aum_yi": round(aum, 4) if aum is not None else None,
                "shares_yi": round(shares, 4) if shares is not None else None,
                "nav": num(r[ci["nav"]]),
                "nav_chg_pct": num(r[ci["nav_chg"]]) if ci["nav_chg"] is not None else None,
                "close": num(r[ci["close"]]),
                "amount_yi": round(amt, 4) if amt is not None else None,
                "turnover_pct": num(r[ci["turnover"]]) if ci["turnover"] is not None else None,
            }
            out.append(rec)
    return out


def main():
    files = [os.path.join(D, "incr_sh.md"), os.path.join(D, "incr_sz.md")]
    new_rows = []
    for p in files:
        if not os.path.exists(p):
            print("ERROR missing", p); sys.exit(1)
        rows = parse_md_file(p)
        print(os.path.basename(p), "parsed rows:", len(rows), "codes:", sorted({x['code'] for x in rows}))
        new_rows += rows
    if len({x["code"] for x in new_rows}) < 18:
        print("ERROR: expected 18 funds across the two files, got", len({x["code"] for x in new_rows})); sys.exit(1)
    new_rows = valid_only(new_rows)
    if not new_rows:
        print("ERROR: no completed trading-day rows found (amount/turnover may be blank for all rows)"); sys.exit(1)
    print("new completed rows:", len(new_rows), "dates:", sorted({x["date"] for x in new_rows}))
    p_out = os.path.join(D, "daily_funds.csv")
    existing = {}
    if os.path.exists(p_out):
        for r in csv.DictReader(open(p_out, encoding="utf-8")):
            existing[(r["code"], r["date"])] = r
    for x in new_rows:
        existing[(x["code"], x["date"])] = x
    rows = sorted(existing.values(), key=lambda x: (x["code"], x["date"]))
    write_out(rows)


if __name__ == "__main__":
    main()
