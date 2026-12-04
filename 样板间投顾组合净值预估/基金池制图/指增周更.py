# -*- coding: utf-8 -*-
"""守正&指增基金观察池 · 周更流水线

池子成员读 ../更-产业趋势&指增基金池.xlsx 的「指增池」表（一行一只基金，子池名称/说明、基准、
基准取数源、纳入、取数后缀都在表里维护）。

两段式，因为中证/国证指数（932000.CSI 等）扶摇不支持、只能走 iFinD MCP：

  python3 指增周更.py prep [--asof 2026-11-30]
      推导上周区间，写 指增raw/week.json，并打印需要从 iFinD 取的指数清单
  （Agent 调 iFinD MCP：指数日收盘，保存为 指增raw/ifind_idx.csv）
  python3 指增周更.py run
      扶摇取池内基金净值 + 扶摇口径指数行情 → 合并 iFinD → 算收益/超额 → 出图

数据源优先级：扶摇（同花顺 CLI）为主，iFinD 补 .CSI 指数，Wind 用于抽样复核。
"""
import argparse, csv, datetime as dt, json, os, subprocess, sys, time, pathlib
import concurrent.futures as cf
import openpyxl

HERE = pathlib.Path(__file__).parent
RAW = HERE / "指增raw"
POOL_XLSX = HERE.parent / "更-产业趋势&指增基金池.xlsx"
POOL_SHEET = "指增池"
IFIND_CSV = RAW / "ifind_idx.csv"
ZZQZ = "000985.CSI"                    # 顶部「中证全指」卡片，固定走 iFinD
# 下面两份只是「缺省取数源」：Excel E 列填了就以 Excel 为准
IFIND_CODES = ["000985.CSI", "932000.CSI", "000510.CSI", "701013.TI"]
FLY_CODES = ["000300.SH", "000905.SH", "000852.SH", "883418.TI"]
# 表头 → 内部字段：按名称定位列，允许增删列/调序，不写死列号与行数
HDR = {"子池名称": "name", "子池说明": "desc", "基准代码": "bench", "基准名称": "bench_name",
       "基准取数源": "source", "纳入": "include", "代码": "code", "名称": "fund_name",
       "基金经理": "pm", "任职日期": "tenure", "取数后缀": "suffix",
       "A类代码": "a_code", "备注": "note"}
OFF = ("×", "x", "X", "—", "-", "–", "否", "0", "N", "n", "no")
SUF = (".OF", ".SH", ".SZ", ".BJ")


def _txt(v):
    if v is None:
        return ""
    if isinstance(v, (dt.date, dt.datetime)):
        return v.strftime("%Y-%m-%d")
    return str(v).strip()


def _colmap(ws):
    m = {}
    for c in range(1, ws.max_column + 1):
        h = str(ws.cell(1, c).value or "").replace(" ", "").strip()
        k = HDR.get(h)
        if k and k not in m:
            m[k] = c
    return m


def load_pool(path=None):
    """读「指增池」表 → 子池列表（行数不设上限，加一行即一只基金）

    · 按表头名定位列，列增删/调序不影响；没有「纳入」列或留空 = 全部进图。
    · G 列代码可带后缀（003958.OF），也可只写 6 位由 K 列补；两者都认。
    · 子池按「基准代码」首次出现顺序生成，空子池自动丢弃。
    """
    ws = openpyxl.load_workbook(path or POOL_XLSX, data_only=True)[POOL_SHEET]
    cm = _colmap(ws)
    for need, lab in (("bench", "基准代码"), ("code", "代码")):
        if need not in cm:
            raise RuntimeError(f"「{POOL_SHEET}」表缺少必填列：{lab}")

    def cell(r, key):
        return _txt(ws.cell(r, cm[key]).value) if key in cm else ""

    blocks, by_bench = [], {}
    for r in range(2, ws.max_row + 1):
        code_raw, bench = cell(r, "code"), cell(r, "bench")
        if not code_raw or not bench or cell(r, "include") in OFF:
            continue
        base, _, tail = code_raw.partition(".")
        gsuf = "." + tail.upper() if tail else ""
        suf = gsuf if gsuf in SUF else cell(r, "suffix").upper()
        if suf and not suf.startswith("."):
            suf = "." + suf
        if suf not in SUF:
            suf = ".OF"
        if bench not in by_bench:
            src = cell(r, "source")
            if not src:
                src = "iFinD" if bench.upper().endswith((".CSI", ".CNI", ".GI")) else "扶摇"
            by_bench[bench] = {"bench": bench, "bench_name": cell(r, "bench_name"),
                               "name": cell(r, "name") or cell(r, "bench_name"),
                               "desc": cell(r, "desc"),
                               "source": "iFinD" if "ifind" in src.lower() else "扶摇",
                               "funds": []}
            blocks.append(by_bench[bench])
        by_bench[bench]["funds"].append({
            "code": base, "raw_code": base + suf,
            "name": cell(r, "fund_name"), "pm": cell(r, "pm") or None,
            "tenure": cell(r, "tenure") or None,
            "a_code": cell(r, "a_code") or None, "note": cell(r, "note") or None})
    return [b for b in blocks if b["funds"]]


def d(x):
    return x if isinstance(x, dt.date) else dt.date.fromisoformat(str(x)[:10])


def windows(asof: dt.date):
    mon_this = asof - dt.timedelta(days=asof.weekday())
    fri = mon_this - dt.timedelta(days=3)          # 上一个完整周的周五
    mon = fri - dt.timedelta(days=4)
    try:
        y1s = dt.date(fri.year - 1, fri.month, fri.day) + dt.timedelta(days=1)
    except ValueError:                              # 2/29
        y1s = dt.date(fri.year - 1, 2, 28) + dt.timedelta(days=1)
    return {"wk": (mon, fri),
            "mtd": (dt.date(fri.year, fri.month, 1), fri),
            "ytd": (dt.date(fri.year, 1, 1), fri),
            "y1": (y1s, fri)}


def week_meta(W):
    s, e = W["wk"]
    return {"week_start": s.isoformat(), "week_end": e.isoformat(),
            "mtd_start": W["mtd"][0].isoformat(), "ytd_start": W["ytd"][0].isoformat(),
            "y1_start": W["y1"][0].isoformat(),
            "span": f"{s:%y%m%d} – {e:%y%m%d}", "asof": f"{e:%Y.%m.%d}",
            "file_tag": f"{s:%y%m%d}-{e:%y%m%d}"}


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


# ───────────────────── 取数 ─────────────────────
def fly_fund(code_raw):
    out = subprocess.run(["hithink-finance", "fund", "nav", "--thscode", code_raw,
                          "--range", "tyear", "--format", "json"],
                         capture_output=True, text=True, timeout=120).stdout
    try:
        it = json.loads(out)["data"]["item"]
    except Exception:
        return None
    ser = {}
    for r in it:
        v = r.get("adj_nav") or r.get("unit_nav")
        if r.get("nav_date") and v:
            ser[dt.datetime.fromtimestamp(r["nav_date"] / 1000).date()] = float(v)
    return ser or None


def fly_index(code, start, end):
    s = int(dt.datetime.combine(start, dt.time()).timestamp() * 1000)
    e = int(dt.datetime.combine(end, dt.time(23, 59)).timestamp() * 1000)
    out = subprocess.run(["hithink-finance", "index", "history", "--thscode", code,
                          "--start-ms", str(s), "--end-ms", str(e), "--format", "json"],
                         capture_output=True, text=True, timeout=120).stdout
    try:
        it = json.loads(out)["data"]["item"]
    except Exception:
        return None
    return {dt.datetime.fromtimestamp(r["date_ms"] / 1000).date(): float(r["close_price"])
            for r in it} or None


def load_ifind():
    if not IFIND_CSV.exists():
        return {}
    out = {}
    for r in csv.DictReader(open(IFIND_CSV, encoding="utf-8-sig")):
        c = (r.get("证券代码") or "").strip()
        if not c:
            continue
        try:
            out.setdefault(c, {})[dt.datetime.strptime(r["日期"].strip(), "%Y%m%d").date()] = \
                float(r["收盘价"])
        except Exception:
            continue
    return out


def refresh_sizes(codes, sufs=None, max_age_days=14):
    sufs = sufs or {}
    p = RAW / "size.json"
    old = json.load(open(p)) if p.exists() else {}
    fresh = p.exists() and (time.time() - p.stat().st_mtime) / 86400 < max_age_days
    missing = [c for c in codes if not old.get(c)]
    if fresh and not missing:
        print(f"SIZE cached ({len(old)} 只，{(time.time()-p.stat().st_mtime)/86400:.0f} 天前)")
        return old
    if fresh:
        print(f"SIZE 缓存缺 {len(missing)} 只，增量补取")
    codes = missing if fresh else codes

    def one(c):
        suf = sufs.get(c, ".OF")
        out = subprocess.run(["hithink-finance", "fund", "profile", "--thscode", c + suf,
                              "--format", "json"], capture_output=True, text=True, timeout=90).stdout
        try:
            return c, json.loads(out)["data"]["item"][0].get("fund_scale")
        except Exception:
            return c, old.get(c)

    new = dict(old)
    with cf.ThreadPoolExecutor(6) as ex:
        for c, v in ex.map(one, codes):
            new[c] = v
    json.dump(new, open(p, "w"))
    print(f"SIZE refreshed {sum(1 for v in new.values() if v)}/{len(new)}")
    return new


# ───────────────────── 主流程 ─────────────────────
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["prep", "run"])
    ap.add_argument("--asof", default=dt.date.today().isoformat())
    a = ap.parse_args()
    asof = d(a.asof)
    W = windows(asof)
    meta = week_meta(W)
    s, e = W["wk"]

    if a.phase == "prep":
        if not RAW.exists():
            RAW.mkdir()
        json.dump(meta, open(RAW / "week.json", "w"), ensure_ascii=False, indent=1)
        print(f"WEEK {s} .. {e}")
        print("IFIND 需要以下指数日收盘（保存 CSV 到 指增raw/ifind_idx.csv，"
              "列：证券代码,证券简称,日期,收盘价；日期格式 YYYYMMDD）")
        try:
            need = sorted({b["bench"] for b in load_pool() if b["source"] == "iFinD"} | {ZZQZ})
        except Exception:
            need = IFIND_CODES
        for c in need:
            print(f"  - {c}  {s:%Y-%m-%d} .. {e:%Y-%m-%d}（建议从 {s - dt.timedelta(days=400)} 起取，"
                  f"便于区间基点回溯）")
        return 0

    # ---------- run ----------
    w = json.load(open(RAW / "week.json"))
    assert w["week_end"] == meta["week_end"], "week.json 与本机日期不一致，请先跑 prep"
    blocks = load_pool()
    codes = [(f["code"], f["raw_code"]) for b in blocks for f in b["funds"]]
    sufs = {f["code"]: f["raw_code"][-3:] for b in blocks for f in b["funds"]}
    fly_codes = [b["bench"] for b in blocks if b["source"] != "iFinD"]
    ifind_codes = sorted({b["bench"] for b in blocks if b["source"] == "iFinD"} | {ZZQZ})
    print(f"POOL {len(codes)} 只 / {len(blocks)} 个子池  fly={len(fly_codes)} ifind={len(ifind_codes)}")

    funds = {}
    with cf.ThreadPoolExecutor(6) as ex:
        for (c, _), ser in zip(codes, ex.map(lambda t: fly_fund(t[1]), codes)):
            if ser:
                funds[c] = ser
    miss = [c for c, _ in codes if c not in funds]
    print(f"NAV {len(funds)}/{len(codes)}" + (f"  MISS={miss}" if miss else ""))

    idx = {}
    for c in fly_codes:
        ser = fly_index(c, s - dt.timedelta(days=400), e)
        if ser:
            idx[c] = ser
    for c in ifind_codes:
        ser = load_ifind().get(c)
        if ser:
            idx[c] = ser
    # 兜底：表里标 iFinD 但 CSV 缺数、而扶摇又能取的（6 位 .SH/.SZ/.BJ/.TI），用扶摇补齐
    for c in [x for x in ifind_codes if x not in idx]:
        head, _, suf = c.partition(".")
        if len(head) == 6 and head.isdigit() and suf.upper() in ("SH", "SZ", "BJ", "TI"):
            ser = fly_index(c, s - dt.timedelta(days=400), e)
            if ser:
                idx[c] = ser
                print(f"WARN {c} 表内标 iFinD 但 CSV 无此码，已用扶摇补齐（建议把取数源改成扶摇）")
    lacking = [c for c in fly_codes + ifind_codes if c not in idx]
    if lacking:
        print(f"ERROR 缺指数数据 {lacking}；.CSI 走 iFinD，请确认 指增raw/ifind_idx.csv")
        return 3
    print(f"IDX {len(idx)}/{len(fly_codes)+len(ifind_codes)}")

    # 对齐检查：所有序列「≤周五的最后一条」应落在同一交易日
    cal = sorted(idx["000300.SH"])
    last_bar = max([x for x in cal if x <= e], default=None)
    lag = [c for c in idx if max([x for x in idx[c] if x <= e], default=None) != last_bar]
    print(f"ALIGN last_bar={last_bar} lag={lag if lag else 0}")
    if last_bar != e:
        print(f"ERROR 行情只到 {last_bar}，未到 {e}，可能未更新；中止。")
        return 4

    sizes = refresh_sizes([c for c, _ in codes], sufs)

    out = {"asof": e.isoformat(), "zzqz": {"code": "000985.CSI", "name": "中证全指",
                                           "wk": round(ret(idx["000985.CSI"], W["wk"][0], e), 2)},
           "blocks": []}
    for b in blocks:
        bm = b["bench"]
        br = {k: ret(idx[bm], st, en) for k, (st, en) in W.items()}
        rows = []
        for f in b["funds"]:
            c = f["code"]
            fr = {k: ret(funds.get(c), st, en) for k, (st, en) in W.items()}
            ex = {k: (fr[k] - br[k] if fr[k] is not None and br[k] is not None else None)
                  for k in W}
            rows.append({**{k: f.get(k) for k in ("code", "raw_code", "name", "pm", "tenure")},
                         "r": {k: (round(v, 2) if v is not None else None) for k, v in fr.items()},
                         "ex": {k: (round(v, 2) if v is not None else None) for k, v in ex.items()}})
        out["blocks"].append({"bench": {"code": bm, "name": b["bench_name"],
                                        "r": {k: (round(v, 2) if v is not None else None)
                                              for k, v in br.items()}},
                              "name": b.get("name") or b["bench_name"],
                              "desc": b.get("desc") or "",
                              "funds": rows})

    json.dump(out, open(RAW / "computed.json", "w"), ensure_ascii=False, indent=1)
    cov = sum(1 for b in out["blocks"] for f in b["funds"] if f["r"]["wk"] is not None)
    print(f"COVERAGE wk {cov}/{len(codes)}  zzqz={out['zzqz']['wk']:+.2f}%")
    for b in out["blocks"]:
        xs = [f["ex"]["wk"] for f in b["funds"] if f["ex"]["wk"] is not None]
        w_ = sum(1 for x in xs if x > 0)
        print(f"STAT {b['bench']['name']:12s} n={len(b['funds']):2d} win={w_:2d} "
              f"eq={sum(xs)/len(xs):+.2f}  bench={b['bench']['r']['wk']:+.2f}")
    if cov < len(codes) * 0.85:
        print("ERROR 上周净值覆盖率不足 85%，中止出图。")
        return 5
    if cov < len(codes):
        print(f"WARN 有 {len(codes)-cov} 只缺上周净值，图中显示「—」，请人工复核后发送。")

    sys.path.insert(0, str(HERE))
    spec = __import__("importlib.util", fromlist=["util"]).spec_from_file_location(
        "poster", HERE / "生成指增海报.py")
    mod = __import__("importlib.util", fromlist=["util"]).module_from_spec(spec)
    spec.loader.exec_module(mod)
    png = mod.main()
    print("DONE", png)
    return 0


if __name__ == "__main__":
    sys.exit(main())
