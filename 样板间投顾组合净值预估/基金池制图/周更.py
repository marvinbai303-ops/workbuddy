# -*- coding: utf-8 -*-
"""
周更流水线：把「实时取到的原始行情文件」折算成各区间业绩，再调用定稿版式出图。
=====================================================================
本脚本不自己联网，只负责解析 + 计算 + 渲染。取数由上层（Agent/MCP）完成，落到 --raw 目录：

  数据源优先级（硬规则）：
    基金净值 —— 扶摇（同花顺金融数据 CLI，hithink-finance）主取 → 盈米（盈米基金 MCP）次之 → Wind 复核
    指数行情 —— iFinD 主取 → Wind 复核
    （扶摇 CLI 的 index 接口只认 6 位 .SH/.SZ/.BJ/.TI；中证 .CSI、国证 .CNI、境外 .GI 一律不支持，指数只能走 iFinD + Wind）

  raw/fund_*.json   盈米 BatchGetFundNavHistory 的原始返回（可多份，自动合并，优先级最高）
                    结构：[{ "fundCode":"009993", "data":{ "data":[ {"navDate":"2025年11月25日",
                            "nav":1.2591, "dailyReturn":"2.49%"}, ... ] } }]
  raw/ths_fund_<代码>.json  扶摇 CLI `fund nav --range fyear` 的导出
                    结构：[{ "nav_date":1795622400000, "unit_nav":1.7526, "adj_nav":1.7526 }, ...]
  raw/idx_<代码>.values.json  iFinD 区间涨跌幅（主源），dict：wk/mtd/ytd/rally/jul/s922/y2025/y2024/y2023
  raw/idx_<代码>.json         Wind get_index_kline 原始返回（复核用；有 values 时以 values 为准）
                    结构：{ "data": { "rows": [ ["2026-11-20T00:00:00.000+08:00", 开, 收, 高, 低, ...], ... ] } }

用法：
  python3 周更.py --asof 2026-11-27 --raw ./raw            # 池子读 ../更-产业趋势&指增基金池.xlsx「产业趋势池」
  python3 周更.py --asof 2026-11-27 --raw ./raw --xlsx 别的池子.xlsx
  python3 周更.py --asof 2026-11-27 --raw ./raw --allow-partial    # 覆盖率不足也照样出图（自测用）

约定：
  · 区间收益期初取起始日「前一交易日」，区间含首日；基金用日涨跌幅累乘（已含分红再投），指数用收盘点位比。
  · 取不到实时数据的标的，回落到工作簿缓存值，并在 stdout 的 WARN 里列出。
  · 基金实时覆盖 < 80% 时以 exit 1 退出，避免把旧数据当新数据发出去。
"""
import argparse, datetime as dt, glob, json, os, re, subprocess, sys
import openpyxl
import importlib.util, pathlib

HERE = pathlib.Path(__file__).parent
_spec = importlib.util.spec_from_file_location("poster", HERE / "生成观察池海报.py")
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)

EVENT_922 = (9, 22)          # 「9.22至今」的事件起点，可按需改

# Wind 代码别名：国证指数在 Wind 里是 .CNI 后缀，池内仍用 .SZ 展示
ALIAS = {"980107.CNI": "980107.SZ", "CN5082.CNI": "CN5082.SZ"}


# ───────────────────── 区间定义 ─────────────────────
def windows(asof: dt.date):
    mon_this = asof - dt.timedelta(days=asof.weekday())
    fri = mon_this - dt.timedelta(days=3)          # 上一个完整周的周五
    mon = fri - dt.timedelta(days=4)
    # 月份 / 年度一律取「截止日」所在的那个月、那一年：月初头几天运行时，
    # 上一个完整周还在上个月，用 asof 会算出 12.01–11.27 这种空区间。
    y = fri.year
    ev = dt.date(y, *EVENT_922)
    if ev > fri:                      # 年初运行时，事件起点算上一年
        ev = dt.date(y - 1, *EVENT_922)
    W = {
        "wk":    (mon, fri, "上周", ""),
        "mtd":   (dt.date(y, fri.month, 1), fri, "本月以来", ""),
        "ytd":   (dt.date(y, 1, 1), fri, f"{y}YTD", ""),
        "rally": (dt.date(y, 4, 1), dt.date(y, 6, 30), "4-6月冲顶", ""),
        "jul":   (dt.date(y, 6, 30), dt.date(y, 7, 30), "7月大跌", ""),
        "s922":  (ev, fri, f"{EVENT_922[0]}.{EVENT_922[1]}至今", ""),
    }
    for i in range(1, 4):
        yy = y - i
        W[f"y{i}"] = (dt.date(yy, 1, 1), dt.date(yy, 12, 31), f"{yy}年", "全年")
    return W


EXCEL_COLS = {"wk": "H", "mtd": "I", "ytd": "J", "rally": "K", "jul": "L",
              "s922": "M", "y1": "S", "y2": "T", "y3": "U"}


def load_rows(xlsx):
    """只读元信息 + 9 个业绩列缓存值；列位置固定，与年份无关"""
    ws = openpyxl.load_workbook(xlsx, data_only=True)[base.SHEET]
    rows = {}
    for r in range(4, ws.max_row + 1):
        code = (ws[f"D{r}"].value or "").strip()
        if not code:
            continue
        code = code[:-3] if code.upper().endswith(".OF") else code
        rec = {"code": code, "name": (ws[f"E{r}"].value or "").strip(),
               "tag": (ws[f"G{r}"].value or "").strip().replace("--", "-") or None,
               "pmg": (ws[f"F{r}"].value or "").strip() or None,
               "tenure": ws[f"Z{r}"].value}
        for k, c in EXCEL_COLS.items():
            v = ws[f"{c}{r}"].value
            rec[k] = float(v) if isinstance(v, (int, float)) else None
        rows[code] = rec
    return rows


def as_cols(W):
    """转成 生成观察池海报.py 的 COLS 结构：(key, 占位列名, 起, 止, 表头, 副标题)"""
    return [(k, "", s.isoformat(), e.isoformat(), lab, sub) for k, (s, e, lab, sub) in W.items()]


# ───────────────────── 解析原始文件 ─────────────────────
def _load_json(path):
    txt = open(path, encoding="utf-8", errors="ignore").read().strip()
    try:
        return json.loads(txt)
    except Exception:
        pass
    i = min([p for p in (txt.find("["), txt.find("{")) if p >= 0], default=-1)
    if i < 0:
        return None
    return json.loads(txt[i:])


def _d(s):
    m = re.match(r"(\d{4})\D+(\d{1,2})\D+(\d{1,2})", str(s))
    return dt.date(*map(int, m.groups())) if m else None


def parse_funds(raw_dir):
    """返回 {代码: {日期: 累计净值指数}}，按日涨跌幅累乘（分红再投口径）"""
    out = {}
    for f in sorted(glob.glob(os.path.join(raw_dir, "fund_*.json"))):
        data = _load_json(f)
        if not data:
            continue
        for item in (data if isinstance(data, list) else [data]):
            code = str(item.get("fundCode") or "").strip()
            rows = (((item.get("data") or {}).get("data")) or [])
            if not code or not rows:
                continue
            ser = {}
            for r in rows:
                d, ret = _d(r.get("navDate")), r.get("dailyReturn")
                if not d or ret is None:
                    continue
                try:
                    pct = float(str(ret).replace("%", ""))
                except Exception:
                    continue
                ser[d] = pct
            if not ser:
                continue
            cum, acc = {}, 1.0
            for d in sorted(ser):
                acc *= 1 + ser[d] / 100.0
                cum[d] = acc
            out[code] = cum
    return out


def parse_ths_funds(raw_dir):
    """扶摇（同花顺金融数据 CLI）fund nav 导出：raw/ths_fund_<代码>.json
       结构 [{ "nav_date": 1795622400000, "unit_nav": 1.7526, "adj_nav": 1.7526 }, ...]"""
    out = {}
    for f in glob.glob(os.path.join(raw_dir, "ths_fund_*.json")):
        code = os.path.basename(f)[len("ths_fund_"):-5].split(".")[0]
        data = _load_json(f)
        if isinstance(data, dict):
            data = (data.get("data") or {}).get("item") or []
        ser = {}
        for r in data or []:
            ms = r.get("nav_date")
            v = r.get("adj_nav") or r.get("unit_nav")
            if not ms or v is None:
                continue
            ser[dt.datetime.fromtimestamp(ms / 1000).date()] = float(v)
        if ser:
            out[code] = ser
    return out


def parse_idx(raw_dir):
    out = {}
    for f in glob.glob(os.path.join(raw_dir, "idx_*.json")):
        code = os.path.basename(f)[4:-5]
        code = ALIAS.get(code, code)
        data = _load_json(f) or {}
        rows = (((data.get("data") or {}).get("rows")) or [])
        ser = {}
        for r in rows:
            d = _d(r[0])
            if not d:
                continue
            try:
                ser[d] = float(r[2])
            except Exception:
                continue
        if ser:
            out[code] = ser
    return out


def parse_idx_values(raw_dir):
    """iFinD 主取的区间涨跌幅（dict: 窗口key -> 数值），文件名 raw/idx_<代码>.values.json"""
    out = {}
    for f in glob.glob(os.path.join(raw_dir, "idx_*.values.json")):
        code = os.path.basename(f)[4:-len(".values.json")]
        code = ALIAS.get(code, code)
        d = _load_json(f)
        if isinstance(d, dict):
            out[code] = d
    return out


def ret(ser, a, b):
    """期初取 a 之前最近一个交易日，期末取 b 之前最近一个交易日"""
    if not ser:
        return None
    ds = sorted(ser)
    prev = [x for x in ds if x < a]
    if not prev:
        return None
    upto = [x for x in ds if x <= b]
    if not upto:
        return None
    base_d, end_d = prev[-1], upto[-1]
    if base_d == end_d:
        return None
    v0 = ser[base_d]
    return (ser[end_d] / v0 - 1) * 100 if v0 else None


# ───────────────────── 交易日与对齐校验 ─────────────────────
def trading_days(mon, fri):
    """用扶摇 000300.SH 的日线数上周的实际交易日（沪深300 有 bar 即交易日）"""
    s_ms = int(dt.datetime.combine(mon, dt.time()).timestamp() * 1000)
    e_ms = int(dt.datetime.combine(fri, dt.time(23, 59, 59)).timestamp() * 1000)
    try:
        out = subprocess.run(["hithink-finance", "index", "history", "--thscode", "000300.SH",
                              "--start-ms", str(s_ms), "--end-ms", str(e_ms), "--format", "json"],
                             capture_output=True, text=True, timeout=60).stdout
        d = json.loads(out)
        items = ((d.get("data") or {}).get("item")) or []
        days = sorted({dt.datetime.fromtimestamp(i["date_ms"] / 1000).date() for i in items})
        return days, "fuyao"
    except Exception:
        days = [mon + dt.timedelta(days=k) for k in range(5) if (mon + dt.timedelta(days=k)).weekday() < 5]
        return days, "fallback-weekday"


def last_upto(ser, d):
    xs = [x for x in ser if x <= d]
    return max(xs) if xs else None


def align_report(used, funds, idxs, fri):
    """检查每个标的「≤截止日的最后一条数据」是否落在同一天"""
    ends, kind = {}, {}
    for c in used:
        ser = idxs.get(c) or funds.get(c)
        if not ser:
            continue
        ends[c] = last_upto(ser, fri)
        kind[c] = "指数" if not c.isdigit() else "基金"
    if not ends:
        return None
    target = max(v for v in ends.values() if v)
    lag = sorted([c for c, v in ends.items() if v != target])
    return target, lag, kind, ends


# ───────────────────── 主流程 ─────────────────────
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--asof", default=dt.date.today().isoformat())
    ap.add_argument("--raw", default=str(HERE / "raw"))
    ap.add_argument("--xlsx", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--allow-partial", action="store_true")
    ap.add_argument("--precheck", action="store_true", help="只做交易日预检，不取数不出图")
    ap.add_argument("--codes", choices=["fund", "index"], default=None,
                    help="只按 更-产业趋势&指增基金池.xlsx 打印池内基金/指数代码清单后退出，供定时任务取数")
    a = ap.parse_args()

    if a.codes:                          # 池子成员只认 Excel，避免沿用脚本里的静态常量
        base.load_pool(a.xlsx or None)
        pick = 1 if a.codes == "fund" else 2
        codes = [c for _, _, subs in base.STRUCT for s in subs for c in s[pick]]
        print(" ".join(codes))
        return 0

    asof = dt.date.fromisoformat(a.asof)
    W = windows(asof)
    mon, fri = W["wk"][0], W["wk"][1]

    if a.precheck:                       # 交易日预检：上周是否满 5 个交易日
        days, src = trading_days(mon, fri)
        flag = "FULL5" if len(days) == 5 else "SHORT"
        last = max(days) if days else None
        print(f"PRECHECK {mon}..{fri} trading_days={len(days)} {flag} source={src} last_bar={last}")
        print("DATES " + " ".join(str(d) for d in days))
        if flag == "SHORT":
            if last and last < fri:
                print(f"HINT 最后一条行情只到 {last}（未到 {fri}）：可能只是数据未更新，先稍后重跑预检；"
                      f"若多次仍如此再按假期处理。")
        return 0 if len(days) == 5 else 4
    base.COLS = as_cols(W)
    base.YTD_LABEL = W["ytd"][2]

    xlsx = a.xlsx or base.POOL_XLSX
    print("POOL", xlsx, f"[{base.POOL_SHEET}]")
    rows = base.load(xlsx)
    # 缓存里的年度键是 y2025/y2024/y2023，窗口键是 y1/y2/y3，按运行年份对齐
    for rec in rows.values():
        for i in (1, 2, 3):
            yk = f"y{asof.year - i}"
            if rec.get(yk) is not None and rec.get(f"y{i}") is None:
                rec[f"y{i}"] = rec.pop(yk)
    used = {c for _, _, subs in base.STRUCT for _, fs, ix in subs for c in list(fs) + list(ix)}
    rows = {c: r for c, r in rows.items() if c in used}
    funds = parse_funds(a.raw)
    idxs = parse_idx(a.raw)
    idxvals = parse_idx_values(a.raw)
    ths = parse_ths_funds(a.raw)
    for c, v in ths.items():          # 扶摇为主：覆盖盈米；盈米仅在扶摇缺数时兜底
        funds[c] = v

    fresh_f, fresh_i, warn = 0, 0, []
    for code, rec in rows.items():
        is_index = not code.isdigit()
        ser = idxs.get(code) if is_index else funds.get(code)
        ok = False
        for k, (s, e, lab, sub) in W.items():
            v = ret(ser, s, e) if ser else None
            if v is not None:
                rec[k] = round(v, 2)
                ok = True
            elif ser is None:
                pass          # 保留工作簿缓存值
        if is_index and code in idxvals:          # iFinD 区间值为准，覆盖序列计算结果
            for k, v in idxvals[code].items():
                if k in rec and isinstance(v, (int, float)):
                    rec[k] = round(float(v), 2)
                    ok = True
        if ser is None and code not in idxvals:
            warn.append(f"{code} {rec['name']} 无实时数据，沿用工作簿值")
        elif ok:
            fresh_i += is_index
            fresh_f += (not is_index)

    n_f = sum(1 for c in rows if c.isdigit())
    n_i = len(rows) - n_f
    cov_f = fresh_f / n_f if n_f else 0
    print(f"COVERAGE funds {fresh_f}/{n_f} ({cov_f:.0%})  indices {fresh_i}/{n_i}")
    for w in warn[:12]:
        print("WARN", w)
    if cov_f < 0.8 and not a.allow_partial:
        print("ERROR 基金实时覆盖率不足 80%，已中止，避免发出旧数据。")
        return 1

    # 对齐校验：所有标的「≤截止日的最后一条数据」必须同一天
    used = {c for _, _, subs in base.STRUCT for _, fs, ix in subs for c in list(fs) + list(ix)}
    ar = align_report(used, funds, idxs, fri)
    if ar:
        target, lag, kind, ends = ar
        cal, _ = trading_days(mon, fri)
        expected = cal[-1] if cal else fri
        if target < expected:
            print(f"ERROR 数据只到 {target}，本周应到 {expected}（行情尚未更新），已中止。")
            print("ALIGN 未通过：整体滞后，不是个别标的缺数。")
            if not a.allow_partial:
                return 2
        n_fund = sum(1 for c in used if c.isdigit())
        n_idx = len(used) - n_fund
        lf = [c for c in lag if kind[c] == "基金"]
        li = [c for c in lag if kind[c] == "指数"]
        cf = sum(1 for c in ends if kind[c] == "基金")     # 有序列、真正被校验的只数
        ci = sum(1 for c in ends if kind[c] == "指数")
        nv = n_idx - ci                                    # 走 iFinD 区间值、无序列的指数
        missing = [c for c in used if not (idxs.get(c) or funds.get(c)) and c not in idxvals]
        extra = f"（另 {nv} 条指数为 iFinD 区间值，按查询截止日天然对齐）" if nv else ""
        if missing:
            extra += f" missing={len(missing)}"
        print(f"ALIGN as_of={fri} target_last={target} "
              f"funds={cf-len(lf)}/{cf} indices={ci-len(li)}/{ci}{extra} lag={len(lag)}")
        for c in lag[:12]:
            print(f"LAG {c} {rows.get(c, {}).get('name', '')} last={last_upto(idxs.get(c) or funds.get(c), fri)}")
        for c in missing[:12]:
            print(f"MISSING {c} {rows.get(c, {}).get('name', '')}")
        if (lag or missing) and not a.allow_partial:
            print("ERROR 数据未全部拉齐到同一天（见 LAG/MISSING），已中止。请补齐后重跑，或加 --allow-partial 强制出图。")
            return 2
    else:
        print("ALIGN 无序列数据可校验（全部为 iFinD 区间值）")

    groups, stats, meta = base.build(rows)
    s, e = W["wk"][0], W["wk"][1]
    span = f"{s:%y%m%d} – {e:%y%m%d}"
    out_name = a.out or f"产业趋势基金观察池_{s:%y%m%d}-{e:%y%m%d}"
    dst = out_name if os.path.isabs(out_name) else str(pathlib.Path(base.ROOT) / os.path.splitext(out_name)[0])

    p = base.render(groups, stats, meta, dst, span, f"{e:%Y.%m.%d}")
    print("saved:", p)
    for k in ("all", "hold", "科技组", "医药组", "制造组"):
        v = stats[k]["wk"][0]
        print(f"STAT {k} wk={v:+.2f}%")
    print("STAT up_ratio=%.1f%%" % (meta["n_up"] / meta["n_all"] * 100))
    return 0


if __name__ == "__main__":
    sys.exit(main())
