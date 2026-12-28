# -*- coding: utf-8 -*-
"""Fetch daily close prices (unadjusted) for all PCF constituent stocks from Tencent kline API."""
import os, json, csv, time, glob
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "data", "stocks")
CACHE = os.path.join(OUT, "tx")
os.makedirs(CACHE, exist_ok=True)

# rebuild universe from all PCF constituents (qty>0) so newly disclosed stocks are covered
names = {}
for p in glob.glob(os.path.join(BASE, "data", "pcf", "*", "*.json")):
    d = json.load(open(p, encoding="utf-8"))
    for comp in d.get("components", []):
        if comp.get("qty", 0) > 0:
            names[comp["code"]] = comp["name"]
if not names:
    for l in open(os.path.join(OUT, "stock_codes.txt"), encoding="utf-8").read().splitlines():
        if l.strip():
            c, n = l.split(",", 1); names[c] = n
open(os.path.join(OUT, "stock_codes.txt"), "w", encoding="utf-8").write("\n".join(f"{k},{v}" for k, v in sorted(names.items())))
codes = list(names)

S = requests.Session()
S.headers.update({"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"})


def sym(c):
    return ("sh" if c[0] in ("6", "9") else "sz") + c


def fetch(c):
    fn = os.path.join(CACHE, f"{c}.json")
    if os.path.exists(fn) and os.path.getsize(fn) > 200 and time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(fn))) == time.strftime("%Y-%m-%d"):
        return c, "cached"
    url = "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get"
    params = {"param": f"{sym(c)},day,2026-11-18,2026-12-29,60,"}
    for attempt in range(3):
        try:
            r = S.get(url, params=params, timeout=15)
            j = r.json()
            k = (j.get("data") or {}).get(sym(c)) or {}
            arr = k.get("day") or k.get("qfqday") or []
            if arr:
                json.dump(arr, open(fn, "w"))
                return c, "ok"
            time.sleep(0.5)
        except Exception as e:
            time.sleep(1)
    return c, "fail"


def main():
    ok = fail = 0
    fails = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(fetch, c) for c in codes]
        for i, f in enumerate(as_completed(futs)):
            c, st = f.result()
            if st in ("ok", "cached"):
                ok += 1
            else:
                fail += 1
                fails.append(c)
            if (i + 1) % 100 == 0:
                print("progress", i + 1, "ok", ok, "fail", fail, flush=True)
    print("done ok", ok, "fail", fail, fails[:30])
    rows = {}
    for c in codes:
        fn = os.path.join(CACHE, f"{c}.json")
        if not os.path.exists(fn):
            continue
        try:
            arr = json.load(open(fn))
        except Exception:
            continue
        for it in arr:
            d = it[0].replace("-", "")
            if d >= "20261120":
                rows[(d, c)] = float(it[2])  # [date, open, close, high, low, vol]
    with open(os.path.join(OUT, "prices.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["date", "code", "name", "close"])
        for (d, c), px in sorted(rows.items()):
            w.writerow([d, c, names.get(c, ""), px])
    print("price rows", len(rows), "stocks covered", len({k[1] for k in rows}))


if __name__ == "__main__":
    main()
