# -*- coding: utf-8 -*-
"""样板间投顾组合 · 夜间净值预估引擎（出图）

口径与监控模板一致：
  · 组合自「上线日」净值 = 1，买入持有、权重随涨跌漂移；
  · 调仓/动平衡后按新权重继续，期初净值承接上一交易日；
  · 每日按年化费率折日扣费：(1-fee)^(自然日/365)。
历史锚点取模板『实盘组合净值』最后一行（已由 iFinD 刷新过的真实净值），
其后由本脚本按日续算，因此不会与手工模板产生水平漂移。

用法：
  python3 净值预估.py --check     # 只打印数字，核对模板
  python3 净值预估.py             # 出 5 张图 + 明细 csv
  python3 净值预估.py --asof 2026-12-03
"""
import argparse, csv, datetime as dt, json, os, re, subprocess, tempfile
import openpyxl

HERE = os.path.dirname(os.path.abspath(__file__))
XLSX = os.path.join(HERE, "监控模板.xlsx")
RAW = os.path.join(HERE, "raw")
OUT = os.path.join(HERE, "output")

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

ALIAS = {"10/90基石": "10-90基石", "10/90": "10-90",
         "20/80": "20-80", "30/70": "30-70"}
ORDER = ["10/90基石", "10/90", "20/80", "30/70", "产业趋势基石", "产业趋势", "产业趋势2号"]
GROUP_ORDER = ["10/90策略", "20/80策略", "30/70策略", "产业趋势策略"]
PAGES = [
    ("每日1090", "10/90投顾组合业绩预估", ["10/90基石", "10/90"], "02_10-90"),
    ("每日3070", "30/70投顾组合业绩预估", ["30/70"], "03_30-70"),
    ("每日产业趋势", "产业趋势投顾业绩组合预估", ["产业趋势基石/产业趋势", "产业趋势2号"], "04_产业趋势"),
    ("每日2080", "20/80投顾组合业绩预估", ["20/80"], "05_20-80"),
]
# 『实盘组合净值』每组合 3 列（净值/日收益/回撤），取净值列
NAVCOL = {"产业趋势": 2, "产业趋势基石": 5, "产业趋势2号": 8,
          "10/90": 11, "10/90基石": 14, "30/70": 17, "20/80": 20}


# ───────────────────────── 数据 ─────────────────────────
def load_navs():
    out = {}
    for fn in sorted(os.listdir(RAW)):
        if not (fn.startswith("ths_fund_") and fn.endswith(".json")):
            continue
        code = fn[len("ths_fund_"):-5]
        with open(os.path.join(RAW, fn), encoding="utf-8") as f:
            d = json.load(f)
        ser = {}
        for r in d["data"]["item"]:
            v = r.get("adj_nav") or r.get("unit_nav")
            if r.get("nav_date") and v:
                ser[dt.datetime.fromtimestamp(r["nav_date"] / 1000).date()] = float(v)
        if ser:
            out[code] = ser
    return out


def trade_dates(navs):
    cnt = {}
    for ser in navs.values():
        for d in ser:
            cnt[d] = cnt.get(d, 0) + 1
    need = max(3, int(len(navs) * 0.4))
    return sorted(d for d, c in cnt.items() if c >= need)


def nav_on(ser, d):
    if not ser:
        return None
    ks = [k for k in ser if k <= d]
    return ser[max(ks)] if ks else None


class Book:
    def __init__(self, path=XLSX):
        self.wb = openpyxl.load_workbook(path, data_only=True)
        self.navs = load_navs()
        self.dates = trade_dates(self.navs)
        self._portfolios()

    def _portfolios(self):
        ws = self.wb["每日组合"]
        self.port, group = {}, None
        for r in range(4, ws.max_row + 1):
            a = ws.cell(r, 1).value
            if not a:
                continue
            a = str(a).strip()
            if a.endswith("策略"):
                group = a
                continue
            e, f = ws.cell(r, 5).value, ws.cell(r, 6).value
            if isinstance(e, dt.datetime) and isinstance(f, (int, float)):
                self.port[a] = {"group": group, "start": e.date(), "fee": float(f)}

    def periods(self, name):
        ws = self.wb["分期持仓明细"]
        key = ALIAS.get(name, name)
        rows = []
        for r in range(5, ws.max_row + 1):
            a = ws.cell(r, 1).value
            if not a or str(a).split("·")[0].strip() != key:
                continue
            aa = ws.cell(r, 27).value
            if not isinstance(aa, dt.datetime):
                continue
            w = {}
            for c in range(2, 45):
                v, code = ws.cell(r, c).value, ws.cell(3, c).value
                if isinstance(v, (int, float)) and v > 1e-9 and code:
                    w[str(code).strip()] = float(v)
            rows.append({"label": str(a), "start": aa.date(), "w": w})
        return sorted(rows, key=lambda x: x["start"])

    def excel_series(self, name):
        ws = self.wb["实盘组合净值"]
        col = NAVCOL[name]
        ser = {}
        for r in range(5, ws.max_row + 1):
            d, v = ws.cell(r, 1).value, ws.cell(r, col).value
            if isinstance(d, dt.datetime) and isinstance(v, (int, float)) and v > 0:
                ser[d.date()] = float(v)
        return ser

    def period_at(self, ps, d):
        hit = None
        for p in ps:
            if p["start"] <= d:
                hit = p
        return hit

    def prev_trade(self, d):
        ps = [x for x in self.dates if x < d]
        return ps[-1] if ps else None

    def first_trade_after(self, d):
        ps = [x for x in self.dates if x > d]
        return ps[0] if ps else None


def build_series(b, name, asof):
    """模板锚点 + 逐日续算。返回 {date: nav}"""
    meta = b.port[name]
    ps = b.periods(name)
    ser = b.excel_series(name)
    last = max(ser) if ser else meta["start"]
    if not ser:
        ser = {last: 1.0}
    dates = [d for d in b.dates if last < d <= asof]
    p = b.period_at(ps, last)
    if not dates or not p:
        return ser
    v = {c: w * ser[last] for c, w in p["w"].items()}
    V, prev = ser[last], last
    for d in dates:
        np_ = b.period_at(ps, d)
        if np_ and np_ is not p:                      # 调仓生效：按新权重重置
            p = np_
            tot = sum(v.values()) or V
            v = {c: w * tot for c, w in p["w"].items()}
        for c in list(v):
            a0, a1 = nav_on(b.navs.get(c), prev), nav_on(b.navs.get(c), d)
            if a0 and a1:
                v[c] *= a1 / a0
        V = sum(v.values()) * (1 - meta["fee"]) ** ((d - prev).days / 365)
        ser[d] = V
        prev = d
    return ser


# ───────────────────────── 指标 ─────────────────────────
def portfolio_rows(b, asof):
    monday = asof - dt.timedelta(days=asof.weekday())
    week0 = b.prev_trade(monday) or monday
    prevd = b.prev_trade(asof)
    rows, series = [], {}
    for name in ORDER:
        ser = build_series(b, name, asof)
        series[name] = ser
        v1, v0, vw = ser.get(asof), ser.get(prevd), ser.get(week0)
        rows.append({
            "name": name, "group": b.port[name]["group"],
            "start": b.port[name]["start"], "fee": b.port[name]["fee"],
            "day": v1 / v0 - 1 if v1 and v0 else None,
            "week": v1 / vw - 1 if v1 and vw else None,
            "since": v1 - 1 if v1 else None,
            "nav": v1,
        })
    return rows, series, week0


def fund_rows(b, asof, week0, page):
    sheet, title, blocks_wanted = page[0], page[1], page[2]
    ws = b.wb[sheet]
    blocks, cur = [], None
    for r in range(5, ws.max_row + 1):
        a, bb, f = ws.cell(r, 1).value, ws.cell(r, 2).value, ws.cell(r, 6).value
        if a == "基金代码" and isinstance(bb, str):
            cur = {"title": bb.strip(), "funds": []}
            blocks.append(cur)
            continue
        if cur and isinstance(a, str) and re.match(r"^\d{6}\.OF$", a.strip()):
            cur["funds"].append({"code": a.strip()[:6], "name": str(bb),
                                 "w": float(f) if isinstance(f, (int, float)) else 0.0})
    for blk in blocks:
        nm = max((n for n in b.port if blk["title"].startswith(n)), key=len, default=None)
        if not nm:
            continue
        base = b.port[nm]["start"]
        for f in blk["funds"]:
            ser = b.navs.get(f["code"])
            if not ser:
                f.update(day=None, week=None, since=None)
                continue
            last = max(d for d in b.dates if d <= asof and nav_on(ser, d))
            v1 = nav_on(ser, last)
            pv = b.prev_trade(last)
            v0 = nav_on(ser, pv) if pv else None
            vw = nav_on(ser, week0)
            vb = nav_on(ser, base) or nav_on(ser, b.first_trade_after(base))
            f.update(day=v1 / v0 - 1 if v0 else None,
                     week=v1 / vw - 1 if vw else None,
                     since=v1 / vb - 1 if vb else None,
                     navdate=last)
    return blocks


# ───────────────────────── 渲染 ─────────────────────────
CSS = """
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;
     background:#fff;width:820px;color:#1a1a1a;-webkit-font-smoothing:antialiased}
.hd{height:46px;background:#1F3864;color:#fff;display:flex;align-items:center;
    justify-content:space-between;padding:0 18px;font-size:22px;font-weight:700;letter-spacing:.5px}
.hd .d{font-size:17px;font-weight:600;letter-spacing:0}
.note{height:32px;line-height:32px;background:#FBFBFB;color:#C00000;font-size:15px;
      font-weight:700;text-align:center;border-bottom:1px solid #E6E6E6}
table{width:100%;border-collapse:collapse;table-layout:fixed;font-size:16px}
th{background:#E7E6E6;color:#1a1a1a;font-weight:700;height:36px;font-size:16px;
   border:1px solid #D6D6D6}
td{height:34px;text-align:center;border:1px solid #EDEDED;font-variant-numeric:tabular-nums}
td.nm{text-align:left;padding-left:18px}
tr.grp td{background:#E9E9F5;font-weight:700;text-align:left;padding-left:14px;height:36px}
tr.hi td{background:#DCE9F7;font-weight:700}
.up{color:#C00000}.dn{color:#0E7A3C}.fl{color:#404040}
.sec{font-size:17px;font-weight:700;padding:12px 0 8px 4px}
.wrap{padding-bottom:10px}
"""


def fmt(v, sign=True):
    if v is None:
        return '<td class="fl">—</td>'
    s = ("%.2f%%" if sign else "%.2f%%") % (v * 100)
    cls = "up" if v > 5e-6 else ("dn" if v < -5e-6 else "fl")
    return '<td class="%s">%s</td>' % (cls, s)


def table_overview(rows, since_label="累计涨跌"):
    h = ('<table><colgroup><col style="width:34%"><col style="width:16%">'
         '<col style="width:17%"><col style="width:17%"><col style="width:16%">'
         '</colgroup><tr><th>组合名称</th><th>日涨跌</th><th>本周以来</th><th>'
         + since_label + '</th><th>上线日期</th></tr>')
    body = ""
    for g in GROUP_ORDER:
        grp = [r for r in rows if r["group"] == g]
        if not grp:
            continue
        body += '<tr class="grp"><td colspan="5">%s</td></tr>' % g
        for r in grp:
            body += ('<tr><td class="nm">%s</td>%s%s%s<td class="fl">%s</td></tr>'
                     % (r["name"], fmt(r["day"]), fmt(r["week"]), fmt(r["since"]),
                        r["start"].strftime("%Y/%-m/%-d")))
    return h + body + "</table>"


def table_holdings(funds):
    h = ('<table><colgroup><col style="width:42%"><col style="width:15%">'
         '<col style="width:15%"><col style="width:16%"><col style="width:12%">'
         '</colgroup><tr><th>基金名称</th><th>日涨跌</th><th>本周以来</th>'
         '<th>上线以来</th><th>比例</th></tr>')
    body = ""
    for f in funds:
        body += ('<tr><td class="nm">%s</td>%s%s%s<td class="fl">%.2f%%</td></tr>'
                 % (f["name"], fmt(f.get("day")), fmt(f.get("week")),
                    fmt(f.get("since")), f["w"] * 100))
    return h + body + "</table>"


def shot(html, out_base):
    html_path = out_base + ".html"
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html)
    png_raw = out_base + "_raw.png"
    prof = tempfile.mkdtemp()
    subprocess.run([CHROME, "--headless=new", "--no-sandbox", "--disable-gpu",
                    "--hide-scrollbars", f"--user-data-dir={prof}",
                    "--force-device-scale-factor=2", "--window-size=820,3200",
                    f"--screenshot={png_raw}", "file://" + html_path],
                   capture_output=True)
    from PIL import Image
    im = Image.open(png_raw).convert("RGB")
    w, h = im.size
    px = im.load()
    bg = px[5, h - 5]
    last = 0
    for y in range(h - 1, -1, -1):
        if px[w // 2, y] != bg:
            last = y
            break
    im.crop((0, 0, w, last + 7)).save(out_base + ".png")
    os.remove(png_raw)
    return out_base + ".png"


def page(title, asof, body):
    return ("<html><head><meta charset='utf-8'><style>%s</style></head><body>"
            "<div class='hd'><span>%s</span><span class='d'>更新日期：%s</span></div>"
            "<div class='note'>注：收益率数据根据相关组合的持仓、费率估算，仅供内部参考，请勿外发</div>"
            "<div class='wrap'>%s</div></body></html>"
            % (CSS, title, asof.strftime("%Y-%m-%d"), body))


def render(b, rows, asof, week0):
    os.makedirs(OUT, exist_ok=True)
    made = []
    body = table_overview(rows, "累计涨跌")
    made.append(shot(page("样板间投顾组合业绩预估", asof, body),
                     os.path.join(OUT, "01_组合总览_%s" % asof.strftime("%Y%m%d"))))
    for pg in PAGES:
        sheet, title, blocks, tag = pg
        blks = fund_rows(b, asof, week0, pg)
        wanted = []
        for blk in blocks:
            head = blk.split("\u57fa\u77f3/")  # 占位，实际按已知组合名匹配
            for n in b.port:
                if blk.startswith(n) and n not in wanted:
                    wanted.append(n)
            for n in b.port:
                if ("/" + n) in blk and n not in wanted:
                    wanted.append(n)
        sub = [r for r in rows if r["name"] in wanted]
        body = ('<div class="sec">一、组合总览</div>%s'
                '<div class="sec">二、持仓基金表现</div>' % table_overview(sub, "上线以来"))
        for blk in blks:
            body += ('<table><colgroup><col style="width:100%"></colgroup>'
                     '<tr class="hi"><td class="nm">' + blk["title"] + '</td></tr></table>')
            body += table_holdings(blk["funds"])
        made.append(shot(page(title, asof, body),
                         os.path.join(OUT, "%s_%s" % (tag, asof.strftime("%Y%m%d")))))
    return made


def write_csv(rows, asof):
    p = os.path.join(OUT, "组合业绩_%s.csv" % asof.strftime("%Y%m%d"))
    with open(p, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["组合名称", "日涨跌", "本周以来", "上线以来", "净值", "上线日期"])
        for r in rows:
            w.writerow([r["name"]] + ["%.4f%%" % (x * 100) if x is not None else ""
                                      for x in (r["day"], r["week"], r["since"])]
                       + ["%.6f" % r["nav"] if r["nav"] else "", r["start"].isoformat()])
    return p


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--asof", default=None)
    a = ap.parse_args()
    b = Book()
    asof = dt.date.fromisoformat(a.asof) if a.asof else max(b.dates)
    asof = max(d for d in b.dates if d <= asof)
    rows, series, week0 = portfolio_rows(b, asof)
    print("最新交易日 %s ｜ 上周五 %s" % (asof, week0))
    for r in rows:
        print("%-7s 日%7s 周%7s 累计%8s  nav=%.6f" % (
            r["name"],
            "%.2f%%" % (r["day"] * 100) if r["day"] is not None else "-",
            "%.2f%%" % (r["week"] * 100) if r["week"] is not None else "-",
            "%.2f%%" % (r["since"] * 100) if r["since"] is not None else "-",
            r["nav"] or 0))
    if not a.check:
        files = render(b, rows, asof, week0)
        write_csv(rows, asof)
        print("saved:")
        for f in files:
            print("  " + f)
