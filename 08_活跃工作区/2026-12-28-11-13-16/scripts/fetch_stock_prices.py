# -*- coding: utf-8 -*-
"""Batch-download daily close prices for all stocks appearing in PCFs via hithink-finance CLI."""
import os, json, subprocess, csv, time
from datetime import datetime, timezone, timedelta
from concurrent.futures import ThreadPoolExecutor

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "data", "stocks")
TMP = os.path.join(OUT, "batches")
os.makedirs(TMP, exist_ok=True)
CST = timezone(timedelta(hours=8))

codes = [l.split(",")[0] for l in open(os.path.join(OUT, "stock_codes.txt"), encoding="utf-8").read().splitlines() if l.strip()]


def ths(code):
    return f"{code}.SH" if code[0] in ("6", "9") else f"{code}.SZ"


def ms(y, m, d):
    return int(datetime(y, m, d, tzinfo=CST).timestamp() * 1000)


START, END = ms(2026, 11, 20), ms(2026, 12, 29)


def fetch(batch_idx, chunk):
    outp = os.path.join(TMP, f"batch_{batch_idx:02d}.json")
    if os.path.exists(outp) and os.path.getsize(outp) > 1000:
        try:
            j = json.load(open(outp, encoding="utf-8"))
            if j.get("ok"):
                return batch_idx, "cached"
        except Exception:
            pass
    cmd = ["hithink-finance", "market", "history-batch", "--thscodes", ",".join(ths(c) for c in chunk),
           "--start-ms", str(START), "--end-ms", str(END), "--adjust", "none", "--interval", "1d",
           "--output", outp, "--file-format", "json"]
    last = ""
    for attempt in range(4):
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        try:
            j = json.loads(r.stdout.strip().splitlines()[-1])
            if j.get("ok"):
                return batch_idx, "ok"
            last = str(j.get("error"))[:120]
        except Exception as e:
            last = f"ERR {r.stdout[-120:]}"
        time.sleep(4 * (attempt + 1))
    return batch_idx, last


chunks = [codes[i:i + 35] for i in range(0, len(codes), 35)]
print("batches:", len(chunks), "codes:", len(codes))
res = []
with ThreadPoolExecutor(max_workers=1) as ex:
    for b, st in ex.map(lambda t: fetch(*t), enumerate(chunks)):
        res.append(st)
        print(b, st, flush=True)

# merge
rows = {}
names = {}
for l in open(os.path.join(OUT, "stock_codes.txt"), encoding="utf-8").read().splitlines():
    if l.strip():
        c, n = l.split(",", 1)
        names[c] = n
for i in range(len(chunks)):
    p = os.path.join(TMP, f"batch_{i:02d}.json")
    if not os.path.exists(p):
        continue
    try:
        j = json.load(open(p, encoding="utf-8"))
    except Exception:
        continue
    for it in j.get("data", {}).get("item", []):
        t = it["thscode"]
        c6 = t.split(".")[0]
        for k in it.get("item", []):
            d = datetime.fromtimestamp(k["date_ms"] / 1000, tz=CST).strftime("%Y%m%d")
            rows[(d, c6)] = k.get("close_price")
print("price rows:", len(rows), "stocks:", len({k[1] for k in rows}))
with open(os.path.join(OUT, "prices.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["date", "code", "name", "close"])
    for (d, c), px in sorted(rows.items()):
        w.writerow([d, c, names.get(c, ""), px])
miss = [c for c in codes if not any(k[1] == c for k in rows)]
print("missing stocks:", len(miss), miss[:20])
