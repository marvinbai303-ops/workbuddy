# -*- coding: utf-8 -*-
"""指增池取数：扶摇净值 + iFinD/扶摇指数 → 各区间收益与超额，并与工作簿缓存对拍"""
import json, glob, os, csv, datetime as dt

HERE = os.path.dirname(os.path.abspath(__file__))
W = {"wk": ("2026-11-23", "2026-11-27", "上周"),
     "mtd": ("2026-11-01", "2026-11-27", "本月以来"),
     "ytd": ("2026-01-01", "2026-11-27", "2026YTD"),
     "y1": ("2025-11-28", "2026-11-27", "近1年")}


def d(x):
    return dt.date.fromisoformat(x)


def ret(ser, a, b):
    if not ser:
        return None
    ds = sorted(ser)
    prev = [x for x in ds if x < a]
    upto = [x for x in ds if x <= b]
    if not prev or not upto:
        return None
    v0, v1 = ser[prev[-1]], ser[upto[-1]]
    return (v1 / v0 - 1) * 100 if v0 else None


def load_funds():
    out = {}
    for f in glob.glob(os.path.join(HERE, "ths_fund_*.json")):
        code = os.path.basename(f)[9:-5].split(".")[0]
        data = json.load(open(f))
        if isinstance(data, dict):
            data = (data.get("data") or {}).get("item") or []
        ser = {}
        for r in data:
            ms = r.get("nav_date")
            v = r.get("adj_nav") or r.get("unit_nav")
            if ms and v:
                ser[dt.datetime.fromtimestamp(ms / 1000).date()] = float(v)
        out[code] = ser
    return out


def load_idx():
    out = {}
    for f in glob.glob(os.path.join(HERE, "idx_*.json")):
        code = os.path.basename(f)[4:-5]
        data = json.load(open(f))
        ser = {}
        for r in (data.get("data") or {}).get("item") or []:
            ser[dt.datetime.fromtimestamp(r["date_ms"] / 1000).date()] = float(r["close_price"])
        out[code] = ser
    for r in csv.DictReader(open(os.path.join(HERE, "ifind_two_idx.csv"))):
        c = r["证券代码"]
        ser = out.setdefault(c, {})
        ser[dt.datetime.strptime(r["日期"], "%Y%m%d").date()] = float(r["收盘价"])
    return out


KEEP = ["000300.SH", "000905.SH", "000852.SH", "932000.CSI", "883418.TI", "930950.CSI"]


def main():
    meta = json.load(open(os.path.join(HERE, "blocks.json")))
    funds, idx = load_funds(), load_idx()
    out = {"asof": "2026-11-27", "blocks": []}
    for b in meta["blocks"]:
        if b["bench"] not in KEEP:
            continue
        bm = b["bench"]
        ir = {k: ret(idx.get(bm, {}), d(s), d(e)) for k, (s, e, _) in W.items()}
        nb = {"code": bm, "name": b["bench_name"], "r": {k: (round(v, 2) if v is not None else None)
                                                       for k, v in ir.items()}}
        rows = []
        for f in b["funds"]:
            c = f["code"]
            fr = {k: ret(funds.get(c, {}), d(s), d(e)) for k, (s, e, _) in W.items()}
            ex = {k: (fr[k] - ir[k] if fr[k] is not None and ir[k] is not None else None) for k in W}
            rows.append({**f, "r": {k: (round(v, 2) if v is not None else None) for k, v in fr.items()},
                         "ex": {k: (round(v, 2) if v is not None else None) for k, v in ex.items()}})
        out["blocks"].append({"bench": nb, "funds": rows})
        print(f"\n== {b['bench_name']} ({bm}) 基准 {nb['r']}")
        for x in sorted(rows, key=lambda z: (z["ex"]["wk"] is None, -(z["ex"]["wk"] or -99))):
            print(f"  {x['code']} {x['name'][:26]:28s} wk={x['r']['wk']:>7} ex={x['ex']['wk']:>7} "
                  f"| 缓存 wk={x['wk_cache']} ex={x['ex_cache']}")
    json.dump(out, open(os.path.join(HERE, "computed.json"), "w"), ensure_ascii=False, indent=1)
    print("\nsaved computed.json")


if __name__ == "__main__":
    main()
