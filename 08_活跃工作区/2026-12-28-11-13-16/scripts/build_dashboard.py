# -*- coding: utf-8 -*-
"""Build the weekly HTML dashboard (self-contained, ECharts inlined) and mirror it to site/."""
import os, json, csv, glob
from collections import defaultdict
from datetime import datetime

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
PROC = os.path.join(DATA, "processed")
OUT = os.path.join(BASE, "output")
os.makedirs(OUT, exist_ok=True)

master = json.load(open(os.path.join(DATA, "funds", "master.json"), encoding="utf-8"))
FUNDS = master["funds"]
FMAP = {f["code"]: f for f in FUNDS}
FCODES = [f["code"] for f in FUNDS]


def fl(x):
    if x in ("", None):
        return None
    try:
        return float(x)
    except Exception:
        return None


def gi(x):
    v = fl(x)
    return int(round(v)) if v is not None else None


def cls(x):
    """A-share colour convention: positive = red (up), negative = green (down)."""
    if x is None:
        return ""
    return "up" if x > 0.004 else ("down" if x < -0.004 else "")


def cn_date(d):
    return f"{d[:4]}-{d[4:6]}-{d[6:]}"


def md(d):
    return f"{int(d[4:6])}-{int(d[6:])}"


# ---------- weekly market ----------
weekly = []
for r in csv.DictReader(open(os.path.join(PROC, "weekly_market.csv"), encoding="utf-8")):
    row = {
        "week": r["week"], "idx": gi(r["idx"]), "label": r["label"], "iso": r["iso"],
        "start": r["start"], "end": r["end"], "n_days": gi(r["n_days"]), "partial": gi(r["partial"]),
        "pcf_date": r["pcf_date"], "n_funds": gi(r["n_funds"]), "adv": gi(r["adv"]), "dec": gi(r["dec"]),
    }
    for k in ("aum", "aum_prev", "aum_chg", "shares", "shares_prev", "shares_chg", "flow", "nav_effect", "ret",
              "amount", "avg_amount", "turnover", "new", "exit", "add", "cut", "buy", "sell", "net", "gross",
              "turnover_est", "est_pos"):
        row[k] = fl(r[k])
    weekly.append(row)
weekly.sort(key=lambda x: x["idx"])

_DM = ["aum_chg", "shares_chg", "flow", "nav_effect", "ret", "amount", "avg_amount", "turnover",
       "buy", "sell", "net", "new", "exit", "add", "cut", "turnover_est", "est_pos"]
for i, w in enumerate(weekly):
    p = weekly[i - 1] if i > 0 else None
    for k in _DM:
        w["d_" + k] = round(w[k] - p[k], 4) if (p and w[k] is not None and p[k] is not None) else None

# ---------- weekly per fund ----------
wf = []
for r in csv.DictReader(open(os.path.join(PROC, "weekly_fund.csv"), encoding="utf-8")):
    row = {"week": r["week"], "idx": gi(r["idx"]), "start": r["start"], "end": r["end"],
           "n_days": gi(r["n_days"]), "code": r["code"]}
    for k in ("aum", "aum_prev", "aum_chg", "shares", "shares_chg", "nav", "nav_prev", "ret", "flow", "nav_effect",
              "amount", "avg_amount", "turnover", "new", "exit", "add", "cut", "buy", "sell", "net", "gross",
              "turnover_est", "est_pos"):
        row[k] = fl(r[k])
    wf.append(row)
wf.sort(key=lambda x: (x["idx"], x["code"]))
_DF = ["aum_chg", "flow", "amount", "turnover", "buy", "sell", "net", "turnover_est"]
_lastf = {}
for r in wf:
    p = _lastf.get(r["code"])
    for k in _DF:
        r["d_" + k] = round(r[k] - p[k], 4) if (p and r[k] is not None and p[k] is not None) else None
    _lastf[r["code"]] = r

weekly_stock = json.load(open(os.path.join(PROC, "weekly_stock.json"), encoding="utf-8"))
fund_stock_week = json.load(open(os.path.join(PROC, "weekly_fund_stock.json"), encoding="utf-8"))
holdings = json.load(open(os.path.join(PROC, "holdings_latest.json"), encoding="utf-8"))

# latest daily snapshot (for size ranking chart)
fund_daily = list(csv.DictReader(open(os.path.join(PROC, "fund_daily.csv"), encoding="utf-8")))
dates_all = sorted({r["date"] for r in fund_daily})
latest_fund_date = dates_all[-1]
latest_daily = []
for r in fund_daily:
    if r["date"] == latest_fund_date:
        latest_daily.append({
            "c": r["code"], "aum": fl(r["aum"]), "aumChg": fl(r["aum_chg"]), "shares": fl(r["shares"]),
            "ret": fl(r["ret_since_list"]), "flow": fl(r["flow"]), "amt": fl(r["amount"]),
        })

_pcf_dates = [os.path.basename(p)[:-5] for p in glob.glob(os.path.join(DATA, "pcf", "*", "*.json"))]
pcf_latest = max(_pcf_dates)
latest_event = max(r["pcf_date"] for r in weekly if r.get("pcf_date"))
AS_OF_FUND = cn_date(latest_fund_date)
AS_OF_PCF = cn_date(pcf_latest)
MD_FUND = md(latest_fund_date)
MD_PCF = md(pcf_latest)

# consensus holdings (latest PCF)
agg = defaultdict(lambda: {"w": 0.0, "holders": 0, "codes": []})
for c, h in holdings.items():
    for it in h["items"]:
        if it["weight"]:
            a = agg[it["stock"]]
            a["name"] = it["name"]
            a["w"] += it["weight"]
            a["holders"] += 1
            a["codes"].append(c)
consensus = []
for s, a in agg.items():
    consensus.append({"s": s, "n": a["name"], "w": round(a["w"], 2), "holders": a["holders"], "funds": ",".join(a["codes"])})
consensus.sort(key=lambda z: -z["w"])
consensus = consensus[:25]

# ---------- payload ----------
payload = {
    "meta": {
        "asOfFund": latest_fund_date, "asOfPcf": pcf_latest, "latestEvent": latest_event,
        "generated": datetime.now().strftime("%Y-%m-%d %H:%M"), "nFunds": len(FUNDS),
        "start": dates_all[0], "end": dates_all[-1],
    },
    "funds": [{k: f[k] for k in ("code", "exchange", "short", "manager", "style", "method", "benchmark", "pm")} for f in FUNDS],
    "weeks": weekly,
    "weeklyFund": wf,
    "weeklyStock": weekly_stock,
    "fundStockWeek": fund_stock_week,
    "holdings": {},
    "consensus": consensus,
    "dailyLatest": latest_daily,
}
for c in FCODES:
    h = holdings.get(c)
    if not h:
        continue
    payload["holdings"][c] = {
        "pcfDate": h["pcf_date"], "n": h["n_stocks"], "pos": h["est_pos"], "top10": h["top10_weight"],
        "top": [{"s": it["stock"], "n": it["name"], "w": it["weight"], "q": it["qty"], "p": it["price"]} for it in h["top"]],
    }

# ---------- key weekly numbers ----------
full = [w for w in weekly if not w["partial"]]
part = next((w for w in weekly if w["partial"]), None)
latest = full[-1] if full else weekly[-1]
prev = full[-2] if len(full) >= 2 else None
payload["meta"]["latestWeek"] = latest["week"]
payload["meta"]["prevWeek"] = prev["week"] if prev else None
payload["meta"]["partialWeek"] = part["week"] if part else None

K = {"latest": latest, "prev": prev, "part": part}


def pct_chg(cur, base):
    if cur is None or base in (None, 0):
        return None
    return (cur - base) / abs(base) * 100


aum_pct = latest["aum_chg"] / latest["aum_prev"] * 100 if latest["aum_prev"] else None
shares_pct = latest["shares_chg"] / latest["shares_prev"] * 100 if latest["shares_prev"] else None
amt_pct = pct_chg(latest["amount"], prev["amount"]) if prev else None
gross_pct = pct_chg(latest["gross"], prev["gross"]) if prev else None
aum_vs_issue = (latest["aum"] / 360 - 1) * 100
shares_vs_issue = (latest["shares"] / 360 - 1) * 100

# latest week fund-level dispersion
lw_funds = [r for r in wf if r["week"] == latest["week"]]
pos_vals = [r["est_pos"] for r in lw_funds if r["est_pos"] is not None]
pos_min, pos_max = (min(pos_vals), max(pos_vals)) if pos_vals else (0, 0)
pos_avg = latest["est_pos"] or 0
n_stock_sum = sum(h["n_stocks"] for h in holdings.values())
n_stock_uniq = len(agg)


def fmt_w(w):
    return f"{w['label']}（{cn_date(w['start'])} 至 {cn_date(w['end'])}）"


def flow_word(x):
    if x > 0.005:
        return f"净流入 {x:.2f} 亿元"
    if x < -0.005:
        return f"净流出 {abs(x):.2f} 亿元"
    return "基本持平"


cum_flow = sum(x["flow"] for x in full)
flow_seq = " → ".join(f"{x['flow']:.2f}" for x in full)
streak = 0
for i in range(len(full) - 1, 0, -1):
    if full[i]["flow"] > full[i - 1]["flow"]:
        streak += 1
    else:
        break
flow_trend = (f"周度申赎净流出连续 {streak} 周收窄（{flow_seq} 亿元）" if (streak >= 2 and latest["flow"] < 0)
              else f"周度申赎净流入序列：{flow_seq} 亿元")

ws_latest = weekly_stock.get(latest["week"], [])
top_buy = [x for x in ws_latest if x["net"] > 0][:2]
top_sell = sorted(ws_latest, key=lambda z: z["net"])[:2]
to_vals = [x["turnover_est"] for x in full if x["turnover_est"] is not None]
to_word = ("为上市以来最低" if (to_vals and latest["turnover_est"] == min(to_vals))
           else ("为上市以来最高" if (to_vals and latest["turnover_est"] == max(to_vals)) else ""))


# ---------- margin rows (latest full week vs prior week) ----------
def margin_note(key, p, c, d):
    if p is None or c is None or d is None:
        return "无上周可比"
    if key == "aum_chg":
        if p < 0 and c < 0:
            return f"降幅{'收窄' if d > 0 else ('扩大' if d < 0 else '持平')} {abs(d):.2f} 亿元"
        if p < 0 <= c:
            return f"由降转增（{d:+.2f} 亿元）"
        if p >= 0 > c:
            return f"由增转降（{d:+.2f} 亿元）"
        return f"{'增量扩大' if d > 0 else '增量收窄'} {abs(d):.2f} 亿元"
    if key == "shares_chg":
        if p < 0 and c < 0:
            return f"净赎回收窄 {abs(d):.2f} 亿份" if d > 0 else f"净赎回扩大 {abs(d):.2f} 亿份"
        if p < 0 <= c:
            return f"转为净申购（{c:+.2f} 亿份）"
        if p >= 0 > c:
            return f"转为净赎回（{c:.2f} 亿份）"
        return f"{'净申购增加' if d > 0 else '净申购减少'} {abs(d):.2f} 亿份"
    if key == "flow":
        if c < 0:
            if d > 0:
                return f"净流出收窄 {d:.2f} 亿元"
            if d < 0:
                return f"净流出扩大 {abs(d):.2f} 亿元"
            return "净流出持平"
        if p < 0:
            return f"转为净流入 {c:+.2f} 亿元"
        return f"净流入{'增加' if d > 0 else '减少'} {abs(d):.2f} 亿元"
    if key == "nav_effect":
        if p >= 0 > c:
            return f"由正转负，拖累 {abs(c):.2f} 亿元"
        if p < 0 <= c:
            return f"由负转正，贡献 {c:.2f} 亿元"
        if d > 0:
            return f"净值贡献改善 {d:+.2f} 亿元"
        if d < 0:
            return f"净值贡献转弱 {d:+.2f} 亿元"
        return "基本持平"
    if key == "ret":
        return f"收益率{'回升' if d > 0 else ('回落' if d < 0 else '持平')} {abs(d):.2f} pct"
    if key in ("amount", "avg_amount"):
        pct = pct_chg(c, p)
        return f"{'放量' if pct > 0 else '缩量'} {abs(pct):.1f}%"
    if key == "turnover":
        return f"换手率{'上升' if d > 0 else ('下降' if d < 0 else '持平')} {abs(d):.2f} pct"
    if key in ("buy", "sell"):
        pct = pct_chg(c, p)
        nm = "买入" if key == "buy" else "卖出"
        return f"{nm}{'增加' if pct > 0 else '减少'} {abs(pct):.1f}%"
    if key == "net":
        if p >= 0 > c:
            return f"转为净卖出 {c:.2f} 亿元"
        if p < 0 <= c:
            return f"转为净买入 {c:+.2f} 亿元"
        if p < 0 and c < 0:
            return f"净卖出{'收窄' if d > 0 else '扩大'} {abs(d):.2f} 亿元"
        return f"净买入{'扩大' if d > 0 else '收窄'} {abs(d):.2f} 亿元"
    if key in ("new", "exit", "add", "cut"):
        return f"{'增加' if d > 0 else '减少'} {abs(d):.0f} 次"
    if key == "turnover_est":
        s = f"回落 {abs(d):.2f} pct" if d < 0 else (f"上升 {d:.2f} pct" if d > 0 else "持平")
        if c == min(to_vals):
            s += "，为上市以来最低"
        elif c == max(to_vals):
            s += "，为上市以来最高"
        return s
    if key == "est_pos":
        return "基本持平" if abs(d) < 0.1 else f"{'上升' if d > 0 else '下降'} {abs(d):.2f} pct"
    return "—"


MARGIN_DEF = [
    ("规模与资金", "周规模变化（亿元）", "aum_chg", "amt"),
    ("规模与资金", "周份额变化（亿份）", "shares_chg", "amt"),
    ("规模与资金", "周申赎净流入（亿元）", "flow", "amt"),
    ("规模与资金", "周净值贡献（亿元）", "nav_effect", "amt"),
    ("规模与资金", "周度净值收益率", "ret", "pct"),
    ("交易活跃度", "周成交额（亿元）", "amount", "amt"),
    ("交易活跃度", "周日均成交额（亿元）", "avg_amount", "amt"),
    ("交易活跃度", "周换手率", "turnover", "pct"),
    ("周度调仓", "周度估算买入（亿元）", "buy", "amt"),
    ("周度调仓", "周度估算卖出（亿元）", "sell", "amt"),
    ("周度调仓", "周度估算净买入（亿元）", "net", "amt"),
    ("周度调仓", "周度新进（个股次）", "new", "int"),
    ("周度调仓", "周度剔除（个股次）", "exit", "int"),
    ("周度调仓", "周度增持（个股次）", "add", "int"),
    ("周度调仓", "周度减持（个股次）", "cut", "int"),
    ("周度调仓", "估算单边换手率", "turnover_est", "pct"),
    ("周度调仓", "周末估算仓位", "est_pos", "pct"),
]
margin = []
for g, label, key, fmt in MARGIN_DEF:
    p = prev[key] if prev else None
    c = latest[key]
    d = round(c - p, 4) if (p is not None and c is not None) else None
    margin.append({"g": g, "label": label, "prev": p, "cur": c, "delta": d, "fmt": fmt,
                   "note": margin_note(key, p, c, d)})
payload["margin"] = margin

# ---------- narrative (auto-generated) ----------
insights = []
if prev:
    aum_word = ("降幅收窄" if (latest["aum_chg"] < 0 and (latest["d_aum_chg"] or 0) > 0)
                else ("降幅扩大" if (latest["aum_chg"] < 0 and (latest["d_aum_chg"] or 0) < 0)
                      else ("规模回升" if latest["aum_chg"] >= 0 else "规模收缩")))
    insights.append(
        f"<b>规模{aum_word}，资金流出逐周放缓。</b>第{latest['idx']}周（{cn_date(latest['start'])} 至 {cn_date(latest['end'])}）"
        f"18 只合计规模 <b>{latest['aum']:.2f} 亿元</b>，周变动 <b>{latest['aum_chg']:+.2f} 亿元（{aum_pct:+.2f}%）</b>，"
        f"较上周（{prev['aum_chg']:+.2f} 亿元）边际变化 {latest['d_aum_chg']:+.2f} 亿元；其中周内申赎{flow_word(latest['flow'])}、"
        f"净值贡献 {latest['nav_effect']:+.2f} 亿元（上周 {prev['nav_effect']:+.2f} 亿元）。{flow_trend}；"
        f"上市以来累计申赎净流出约 <b>{abs(cum_flow):.2f} 亿元</b>，仍是规模缩水主因。")
    insights.append(
        f"<b>交易活跃度{'继续回落' if amt_pct is not None and amt_pct < 0 else '有所回升'}。</b>"
        f"第{latest['idx']}周成交额 <b>{latest['amount']:.2f} 亿元</b>（日均 {latest['avg_amount']:.2f} 亿元），"
        f"较上周 {prev['amount']:.2f} 亿元{'缩量' if amt_pct < 0 else '放量'} <b>{abs(amt_pct):.1f}%</b>；"
        f"周换手率 {latest['turnover']:.2f}%（上周 {prev['turnover']:.2f}%，{latest['d_turnover']:+.2f} pct）；"
        f"较上市首周 {full[0]['amount']:.2f} 亿元、换手 {full[0]['turnover']:.2f}% 明显降温。")
    buy_pct = pct_chg(latest["buy"], prev["buy"])
    sell_pct = pct_chg(latest["sell"], prev["sell"])
    buy_txt = "、".join(f"{x['n']}（{x['net'] * 10000:+.0f} 万元）" for x in top_buy)
    sell_txt = "、".join(f"{x['n']}（{x['net'] * 10000:+.0f} 万元）" for x in top_sell)
    insights.append(
        f"<b>周度调仓强度明显回落{('，' + to_word) if to_word else ''}。</b>第{latest['idx']}周 18 只合计估算买入 "
        f"<b>{latest['buy']:.2f} 亿元</b>、卖出 <b>{latest['sell']:.2f} 亿元</b>、净买入 <b>{latest['net']:+.2f} 亿元</b>"
        f"（上周 {prev['net']:+.2f} 亿元）；双边金额 {latest['gross']:.2f} 亿元，较上周 {prev['gross']:.2f} 亿元"
        f"{'下降' if gross_pct < 0 else '上升'} {abs(gross_pct):.1f}%（买入 {buy_pct:+.1f}%、卖出 {sell_pct:+.1f}%）；"
        f"估算单边换手率 <b>{latest['turnover_est']:.2f}%</b>（上周 {prev['turnover_est']:.2f}%，{latest['d_turnover_est']:+.2f} pct）。"
        f"周内新进 {latest['new']:.0f}、剔除 {latest['exit']:.0f}、增持 {latest['add']:.0f}、减持 {latest['cut']:.0f}（个股次）。"
        + (f"个股净买入居前：{buy_txt}；净卖出居前：{sell_txt}。" if top_buy else ""))
else:
    insights.append(f"<b>首个统计周：</b>18 只合计规模 {latest['aum']:.2f} 亿元，周变动 {latest['aum_chg']:+.2f} 亿元，"
                    f"周内申赎{flow_word(latest['flow'])}、净值贡献 {latest['nav_effect']:+.2f} 亿元。")

cons_txt = "、".join(f"{x['n']}（{x['holders']} 只，权重合计 {x['w']:.1f}%）" for x in consensus[:3])
insights.append(
    f"<b>持仓结构：</b>最新 {MD_PCF} 盘前 PCF（对应 {MD_FUND} 收盘组合）显示 18 只基金 PCF 篮子合计 <b>{n_stock_sum}</b> 个持仓、去重 <b>{n_stock_uniq}</b> 只个股；"
    f"权重合计居前为 {cons_txt}。第{latest['idx']}周末各基金估算仓位区间 <b>{pos_min:.1f}%–{pos_max:.1f}%</b>，平均 {pos_avg:.1f}%。")
insights.append(
    f"<b>覆盖与口径：</b>18 只基金均具备自上市首日（2026-11-23）起的连续 PCF，{len(dates_all)} 个交易日全部覆盖；"
    f"周报区间 {cn_date(dates_all[0])} 至 {cn_date(dates_all[-1])}，共 {len(weekly)} 个自然周（{len(full)} 个完整周"
    + (f" + 第{part['idx']}周进行中" if part else "") + "）"
    + (f"；第{part['idx']}周（{md(part['start'])}，{part['n_days']} 个交易日）单列展示，不参与周环比结论。" if part else "。"))

INSIGHTS_HTML = "".join(f"<li>{x}</li>" for x in insights)
INSIGHT_HEAD = (f"本周要点（{fmt_w(latest)}，对比{prev['label'] if prev else '—'}；"
                f"规模/净值口径 {AS_OF_FUND}，持仓口径 {AS_OF_PCF} PCF）")

# ---------- hero chips ----------
chips = [
    f"规模 / 净值口径：<b>{AS_OF_FUND} 收盘</b>",
    f"周度区间：<b>{cn_date(dates_all[0])} 至 {cn_date(dates_all[-1])}</b>（{len(full)} 个完整周"
    + (f" + 第{part['idx']}周进行中" if part else "") + "）",
    f"最新完整周：<b>第{latest['idx']}周（{md(latest['start'])} 至 {md(latest['end'])}）</b>",
    f"持仓口径：<b>{AS_OF_PCF} 盘前 PCF</b>（基于 {MD_FUND} 收盘组合）",
    f"调仓覆盖：<b>18 / 18 只全样本</b>",
    f"生成时间：<b>{datetime.now().strftime('%Y-%m-%d %H:%M')}</b>",
]
HERO_CHIPS = "".join(f'<div class="chip">{c}</div>' for c in chips)


# ---------- KPI cards ----------
def dspan(x, unit="亿元", digits=2):
    if x is None:
        return '<span class="marg">周度边际：—</span>'
    return f'<span class="marg">周度边际：<b class="{cls(x)}">{x:+.{digits}f} {unit}</b></span>'


kpis = []
kpis.append(
    f'<div class="kpi"><div class="k">周末合计规模（第{latest["idx"]}周）</div>'
    f'<div class="v">{latest["aum"]:.2f}<small>亿元</small></div>'
    f'<div class="d"><span class="{cls(latest["aum_chg"])}">周变动 {latest["aum_chg"]:+.2f} 亿元（{aum_pct:+.2f}%）</span>'
    f'<span class="mut">较发行 360 亿元 {aum_vs_issue:+.1f}%</span></div>'
    f'<div class="d">{dspan(latest["d_aum_chg"])}<span class="mut">降幅收窄</span></div></div>')
kpis.append(
    f'<div class="kpi"><div class="k">周末合计份额（第{latest["idx"]}周）</div>'
    f'<div class="v">{latest["shares"]:.2f}<small>亿份</small></div>'
    f'<div class="d"><span class="{cls(latest["shares_chg"])}">周变动 {latest["shares_chg"]:+.2f} 亿份（{shares_pct:+.2f}%）</span>'
    f'<span class="mut">较发行 360 亿份 {shares_vs_issue:+.1f}%</span></div>'
    f'<div class="d">{dspan(latest["d_shares_chg"], "亿份")}<span class="mut">赎回放缓</span></div></div>')
if prev:
    kpis.append(
        f'<div class="kpi"><div class="k">周度申赎净流入（估算）</div>'
        f'<div class="v {cls(latest["flow"])}">{latest["flow"]:+.2f}<small>亿元</small></div>'
        f'<div class="d"><span class="mut">上周 {prev["flow"]:+.2f} 亿元</span>'
        f'<span class="mut">周净值贡献 <b class="{cls(latest["nav_effect"])}">{latest["nav_effect"]:+.2f}</b> 亿元</span></div>'
        f'<div class="d">{dspan(latest["d_flow"])}<span class="mut">{"净流出收窄" if latest["flow"] < 0 and (latest["d_flow"] or 0) > 0 else "边际变化"}</span></div></div>')
    kpis.append(
        f'<div class="kpi"><div class="k">周度成交额</div>'
        f'<div class="v">{latest["amount"]:.2f}<small>亿元</small></div>'
        f'<div class="d"><span>日均 {latest["avg_amount"]:.2f} 亿元 · 环比 <b class="{cls(amt_pct)}">{amt_pct:+.1f}%</b></span></div>'
        f'<div class="d"><span class="mut">周换手率 {latest["turnover"]:.2f}%</span>'
        f'<span class="mut">较上周 {latest["d_turnover"]:+.2f} pct</span></div></div>')
    kpis.append(
        f'<div class="kpi"><div class="k">周度调仓净买入（估算）</div>'
        f'<div class="v {cls(latest["net"])}">{latest["net"]:+.2f}<small>亿元</small></div>'
        f'<div class="d"><span>买入 {latest["buy"]:.2f} 亿元</span><span>卖出 {latest["sell"]:.2f} 亿元</span></div>'
        f'<div class="d">{dspan(latest["d_net"])}<span class="mut">双边 {latest["gross"]:.2f} 亿元（{gross_pct:+.1f}%）</span></div></div>')
    kpis.append(
        f'<div class="kpi"><div class="k">周度调仓广度（18 只）</div>'
        f'<div class="v">{latest["add"]:.0f}<small>笔增持</small></div>'
        f'<div class="d"><span>减持 {latest["cut"]:.0f} 笔（{latest["d_cut"]:+.0f}）</span>'
        f'<span>新进 {latest["new"]:.0f} / 剔除 {latest["exit"]:.0f}</span></div>'
        f'<div class="d">{dspan(latest["d_add"], "笔", 0)}<span class="mut">上周增持 {prev["add"]:.0f} 笔</span></div></div>')
    kpis.append(
        f'<div class="kpi"><div class="k">周度估算单边换手率</div>'
        f'<div class="v">{latest["turnover_est"]:.2f}<small>%</small></div>'
        f'<div class="d"><span class="mut">上周 {prev["turnover_est"]:.2f}%</span>'
        f'<span class="mut">双边 {latest["gross"]:.2f} 亿元</span></div>'
        f'<div class="d">{dspan(latest["d_turnover_est"], "pct")}<span class="mut">{to_word or "环比变化"}</span></div></div>')
else:
    kpis.append(
        f'<div class="kpi"><div class="k">周度申赎净流入（估算）</div><div class="v {cls(latest["flow"])}">{latest["flow"]:+.2f}<small>亿元</small></div>'
        f'<div class="d"><span class="mut">周净值贡献 {latest["nav_effect"]:+.2f} 亿元</span></div></div>')
kpis.append(
    f'<div class="kpi"><div class="k">周末估算仓位（18 只平均）</div>'
    f'<div class="v">{pos_avg:.1f}<small>% 平均</small></div>'
    f'<div class="d"><span>区间 {pos_min:.1f}%–{pos_max:.1f}%</span><span class="mut">周末各基金</span></div>'
    f'<div class="d"><span class="mut">去重 <b>{n_stock_uniq}</b> 只 / 合计 {n_stock_sum} 个持仓（{MD_PCF} PCF）</span></div></div>')
KPI_CARDS = "".join(kpis)

# ---------- ongoing week strip ----------
if part:
    ONGOING_HTML = (
        f'<div class="ongoing"><b>第{part["idx"]}周进行中</b>（{md(part["start"])}，{part["n_days"]} 个交易日，截至 {cn_date(part["end"])}）：'
        f'最新规模 <b>{part["aum"]:.2f} 亿元</b>（较第{latest["idx"]}周末 {part["aum_chg"]:+.2f}）、'
        f'份额 {part["shares"]:.2f} 亿份（{part["shares_chg"]:+.2f}）、周内申赎净流入 <b>{part["flow"]:+.2f} 亿元</b>、'
        f'成交额 {part["amount"]:.2f} 亿元、调仓净买入 <b>{part["net"]:+.2f} 亿元</b>（买入 {part["buy"]:.2f} / 卖出 {part["sell"]:.2f}）。'
        f'进行中周仅 {part["n_days"]} 个交易日，与完整周不可比，不纳入周环比结论。</div>')
else:
    ONGOING_HTML = ""

# ---------- build HTML ----------
payload_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
echarts_js = open(os.path.join(BASE, "assets", "echarts.min.js"), encoding="utf-8").read()

HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>主动ETF 规模与调仓周报 · __AS_OF_FUND__</title>
<script async src="https://cdn.jsdelivr.net/npm/@tencent-ai/workbuddy-analytics@latest/lib/analytics.global.js"></script>
<style>
:root{
  --bg:#f3f5f9; --card:#ffffff; --ink:#14213d; --ink2:#3d4a63; --muted:#6b7a90; --line:#e3e8f0;
  --navy:#16325c; --blue:#2563eb; --soft:#eef3fb; --red:#c0392b; --green:#1e8449; --amber:#b7791f;
}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--ink);font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;font-size:14px;line-height:1.6;-webkit-font-smoothing:antialiased}
a{color:var(--blue);text-decoration:none}
.wrap{max-width:1320px;margin:0 auto;padding:0 24px 64px}
/* header */
.hero{background:linear-gradient(135deg,#0f2748 0%,#173a6b 55%,#1e4b86 100%);color:#fff;padding:34px 0 30px;margin-bottom:22px}
.hero .wrap{padding-bottom:0}
.eyebrow{font-size:12px;letter-spacing:.18em;text-transform:uppercase;color:#9fc0ea;font-weight:600}
.hero h1{margin:8px 0 6px;font-size:32px;line-height:1.25;font-weight:700;letter-spacing:.5px}
.credit{display:inline-block;margin:2px 0 8px;padding:4px 14px;border-radius:999px;background:rgba(255,255,255,.16);border:1px solid rgba(255,255,255,.28);color:#fff;font-size:15px;font-weight:600;letter-spacing:.5px}
.hero .sub{color:#cfe0f5;font-size:14px;max-width:1000px}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:16px}
.chip{background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.18);border-radius:999px;padding:5px 12px;font-size:12px;color:#e6effa}
.chip b{color:#fff;font-weight:600}
.topnav{display:flex;flex-wrap:wrap;gap:6px;margin-top:18px}
.topnav a{color:#dbe8f7;font-size:13px;padding:5px 12px;border-radius:6px;background:rgba(255,255,255,.07)}
.topnav a:hover{background:rgba(255,255,255,.16)}
/* cards */
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;box-shadow:0 1px 2px rgba(16,24,40,.04);padding:20px 22px;margin-bottom:18px}
.card h2{margin:0 0 4px;font-size:18px;font-weight:700;color:var(--navy);display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.card h2 .tag{font-size:11px;font-weight:600;color:#fff;background:var(--navy);border-radius:4px;padding:1px 7px;letter-spacing:.04em}
.card .desc{color:var(--muted);font-size:12.5px;margin-bottom:14px}
.sec-title{display:flex;align-items:baseline;gap:10px;margin:30px 0 12px;flex-wrap:wrap}
.sec-title h3{margin:0;font-size:20px;color:var(--navy)}
.sec-title span{color:var(--muted);font-size:12.5px}
/* insights */
.insight{border-left:4px solid var(--blue);background:#f7faff;border-radius:10px;padding:16px 20px;margin-bottom:18px}
.insight h4{margin:0 0 8px;font-size:14px;color:var(--navy)}
.insight ol{margin:0;padding-left:20px}
.insight li{margin:6px 0;color:var(--ink2);font-size:13.5px}
.insight b{color:var(--ink)}
/* kpi grid */
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:10px}
.kpi{background:#fff;border:1px solid var(--line);border-radius:12px;padding:16px 18px;position:relative;overflow:hidden}
.kpi .k{font-size:12.5px;color:var(--muted);position:relative;z-index:1}
.kpi .v{font-size:26px;font-weight:700;color:var(--navy);line-height:1.3;margin-top:2px;position:relative;z-index:1}
.kpi .v small{font-size:13px;font-weight:600;color:var(--muted);margin-left:3px}
.kpi .d{font-size:12.5px;color:var(--ink2);margin-top:6px;display:flex;flex-wrap:wrap;gap:8px;align-items:center;position:relative;z-index:1}
.kpi .d .up{color:var(--red)} .kpi .d .down{color:var(--green)}
.kpi .marg{display:inline-block;padding:1px 8px;border-radius:999px;background:var(--soft);font-size:11.5px;font-weight:600;color:var(--navy)}
.kpi:after{content:"";position:absolute;right:-22px;top:-22px;width:70px;height:70px;border-radius:50%;background:var(--soft)}
.ongoing{background:#fff8e8;border:1px solid #f1dca8;color:#6d4c10;border-radius:10px;padding:11px 16px;font-size:13px;margin:4px 0 6px}
.ongoing b{color:#4a3206}
/* charts */
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.grid2>*,.grid3>*{min-width:0}
.grid3{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}
.chart{width:100%;height:330px}
.chart.tall{height:380px}
.note{color:var(--muted);font-size:12px;margin-top:8px}
/* tables */
.tbl-wrap{overflow:auto;border:1px solid var(--line);border-radius:10px;max-height:640px}
table{border-collapse:collapse;width:100%;font-size:13px;white-space:nowrap}
th{position:sticky;top:0;background:#f1f5fb;color:#33415c;font-weight:600;text-align:right;padding:9px 10px;border-bottom:1px solid var(--line);z-index:2;font-size:12.5px}
th:first-child,td:first-child{text-align:left}
td{padding:8px 10px;border-bottom:1px solid #eef1f6;text-align:right;color:var(--ink2)}
tr:hover td{background:#fafcff}
td.l,th.l{text-align:left}
td.c,th.c{text-align:center}
tfoot td{font-weight:700;background:#f8fafd;color:var(--ink);position:sticky;bottom:0}
tr.grp td{background:#f1f5fb!important;font-weight:700;color:var(--navy);font-size:12.5px;letter-spacing:.03em}
.up{color:var(--red)!important} .down{color:var(--green)!important} .mut{color:var(--muted)}
.pill{display:inline-block;padding:1px 8px;border-radius:999px;font-size:11.5px;font-weight:600;background:var(--soft);color:var(--navy)}
.pill.g{background:#e8f5ec;color:#1e6b3a}.pill.r{background:#fdecea;color:#a5281b}.pill.a{background:#fdf3e3;color:#8a5a12}.pill.p{background:#f1ebfa;color:#5b3a9e}
.tabs{display:flex;gap:6px;margin-bottom:12px;flex-wrap:wrap}
.tab{padding:6px 14px;border-radius:999px;border:1px solid var(--line);background:#fff;color:var(--ink2);cursor:pointer;font-size:12.5px}
.tab.active{background:var(--navy);color:#fff;border-color:var(--navy)}
select,input[type=search]{padding:6px 10px;border:1px solid var(--line);border-radius:8px;font-size:13px;color:var(--ink);background:#fff;outline:none}
select:focus,input:focus{border-color:var(--blue)}
.controls{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-bottom:12px}
.controls .sp{flex:1}
.legend-dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:5px}
.two-col{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.detail-head{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-bottom:12px}
.detail-kpis{display:flex;flex-wrap:wrap;gap:10px;margin:10px 0 14px}
.dk{background:#f7f9fd;border:1px solid var(--line);border-radius:8px;padding:8px 12px;min-width:112px}
.dk .k{font-size:11.5px;color:var(--muted)} .dk .v{font-size:17px;font-weight:700;color:var(--navy)}
.hold-list{list-style:none;margin:0;padding:0}
.hold-list li{display:flex;align-items:center;gap:8px;padding:6px 0;border-bottom:1px dashed #e6ebf2;font-size:13px}
.hold-list .bar{height:6px;border-radius:3px;background:#9db9dd;min-width:2px}
.hold-list .nm{width:86px;color:var(--ink)}
.hold-list .wt{width:52px;text-align:right;color:var(--navy);font-weight:600}
.notice{background:#fff8e8;border:1px solid #f1dca8;color:#7a5712;border-radius:8px;padding:10px 14px;font-size:12.5px;margin:8px 0}
.footer{color:var(--muted);font-size:12px;margin-top:26px;border-top:1px solid var(--line);padding-top:14px}
.footer p{margin:5px 0}
.small{font-size:12px;color:var(--muted)}
.src{font-size:11.8px;color:var(--muted);margin-top:8px}
@media(max-width:1180px){.kpis{grid-template-columns:repeat(2,1fr)}.grid3{grid-template-columns:1fr}}
@media(max-width:980px){.grid2,.two-col{grid-template-columns:1fr}.hero h1{font-size:25px}}
@media(max-width:620px){.kpis{grid-template-columns:1fr}.wrap{padding:0 14px 48px}}
</style>
</head>
<body>

<div class="hero">
  <div class="wrap">
    <div class="eyebrow">全市场主动ETF · 周度跟踪</div>
    <h1>主动ETF 规模与调仓周报</h1>
    <div class="credit">制作人：🤍</div>
    <div class="sub">覆盖境内首批全部 <b>18 只</b>主动管理型 ETF（沪市 9 只 / 深市 9 只）。以自然周（周一至周五）为统计频率，汇总规模、份额、资金流向、成交活跃度与 PCF 还原的组合调仓，并与上一周对比展示<b>周度边际变化</b>。当前主动 ETF 整体规模仍然较小、市场影响有限，周度加总有助于平滑单日申赎与调仓噪声，看清资金与调仓的真实趋势。</div>
    <div class="chips">__HERO_CHIPS__</div>
    <div class="topnav">
      <a href="#kpi">核心指标</a><a href="#trend">周度趋势</a><a href="#rebalance">周度调仓</a><a href="#margin">边际变化</a>
      <a href="#weeklytable">周报总表</a><a href="#funds">基金周表</a><a href="#stock">个股周榜</a><a href="#holdings">持仓穿透</a>
      <a href="#funddetail">单只基金</a><a href="#notes">口径与来源</a><a href="active-etf-data.xlsx" download>↓ 下载 Excel 数据</a>
    </div>
  </div>
</div>

<div class="wrap">

  <div class="insight">
    <h4>__INSIGHT_HEAD__</h4>
    <ol>__INSIGHTS__</ol>
  </div>

  <div class="kpis" id="kpi">__KPI_CARDS__</div>
  __ONGOING__

  <div class="sec-title" id="trend"><h3>一、周度趋势：规模、份额、资金与成交</h3><span>18 只主动 ETF 合计 · __START_DATE__ 至 __END_DATE__（__NWEEKS__ 个自然周，其中 __NFULLWEEKS__ 个完整周）</span></div>
  <div class="grid2">
    <div class="card"><h2>周末规模与份额</h2><div class="desc">左轴：周末合计规模（亿元，柱）；右轴：周末合计份额（亿份，线）。规模 = 份额 × 单位净值；灰色柱为进行中周。</div><div id="c_aum" class="chart"></div>
      <div class="src">数据来源：同花顺 iFinD（基金规模、份额、净值，T 日盘后）。</div></div>
    <div class="card"><h2>周度规模变动拆解：申赎 vs 净值</h2><div class="desc">周度申赎净流入 = 周内各日估算申赎净流入之和；周度净值贡献 = 周内各日净值贡献之和；两者合计为周度规模变动。</div><div id="c_flow" class="chart"></div>
      <div class="src">数据来源：同花顺 iFinD；上市首周以发行份额 20 亿份/只、面值 1.00 元为基准。</div></div>
  </div>
  <div class="grid2">
    <div class="card"><h2>周度成交额与换手率</h2><div class="desc">柱：周成交额（亿元）；实线：周日均成交额（亿元）；虚线：周换手率（%，右轴）= 周成交额 ÷ 周内日均规模。</div><div id="c_amt" class="chart"></div>
      <div class="src">数据来源：同花顺 iFinD（日成交额、日换手率）；周度换手率为估算口径。</div></div>
    <div class="card"><h2>周度资金边际变化（较上周，亿元）</h2><div class="desc">仅比较完整周：Δ周规模变动 / Δ周申赎净流入 / Δ周成交额。正值表示规模降幅收窄、资金流出改善或成交放量，负值反之。</div><div id="c_margin" class="chart"></div>
      <div class="src">注：第 1 周无上周可比，进行中周不参与周环比。</div></div>
  </div>

  <div class="card" id="weeklytable">
    <h2>周度规模与资金总表 <span class="tag">18 只合计</span></h2>
    <div class="desc">按周次倒序。金额单位：亿元；周环比 Δ = 本周 − 上周，第 1 周无环比；进行中周以 <span class="pill a">进行中</span> 标注。</div>
    <div class="tbl-wrap" style="max-height:520px"><table id="t_weeks"><thead></thead><tbody></tbody></table></div>
    <div class="note">周度规模变化 = 周末规模 − 上周末规模（首周以发行 360 亿元为基准）；周度申赎净流入为日度估算之和，与净值贡献相加等于规模变动（四舍五入可能存在 ±0.01 亿元尾差）。</div>
  </div>

  <div class="sec-title" id="rebalance"><h3>二、周度调仓汇总（PCF 还原）</h3><span>按自然周汇总日度 PCF 差异；金额按当日收盘价估算，广度为周内基金-个股对计数（个股次）</span></div>
  <div class="grid3">
    <div class="card"><h2>周度调仓估算金额</h2><div class="desc">18 只样本基金合计：估算买入 / 卖出金额（亿元，柱）与净买入（亿元，线）。</div><div id="c_rebal" class="chart"></div>
      <div class="src">数据来源：沪深交易所及基金公司官网 PCF 清单；个股收盘价来自腾讯行情。</div></div>
    <div class="card"><h2>周度调仓广度</h2><div class="desc">18 只样本基金合计：新进 / 增持 / 减持 / 剔除的个股次（周内按基金-个股对累计）。</div><div id="c_breadth" class="chart"></div>
      <div class="src">注：新进/剔除以 PCF 篮子数量从 0 变为正 / 从正变为 0 判定；数量已按申赎单位变化归一化。</div></div>
    <div class="card"><h2>周度估算单边换手率</h2><div class="desc">周内估算双边金额 ÷ 2 ÷ 周内日均规模（%）；灰色柱为进行中周。</div><div id="c_turnover" class="chart"></div>
      <div class="src">注：调仓金额为 PCF 篮子变化的估算值，不等同于真实成交。</div></div>
  </div>

  <div class="card">
    <h2>周度调仓汇总表 <span class="tag">18 只全样本</span></h2>
    <div class="desc">按周次倒序。金额单位：亿元；广度单位：个股次（周内基金-个股对累计）；净买入环比 Δ = 本周 − 上周。</div>
    <div class="tbl-wrap" style="max-height:480px"><table id="t_rebal"><thead></thead><tbody></tbody></table></div>
    <div class="note">周度调仓 = 周内各交易日（T 日由 T+1 日盘前 PCF 与 T 日 PCF 的成分数量差还原）估算金额与广度加总；估算单边换手率 = 周内估算双边金额 ÷ 2 ÷ 周内日均规模。</div>
  </div>

  <div class="card" id="stock">
    <h2><span id="stockWeekTitle">个股周度调仓榜</span> <span class="tag">估算净买入 / 净卖出</span></h2>
    <div class="desc" id="stockWeekDesc"></div>
    <div class="controls" style="margin-bottom:10px"><span class="small">查看周次</span><select id="selStockWeek"></select><span class="small" id="stockWeekHint"></span></div>
    <div class="two-col">
      <div><div class="small" style="margin-bottom:6px"><span class="legend-dot" style="background:#c0392b"></span>周内净买入居前（估算，万元）</div><div id="c_stockbuy" class="chart" style="height:300px"></div></div>
      <div><div class="small" style="margin-bottom:6px"><span class="legend-dot" style="background:#1e8449"></span>周内净卖出居前（估算，万元）</div><div id="c_stocksell" class="chart" style="height:300px"></div></div>
    </div>
    <div class="controls" style="margin-top:14px"><div class="small">完整榜单（按周内净买入额排序，前 <b id="stockN">30</b> 条）</div><div class="sp"></div><button class="tab" id="btnStockAll">展开全部</button></div>
    <div class="tbl-wrap" style="max-height:440px"><table id="t_stock"><thead></thead><tbody></tbody></table></div>
    <div class="note">周度个股调仓 = 周内各交易日个股估算买卖金额加总，增持/减持基金数为周内出现增持/减持的不同基金数；持有基金数按该周最后交易日对应的盘前 PCF 统计。</div>
  </div>

  <div class="sec-title" id="margin"><h3>三、周度边际变化：__LATEST_WEEK_LABEL__ vs __PREV_WEEK_LABEL__</h3><span>边际变化 = 本周 − 上周；仅比较完整周，进行中周不参与</span></div>
  <div class="grid2" style="grid-template-columns:minmax(0,1.35fr) minmax(0,.65fr)">
    <div class="card">
      <h2>关键指标周度对比 <span class="tag">__LATEST_WEEK_LABEL__ vs __PREV_WEEK_LABEL__</span></h2>
      <div class="desc">逐项列出规模资金、交易活跃度与调仓强度的上周值、本周值、边际变化及方向解读。</div>
      <div class="tbl-wrap" style="max-height:640px"><table id="t_margin"><thead></thead><tbody></tbody></table></div>
      <div class="note">“边际变化”列按代数值着色：红色为正、绿色为负（A 股涨红跌绿惯例）；“边际解读”结合指标方向给出收窄 / 扩大 / 回落等判断。</div>
    </div>
    <div>
      <div class="card"><h2>调仓金额边际变化（较上周）</h2><div class="desc">Δ买入 / Δ卖出 / Δ净买入（亿元），仅完整周。</div><div id="c_margin_rebal" class="chart" style="height:270px"></div></div>
      <div class="card"><h2>周度申赎净流入轨迹</h2><div class="desc">柱：周申赎净流入（亿元）；折线：周规模变动（亿元）。</div><div id="c_trendflow" class="chart" style="height:270px"></div></div>
    </div>
  </div>

  <div class="sec-title" id="funds"><h3>四、基金周度总表（18 只）</h3><span>周度口径 · 可切换周次 · 周环比 Δ = 所选周 − 上一周 · 点击表头可排序</span></div>
  <div class="card">
    <div class="controls">
      <div class="tabs" id="styleTabs"></div>
      <div class="sp"></div>
      <span class="small">周次</span><select id="selFundWeek"></select>
      <input type="search" id="q" placeholder="搜索代码 / 简称 / 管理人">
    </div>
    <div class="tbl-wrap" style="max-height:980px"><table id="t_funds"><thead></thead><tbody></tbody><tfoot></tfoot></table></div>
    <div class="note">周度规模 / 份额 / 净值为所选周最后交易日盘后值；周申赎净流入为周内日度估算之和；周收益率 = 周末净值 ÷ 上周末净值 − 1（首周以面值 1.00 为基准）；周换手率 = 周成交额 ÷ 周内日均规模；周末估算仓位取自所选周最后交易日的 PCF 篮子；前十大权重为最新 __MD_PCF__ PCF 快照。</div>
    <div class="src">数据来源：同花顺 iFinD（规模、份额、净值、收盘价、成交额）；PCF 篮子来自沪深交易所与基金公司官网。</div>
  </div>

  <div class="card">
    <h2>基金周度调仓表（18 只） <span class="tag">PCF 还原</span></h2>
    <div class="controls" style="margin-bottom:10px"><span class="small">周次</span><select id="selRebalWeek"></select><span class="small">默认最新完整周；切换可查看历史各周</span></div>
    <div class="tbl-wrap" style="max-height:760px"><table id="t_rebal_fund"><thead></thead><tbody></tbody><tfoot></tfoot></table></div>
    <div class="note">周内新进 / 剔除 / 增持 / 减持为周内个股次（基金-个股对累计）；净买入环比 Δ = 所选周净买入 − 上一周净买入；单边换手 = 周内估算双边金额 ÷ 2 ÷ 周内日均规模。右侧持仓只数 / 估算仓位为最新 __MD_PCF__ PCF 快照，便于对照当前组合结构。</div>
  </div>

  <div class="sec-title" id="holdings"><h3>五、持仓穿透：全市场共识重仓（__MD_PCF__ PCF）</h3><span>18 只基金合计，权重 = 各基金 PCF 篮子权重之和</span></div>
  <div class="card">
    <div class="grid2" style="grid-template-columns:minmax(0,1.4fr) minmax(0,.6fr)">
      <div><div class="tbl-wrap" style="max-height:560px"><table id="t_cons"><thead></thead><tbody></tbody></table></div></div>
      <div>
        <h2 style="font-size:15px;margin-bottom:8px">最新规模排行（亿元，__MD_FUND__ 收盘）</h2>
        <div id="c_rank" class="chart tall"></div>
        <div class="src">按 __AS_OF_FUND__ 规模排序；颜色代表策略风格。</div>
      </div>
    </div>
  </div>

  <div class="sec-title" id="funddetail"><h3>六、单只基金：周度调仓与持仓明细</h3><span>选择基金与周次，查看该周 PCF 还原的个股增减持汇总</span></div>
  <div class="card">
    <div class="detail-head">
      <span class="small">基金</span><select id="selFund"></select>
      <span class="small">周次</span><select id="selWeek"></select>
      <span class="small" id="detailHint"></span>
    </div>
    <div id="detailNotice" class="notice" style="display:none"></div>
    <div class="detail-kpis" id="detailKpis"></div>
    <div class="two-col" style="grid-template-columns:1.25fr .75fr">
      <div>
        <div class="small" style="margin-bottom:6px">周内调仓明细（按周内估算净额绝对值排序，展示前 40 条）</div>
        <div class="tbl-wrap" style="max-height:520px"><table id="t_fdetail"><thead></thead><tbody></tbody></table></div>
      </div>
      <div>
        <div class="small" style="margin-bottom:6px">最新前十大持仓（__MD_PCF__ PCF，按估算权重）</div>
        <ul class="hold-list" id="holdList"></ul>
        <div id="c_fundbar" class="chart" style="height:230px;margin-top:10px"></div>
      </div>
    </div>
  </div>

  <div class="card" id="notes">
    <h2>口径、方法与数据来源</h2>
    <div class="desc">本页所有指标均为周度口径，可按以下定义复现；周度与日度明细文件同时保存在项目 data/processed 目录。</div>
    <ol style="margin:0;padding-left:20px;color:var(--ink2);font-size:13px">
      <li><b>样本范围：</b>2026 年 10 月获批、11 月 23 日上市的首批 18 只主动管理型 ETF（上交所 9 只：581000/581010/581020/581030/581050/581060/581070/581080/581090；深交所 9 只：158900/158901/158902/158903/158905/158906/158907/158908/158909）。截至 __AS_OF_FUND__ 未检索到第二批获批信息。</li>
      <li><b>周度划分：</b>按自然周（周一至周五）聚合；首个周度区间为 2026-11-23（上市首日）至 11-27；最新完整周为__LATEST_WEEK_LABEL__（__LATEST_RANGE__）；__PARTIAL_NOTE__。</li>
      <li><b>周度规模与资金口径：</b>单位净值、份额、规模、收盘价、成交额、换手率取自同花顺 iFinD 日频数据；规模 = 份额 × 单位净值。周度规模变化 = 周末规模 − 上周末规模（首周以发行 360 亿元/360 亿份为基准）；周度申赎净流入（估算）= 周内各交易日估算申赎净流入之和，其中日度申赎净流入 =（当日份额 − 前日份额）× 前日单位净值，上市首日以发行份额 20 亿份、面值 1.00 元作为前值；周度净值贡献 = 周内各日净值贡献之和；周度净值收益率 = 按周末份额加权的单位净值周涨幅；周度成交额 = 周内日成交额之和；周日均成交额 = 周成交额 ÷ 交易日数；周换手率 = 周成交额 ÷ 周内日均规模。</li>
      <li><b>PCF 调仓口径：</b>主动 ETF 每交易日开市前披露 PCF（申购赎回清单），其组合成份对应<b>上一交易日收盘</b>持仓。日度调仓以相邻两期 PCF（T+1 日 vs T 日）成份股数量差还原，对应交易日 T；数量按申赎单位变化归一化（如 158901、158908 曾调整最小申赎单位）。估算金额 = 数量变化（折算至当日总份额）× 当日收盘价。<b>周度调仓</b>为周内各交易日估算金额、广度与换手率的加总：周度新进/剔除/增持/减持为周内基金-个股对计数（个股次，同一基金跨日多次调仓可能重复计入）；周度估算单边换手率 = 周内估算双边金额 ÷ 2 ÷ 周内日均规模；周度个股榜与单只基金明细按周内各日金额加总、以期初与期末数量净变动归类（周内双向调仓按净变动归为增持/减持/双向）。</li>
      <li><b>持仓口径：</b>最新持仓为 __AS_OF_PCF__ 盘前 PCF（对应 __MD_FUND__ 收盘组合）；估算仓位 = Σ(成份股数量 × __MD_FUND__ 收盘价) ÷ 最小申赎单位净值。PCF 为申赎篮子，可能与基金全部真实持仓存在差异；成份股数量为 0 的“必须现金替代”项不计入持仓只数。</li>
      <li><b>数据来源：</b>同花顺 iFinD（规模/份额/净值/行情，T 日盘后）；上交所 ETF 申购赎回清单（__MD_PCF__ 最新）；摩根基金、汇添富基金、华安基金、华夏基金、易方达基金、平安基金、华泰柏瑞基金、永赢基金、招商基金官网 PCF 历史查询；深交所申购赎回清单（reportdocs.static.szse.cn）；腾讯行情（个股日线收盘价）；基金合同/公司公告（基准、费率、基金经理）。</li>
      <li><b>已知限制：</b>① 18 只基金均已取得自上市首日（2026-11-23）起的连续 PCF，覆盖全部 __NTRADING__ 个交易日与 __NALLWEEKS__ 个自然周，无历史缺口；② 周度加总平滑单日噪声，但会掩盖周内节奏，且进行中周与完整周不可比；③ 调仓金额为基于 PCF 篮子数量与收盘价的估算，不含盘中交易、现金替代与费用，不能等同于真实成交；④ PCF 差异也可能来自申赎篮子优化、现金替代设置或成份股调整，需结合公告判断；⑤ 规模、份额为日频盘后披露，存在 T+1 时滞。</li>
    </ol>
  </div>

  <div class="footer">
    <p>主动ETF 规模与调仓周报 · 制作人：🤍 · 数据截至 __AS_OF_FUND__ 收盘 · 最新完整周 __LATEST_WEEK_LABEL__（__LATEST_RANGE__） · 持仓口径 __AS_OF_PCF__ 盘前 PCF</p>
    <p>本页基于公开数据与量化估算，仅供研究与信息参考，不构成任何投资建议。市场有风险，投资需谨慎。</p>
  </div>
</div>

<script>__ECHARTS__</script>
<script>
const D = __DATA__;
const RED = '#c0392b', GREEN = '#1e8449', NAVY = '#16325c', BLUE = '#2563eb', AMBER = '#b7791f', MUTED = '#8a99ad';
const STYLE_COLOR = {'均衡':'#4c7fc7','价值':'#1f4e8c','红利':'#c0392b','质量':'#7d5ba6','大盘成长':'#d98c2b'};
const FMAP = {}; D.funds.forEach(f => FMAP[f.code] = f);
const fmtD = d => d.slice(4,6) + '/' + d.slice(6,8);
const fmtDate = d => d.slice(0,4) + '-' + d.slice(4,6) + '-' + d.slice(6,8);
const nf = (x, n=2) => (x === null || x === undefined || isNaN(x)) ? '—' : Number(x).toFixed(n);
const sf = (x, n=2, unit='') => { if(x === null || x === undefined || isNaN(x)) return '—'; const s = Number(x) > 0 ? '+' : ''; return s + Number(x).toFixed(n) + unit; };
const cls = x => (x === null || x === undefined) ? 'mut' : (x > 0.004 ? 'up' : (x < -0.004 ? 'down' : 'mut'));
const pctf = x => (x === null || x === undefined) ? '—' : ((x > 0 ? '+' : '') + Number(x).toFixed(2) + '%');
const amtS = x => (x === null || x === undefined) ? '—' : (Math.abs(x) < 0.005 ? '0.00' : Number(x).toFixed(2));
const sf2 = x => (x === null || x === undefined) ? '—' : (Math.abs(x) < 0.005 ? '0.00' : (x > 0 ? '+' : '') + Number(x).toFixed(2));
const wkShort = w => w.label + (w.partial ? '（进行中）' : '');
const wkRange = w => fmtD(w.start) + '–' + fmtD(w.end);
const W = {}; D.weeks.forEach(w => W[w.week] = w);
const WF = {}; D.weeklyFund.forEach(r => { (WF[r.week] = WF[r.week] || {})[r.code] = r; });

function initChart(id, option){
  const el = document.getElementById(id); if(!el) return null;
  const ch = echarts.init(el, null, {renderer:'canvas'});
  ch.setOption(option);
  window.addEventListener('resize', () => ch.resize());
  return ch;
}
function disposeChart(id){ const el = document.getElementById(id); if(!el) return; const ch = echarts.getInstanceByDom(el); if(ch) ch.dispose(); }
const axisStyle = {axisLine:{lineStyle:{color:'#cbd5e1'}}, axisLabel:{color:'#64748b', fontSize:11}, axisTick:{show:false}, splitLine:{lineStyle:{color:'#eef2f7'}}};
const baseGrid = {left:56, right:60, top:46, bottom:40};
const wkAxisLabel = {color:'#64748b', fontSize:11, interval:0, lineHeight:14};
const weekLabels = D.weeks.map(w => w.label + (w.partial ? '\n进行中' : ''));
const fullW = D.weeks.filter(w => !w.partial);

/* ---------- Charts ---------- */
(function(){
  initChart('c_aum', {
    tooltip:{trigger:'axis', formatter: p => { const w = D.weeks[p[0].dataIndex];
      const pct = (w.aum - w.aum_chg) > 0 ? w.aum_chg / (w.aum - w.aum_chg) * 100 : null;
      return wkShort(w) + '（' + fmtDate(w.start) + ' ~ ' + fmtDate(w.end) + '，' + w.n_days + ' 个交易日）<br>' +
        '周末规模：' + nf(w.aum) + ' 亿元<br>周变动：' + sf(w.aum_chg) + ' 亿元（' + pctf(pct) + '）<br>' +
        '周末份额：' + nf(w.shares) + ' 亿份（' + sf(w.shares_chg) + '）<br>周收益率：' + pctf(w.ret); }},
    legend:{top:4, textStyle:{color:'#475569', fontSize:12}},
    grid:baseGrid,
    xAxis:{type:'category', data:weekLabels, ...axisStyle, axisLabel:wkAxisLabel},
    yAxis:[{type:'value', name:'规模（亿元）', nameTextStyle:{color:'#64748b', fontSize:11}, ...axisStyle},
           {type:'value', name:'份额（亿份）', nameTextStyle:{color:'#64748b', fontSize:11}, ...axisStyle, splitLine:{show:false}}],
    series:[
      {name:'周末规模', type:'bar', barWidth:'50%', data:D.weeks.map(w => ({value:w.aum, itemStyle:{color:w.partial ? '#d3dce9' : '#a9c3e8', borderRadius:[3,3,0,0]}})),
        label:{show:true, position:'top', fontSize:10, color:'#475569', formatter:p => Number(p.value).toFixed(1)}},
      {name:'周末份额', type:'line', yAxisIndex:1, data:D.weeks.map(w => w.shares), smooth:true, symbolSize:5, lineStyle:{color:AMBER, width:2.5}, itemStyle:{color:AMBER}}
    ]
  });

  initChart('c_flow', {
    tooltip:{trigger:'axis', formatter: p => { const w = D.weeks[p[0].dataIndex];
      return wkShort(w) + '（' + wkRange(w) + '）<br>周申赎净流入：' + sf(w.flow, 2, ' 亿元') + '<br>周净值贡献：' + sf(w.nav_effect, 2, ' 亿元') +
        '<br>周规模变动：' + sf(w.aum_chg, 2, ' 亿元') + '<br>周收益率：' + pctf(w.ret); }},
    legend:{top:4, textStyle:{color:'#475569', fontSize:12}},
    grid:baseGrid,
    xAxis:{type:'category', data:weekLabels, ...axisStyle, axisLabel:wkAxisLabel},
    yAxis:{type:'value', name:'亿元', nameTextStyle:{color:'#64748b', fontSize:11}, ...axisStyle},
    series:[
      {name:'周申赎净流入（估算）', type:'bar', stack:'x', barWidth:'46%', data:D.weeks.map(w => ({value:w.flow, itemStyle:{color:w.flow >= 0 ? RED : GREEN}}))},
      {name:'周净值贡献', type:'bar', stack:'x', data:D.weeks.map(w => ({value:w.nav_effect, itemStyle:{color:w.nav_effect >= 0 ? '#d98c2b' : '#5b8def'}}))}
    ]
  });

  initChart('c_amt', {
    tooltip:{trigger:'axis', formatter: p => { const w = D.weeks[p[0].dataIndex];
      return wkShort(w) + '（' + wkRange(w) + '）<br>周成交额：' + nf(w.amount) + ' 亿元<br>日均成交额：' + nf(w.avg_amount) + ' 亿元<br>周换手率：' + nf(w.turnover) + '%<br>成交额环比：' + sf(w.d_amount, 2, ' 亿元'); }},
    legend:{top:4, textStyle:{color:'#475569', fontSize:12}},
    grid:baseGrid,
    xAxis:{type:'category', data:weekLabels, ...axisStyle, axisLabel:wkAxisLabel},
    yAxis:[{type:'value', name:'亿元', nameTextStyle:{color:'#64748b', fontSize:11}, ...axisStyle},
           {type:'value', name:'换手率（%）', nameTextStyle:{color:'#64748b', fontSize:11}, ...axisStyle, splitLine:{show:false}}],
    series:[
      {name:'周成交额', type:'bar', barWidth:'44%', data:D.weeks.map(w => ({value:w.amount, itemStyle:{color:w.partial ? '#dbe3ee' : '#9db9dd', borderRadius:[3,3,0,0]}}))},
      {name:'周日均成交额', type:'line', data:D.weeks.map(w => w.avg_amount), smooth:true, symbolSize:5, lineStyle:{color:AMBER, width:2}, itemStyle:{color:AMBER}},
      {name:'周换手率', type:'line', yAxisIndex:1, data:D.weeks.map(w => w.turnover), smooth:true, symbolSize:5, lineStyle:{color:NAVY, width:2, type:'dashed'}, itemStyle:{color:NAVY}}
    ]
  });

  const cmpW = fullW.slice(1);
  initChart('c_margin', {
    tooltip:{trigger:'axis', formatter: p => { const w = cmpW[p[0].dataIndex]; const i = fullW.indexOf(w); const pw = fullW[i-1];
      return w.label + ' vs ' + pw.label + '<br>Δ周规模变动：' + sf(w.d_aum_chg, 2, ' 亿元') + '<br>Δ周申赎净流入：' + sf(w.d_flow, 2, ' 亿元') + '<br>Δ周成交额：' + sf(w.d_amount, 2, ' 亿元'); }},
    legend:{top:4, textStyle:{color:'#475569', fontSize:12}},
    grid:baseGrid,
    xAxis:{type:'category', data:cmpW.map(w => w.label), ...axisStyle, axisLabel:{...wkAxisLabel, color:'#64748b'}},
    yAxis:{type:'value', name:'亿元（较上周）', nameTextStyle:{color:'#64748b', fontSize:11}, ...axisStyle},
    series:[
      {name:'Δ周规模变动', type:'bar', barWidth:'24%', data:cmpW.map(w => w.d_aum_chg), itemStyle:{color:BLUE, borderRadius:[3,3,0,0]}},
      {name:'Δ周申赎净流入', type:'bar', barWidth:'24%', data:cmpW.map(w => w.d_flow), itemStyle:{color:'#d98c2b', borderRadius:[3,3,0,0]}},
      {name:'Δ周成交额', type:'bar', barWidth:'24%', data:cmpW.map(w => w.d_amount), itemStyle:{color:'#9db9dd', borderRadius:[3,3,0,0]}}
    ]
  });

  initChart('c_margin_rebal', {
    tooltip:{trigger:'axis', formatter: p => { const w = cmpW[p[0].dataIndex];
      return w.label + ' 较上周<br>Δ估算买入：' + sf(w.d_buy, 2, ' 亿元') + '<br>Δ估算卖出：' + sf(w.d_sell, 2, ' 亿元') + '<br>Δ净买入：' + sf(w.d_net, 2, ' 亿元'); }},
    legend:{top:0, textStyle:{color:'#475569', fontSize:11.5}, itemGap:8},
    grid:{left:52, right:20, top:42, bottom:26},
    xAxis:{type:'category', data:cmpW.map(w => w.label), ...axisStyle},
    yAxis:{type:'value', name:'亿元', nameTextStyle:{color:'#64748b', fontSize:11}, ...axisStyle},
    series:[
      {name:'Δ买入', type:'bar', barWidth:'22%', data:cmpW.map(w => w.d_buy), itemStyle:{color:'#c98b84'}},
      {name:'Δ卖出', type:'bar', barWidth:'22%', data:cmpW.map(w => w.d_sell), itemStyle:{color:'#7fae93'}},
      {name:'Δ净买入', type:'bar', barWidth:'22%', data:cmpW.map(w => w.d_net), itemStyle:{color:NAVY}}
    ]
  });

  initChart('c_trendflow', {
    tooltip:{trigger:'axis', formatter: p => { const w = D.weeks[p[0].dataIndex];
      return wkShort(w) + '<br>周申赎净流入：' + sf(w.flow, 2, ' 亿元') + '<br>周规模变动：' + sf(w.aum_chg, 2, ' 亿元'); }},
    legend:{top:0, textStyle:{color:'#475569', fontSize:11.5}, itemGap:8},
    grid:{left:52, right:20, top:42, bottom:26},
    xAxis:{type:'category', data:D.weeks.map(w => w.label + (w.partial ? '*' : '')), ...axisStyle},
    yAxis:{type:'value', name:'亿元', nameTextStyle:{color:'#64748b', fontSize:11}, ...axisStyle},
    series:[
      {name:'周申赎净流入', type:'bar', barWidth:'42%', data:D.weeks.map(w => ({value:w.flow, itemStyle:{color:w.flow >= 0 ? RED : GREEN}}))},
      {name:'周规模变动', type:'line', data:D.weeks.map(w => w.aum_chg), smooth:true, symbolSize:5, lineStyle:{color:NAVY, width:2}, itemStyle:{color:NAVY}}
    ]
  });

  initChart('c_rebal', {
    tooltip:{trigger:'axis', formatter: p => { const w = D.weeks[p[0].dataIndex];
      return wkShort(w) + '（' + wkRange(w) + '）<br>估算买入：' + nf(w.buy) + ' 亿元<br>估算卖出：' + nf(w.sell) + ' 亿元<br>净买入：' + sf(w.net) + ' 亿元<br>双边金额：' + nf(w.gross) + ' 亿元'; }},
    legend:{top:4, textStyle:{color:'#475569', fontSize:11.5}},
    grid:{left:50, right:18, top:46, bottom:38},
    xAxis:{type:'category', data:weekLabels, ...axisStyle, axisLabel:{...wkAxisLabel, fontSize:10.5}},
    yAxis:{type:'value', name:'亿元', nameTextStyle:{color:'#64748b', fontSize:11}, ...axisStyle},
    series:[
      {name:'估算买入', type:'bar', barWidth:'28%', data:D.weeks.map(w => w.buy), itemStyle:{color:'#e8b4ae', borderRadius:[2,2,0,0]}},
      {name:'估算卖出', type:'bar', barWidth:'28%', data:D.weeks.map(w => w.sell), itemStyle:{color:'#a9cfb6', borderRadius:[2,2,0,0]}},
      {name:'净买入', type:'line', data:D.weeks.map(w => w.net), smooth:true, symbolSize:4, lineStyle:{color:NAVY, width:2}, itemStyle:{color:NAVY}}
    ]
  });

  initChart('c_breadth', {
    tooltip:{trigger:'axis', formatter: p => { const w = D.weeks[p[0].dataIndex];
      return wkShort(w) + '（' + wkRange(w) + '）<br>新进：' + w.new + '　剔除：' + w.exit + '<br>增持：' + w.add + '　减持：' + w.cut + '（个股次）'; }},
    legend:{top:4, textStyle:{color:'#475569', fontSize:11.5}},
    grid:{left:50, right:18, top:46, bottom:38},
    xAxis:{type:'category', data:weekLabels, ...axisStyle, axisLabel:{...wkAxisLabel, fontSize:10.5}},
    yAxis:{type:'value', name:'个股次', nameTextStyle:{color:'#64748b', fontSize:11}, ...axisStyle},
    series:[
      {name:'新进', type:'bar', data:D.weeks.map(w => w.new), barWidth:'18%', itemStyle:{color:'#c0392b'}},
      {name:'增持', type:'bar', data:D.weeks.map(w => w.add), barWidth:'18%', itemStyle:{color:'#e6a23c'}},
      {name:'减持', type:'bar', data:D.weeks.map(w => w.cut), barWidth:'18%', itemStyle:{color:'#4f86c6'}},
      {name:'剔除', type:'bar', data:D.weeks.map(w => w.exit), barWidth:'18%', itemStyle:{color:'#1e8449'}}
    ]
  });

  initChart('c_turnover', {
    tooltip:{trigger:'axis', formatter: p => { const w = D.weeks[p[0].dataIndex];
      return wkShort(w) + '（' + wkRange(w) + '）<br>估算单边换手：' + nf(w.turnover_est) + '%<br>双边金额：' + nf(w.gross) + ' 亿元<br>较上周：' + (w.d_turnover_est === null ? '—' : sf(w.d_turnover_est, 2, ' pct')); }},
    grid:{left:50, right:18, top:34, bottom:38},
    xAxis:{type:'category', data:weekLabels, ...axisStyle, axisLabel:{...wkAxisLabel, fontSize:10.5}},
    yAxis:{type:'value', name:'%', nameTextStyle:{color:'#64748b', fontSize:11}, ...axisStyle},
    series:[{type:'bar', barWidth:'46%', data:D.weeks.map(w => ({value:w.turnover_est, itemStyle:{color:w.partial ? '#d3dce9' : '#7da6dc', borderRadius:[3,3,0,0]}})),
      label:{show:true, position:'top', fontSize:10, color:'#475569', formatter:p => nf(p.value,2) + '%'}}]
  });

  const fr = D.dailyLatest.slice().sort((a,b) => a.aum - b.aum);
  initChart('c_rank', {
    tooltip:{trigger:'axis', formatter: p => { const x = fr[p[0].dataIndex]; const f = FMAP[x.c]; const w = (WF[D.meta.latestWeek] || {})[x.c] || {};
      return f.short + '（' + x.c + '）<br>规模：' + nf(x.aum) + ' 亿元<br>日变动：' + sf(x.aumChg) + ' 亿元<br>第' + W[D.meta.latestWeek].idx + '周收益：' + pctf(w.ret) + '<br>策略：' + f.style + ' / ' + f.method; }},
    grid:{left:130, right:56, top:6, bottom:20},
    xAxis:{type:'value', ...axisStyle, axisLabel:{color:'#64748b', fontSize:10}},
    yAxis:{type:'category', data:fr.map(x => FMAP[x.c].short.replace('主动ETF','')), ...axisStyle, axisLabel:{color:'#33415c', fontSize:11}},
    series:[{type:'bar', data:fr.map(x => ({value:x.aum, itemStyle:{color:STYLE_COLOR[FMAP[x.c].style] || '#4c7fc7'}})), barWidth:'62%',
      label:{show:true, position:'right', color:'#33415c', fontSize:10.5, formatter:p => Number(p.value).toFixed(1)}}]
  });
})();

/* ---------- helper for building tables ---------- */
function buildTable(tbl, cols, rows, opts={}){
  const thead = tbl.querySelector('thead'), tbody = tbl.querySelector('tbody');
  thead.innerHTML = '<tr>' + cols.map(c => `<th class="${c.align||'r'}" data-key="${c.key||''}">${c.label}</th>`).join('') + '</tr>';
  tbody.innerHTML = rows.map(r => '<tr>' + cols.map(c => {
    const v = c.render ? c.render(r) : (r[c.key] ?? '—');
    return `<td class="${c.align||'r'}">${v}</td>`;
  }).join('') + '</tr>').join('');
  if(opts.sortable){
    thead.querySelectorAll('th').forEach(th => {
      const key = th.dataset.key; if(!key) return;
      th.style.cursor = 'pointer';
      th.onclick = () => { if(opts.onSort) opts.onSort(key); };
    });
  }
}

/* ---------- weekly market table ---------- */
buildTable(document.getElementById('t_weeks'), [
  {label:'周次 / 区间', align:'l', render:r => `<b>${r.label}</b> ${r.partial ? '<span class="pill a">进行中</span>' : ''}<div class="small">${fmtDate(r.start)} ~ ${fmtDate(r.end)} · ${r.n_days} 个交易日</div>`},
  {label:'周末规模(亿)', key:'aum', render:r => `<b>${nf(r.aum)}</b>`},
  {label:'周规模变化(亿)', key:'aum_chg', render:r => `<span class="${cls(r.aum_chg)}">${sf(r.aum_chg)}</span>`},
  {label:'规模变化率', key:'aum_chg', render:r => { const p = (r.aum - r.aum_chg) > 0 ? r.aum_chg / (r.aum - r.aum_chg) * 100 : null; return `<span class="${cls(p)}">${pctf(p)}</span>`; }},
  {label:'周末份额(亿份)', key:'shares', render:r => nf(r.shares)},
  {label:'周份额变化(亿份)', key:'shares_chg', render:r => `<span class="${cls(r.shares_chg)}">${sf(r.shares_chg)}</span>`},
  {label:'周申赎净流入(亿,估)', key:'flow', render:r => `<span class="${cls(r.flow)}">${sf(r.flow)}</span>`},
  {label:'净流入环比Δ', key:'d_flow', render:r => r.d_flow == null ? '—' : `<span class="${cls(r.d_flow)}">${sf(r.d_flow)}</span>`},
  {label:'周净值贡献(亿)', key:'nav_effect', render:r => `<span class="${cls(r.nav_effect)}">${sf(r.nav_effect)}</span>`},
  {label:'周收益率', key:'ret', render:r => `<span class="${cls(r.ret)}">${pctf(r.ret)}</span>`},
  {label:'周成交额(亿)', key:'amount', render:r => nf(r.amount)},
  {label:'成交额环比Δ(亿)', key:'d_amount', render:r => r.d_amount == null ? '—' : `<span class="${cls(r.d_amount)}">${sf(r.d_amount)}</span>`},
  {label:'日均成交额(亿)', key:'avg_amount', render:r => nf(r.avg_amount)},
  {label:'周换手率', key:'turnover', render:r => r.turnover == null ? '—' : nf(r.turnover) + '%'},
  {label:'换手率环比Δ', key:'d_turnover', render:r => r.d_turnover == null ? '—' : `<span class="${cls(r.d_turnover)}">${sf(r.d_turnover,2)} pct</span>`},
  {label:'上涨/下跌基金', key:'adv', render:r => `${r.adv} / ${r.dec}`}
], D.weeks.slice().reverse());

/* ---------- weekly rebalance summary table ---------- */
buildTable(document.getElementById('t_rebal'), [
  {label:'周次 / 区间', align:'l', render:r => `<b>${r.label}</b> ${r.partial ? '<span class="pill a">进行中</span>' : ''}<div class="small">${fmtDate(r.start)} ~ ${fmtDate(r.end)} · ${r.n_days} 个交易日</div>`},
  {label:'新进', key:'new', render:r => nf(r.new,0)},
  {label:'剔除', key:'exit', render:r => nf(r.exit,0)},
  {label:'增持', key:'add', render:r => nf(r.add,0)},
  {label:'减持', key:'cut', render:r => nf(r.cut,0)},
  {label:'估算买入(亿)', key:'buy', render:r => nf(r.buy)},
  {label:'估算卖出(亿)', key:'sell', render:r => nf(r.sell)},
  {label:'估算净买入(亿)', key:'net', render:r => `<span class="${cls(r.net)}">${sf(r.net)}</span>`},
  {label:'净买入环比Δ(亿)', key:'d_net', render:r => r.d_net == null ? '—' : `<span class="${cls(r.d_net)}">${sf(r.d_net)}</span>`},
  {label:'双边金额(亿)', key:'gross', render:r => nf(r.gross)},
  {label:'估算单边换手', key:'turnover_est', render:r => r.turnover_est == null ? '—' : nf(r.turnover_est) + '%'},
  {label:'换手环比Δ', key:'d_turnover_est', render:r => r.d_turnover_est == null ? '—' : `<span class="${cls(r.d_turnover_est)}">${sf(r.d_turnover_est,2)} pct</span>`},
  {label:'周末估算仓位', key:'est_pos', render:r => r.est_pos == null ? '—' : nf(r.est_pos,1) + '%'},
  {label:'覆盖基金', key:'n_funds', render:r => `${r.n_funds} 只`}
], D.weeks.slice().reverse());

/* ---------- stock weekly leaderboard ---------- */
const selStockWeek = document.getElementById('selStockWeek');
selStockWeek.innerHTML = D.weeks.slice().reverse().map(w => `<option value="${w.week}">${w.label}（${wkRange(w)}）${w.partial ? ' 进行中' : ''}</option>`).join('');
selStockWeek.value = D.meta.latestWeek;
let stAll = [], stExpanded = false;
function mkStockBar(id, arr, color){
  disposeChart(id);
  if(!arr.length){ const el = document.getElementById(id); if(el) el.innerHTML = '<div class="small mut" style="padding-top:110px;text-align:center">暂无数据</div>'; return; }
  initChart(id, {
    tooltip:{trigger:'axis', formatter: p => { const x = arr[p[0].dataIndex]; return x.n + '（' + x.s + '）<br>周内净买入：' + sf(x.net*10000,0,' 万元') + '<br>增持基金：' + x.nAdd + ' 只，减持基金：' + x.nCut + ' 只'; }},
    grid:{left:74, right:56, top:8, bottom:22},
    xAxis:{type:'value', ...axisStyle, axisLabel:{color:'#64748b', fontSize:10, formatter: v => Math.abs(v).toFixed(0)}},
    yAxis:{type:'category', data:arr.map(x => x.n), ...axisStyle, axisLabel:{color:'#33415c', fontSize:11.5}},
    series:[{type:'bar', data:arr.map(x => +(x.net*10000).toFixed(0)), barWidth:'56%', itemStyle:{color:color, borderRadius:3},
      label:{show:true, position:'right', color:'#475569', fontSize:10.5, formatter: p => (p.value > 0 ? '+' : '') + p.value}}]
  });
}
function renderStockTable(){
  const rows = stExpanded ? stAll.slice() : stAll.slice(0, 30);
  buildTable(document.getElementById('t_stock'), [
    {label:'股票', key:'n', align:'l', render:r => `${r.n} <span class="mut small">${r.s}</span>`},
    {label:'周内净买入(万元)', key:'net', render:r => `<span class="${cls(r.net)}">${sf(r.net*10000,0)}</span>`},
    {label:'买入(万元)', key:'buy', render:r => nf(r.buy*10000,0)},
    {label:'卖出(万元)', key:'sell', render:r => nf(r.sell*10000,0)},
    {label:'增持基金数', key:'nAdd', render:r => r.nAdd},
    {label:'减持基金数', key:'nCut', render:r => r.nCut},
    {label:'新进 / 剔除(基金数)', key:'nNew', render:r => `${r.nNew} / ${r.nExit}`},
    {label:'周末持有基金数', key:'holders', render:r => r.holders},
    {label:'权重合计变化(pct)', key:'wChg', render:r => `<span class="${cls(r.wChg)}">${sf(r.wChg,2)}</span>`},
    {label:'活跃天数', key:'days', render:r => r.days || '—'}
  ], rows);
}
function drawStockWeek(key){
  const w = W[key]; stAll = (D.weeklyStock[key] || []).slice(); stExpanded = false;
  document.getElementById('stockWeekTitle').textContent = w.label + ' 个股调仓榜';
  document.getElementById('stockWeekDesc').textContent = '按 18 只样本基金在该周的估算净买入金额排序；持有基金数按 ' + fmtDate(w.pcf_date) + ' 盘前 PCF 统计（对应 ' + fmtDate(w.end) + ' 收盘组合）。';
  document.getElementById('stockWeekHint').textContent = `${fmtDate(w.start)} ~ ${fmtDate(w.end)} · ${w.n_days} 个交易日` + (w.partial ? ' · 进行中' : '');
  const topB = stAll.filter(x => x.net > 0).slice(0, 10).reverse();
  const topS = stAll.filter(x => x.net < 0).sort((a,b) => a.net - b.net).slice(0, 10).reverse();
  mkStockBar('c_stockbuy', topB, '#c0392b');
  mkStockBar('c_stocksell', topS, '#1e8449');
  document.getElementById('btnStockAll').textContent = '展开全部';
  document.getElementById('stockN').textContent = Math.min(30, stAll.length);
  renderStockTable();
}
document.getElementById('btnStockAll').onclick = function(){ stExpanded = !stExpanded; this.textContent = stExpanded ? '收起' : '展开全部'; document.getElementById('stockN').textContent = stExpanded ? stAll.length : Math.min(30, stAll.length); renderStockTable(); };
selStockWeek.onchange = () => drawStockWeek(selStockWeek.value);
drawStockWeek(D.meta.latestWeek);

/* ---------- margin table ---------- */
(function(){
  const tbl = document.getElementById('t_margin');
  const pw = D.meta.prevWeek ? W[D.meta.prevWeek] : null, cw = W[D.meta.latestWeek];
  tbl.querySelector('thead').innerHTML = `<tr><th class="l">指标</th><th>上周（${pw ? pw.label : '—'}）</th><th>本周（${cw.label}）</th><th>边际变化</th><th class="l">边际解读</th></tr>`;
  const fv = (v, fmt) => {
    if(v === null || v === undefined) return '—';
    if(fmt === 'pct') return (v > 0 ? '+' : '') + Number(v).toFixed(2) + '%';
    if(fmt === 'int') return nf(v, 0);
    return sf(v, 2);
  };
  const fd = (v, fmt) => {
    if(v === null || v === undefined) return '—';
    if(fmt === 'pct') return sf(v, 2, ' pct');
    if(fmt === 'int') return sf(v, 0);
    return sf(v, 2);
  };
  let last = '';
  tbl.querySelector('tbody').innerHTML = D.margin.map(r => {
    const g = r.g !== last ? `<tr class="grp"><td colspan="5">${r.g}</td></tr>` : ''; last = r.g;
    return g + `<tr><td class="l">${r.label}</td><td class="mut">${fv(r.prev, r.fmt)}</td><td><b>${fv(r.cur, r.fmt)}</b></td>
      <td class="${cls(r.delta)}"><b>${fd(r.delta, r.fmt)}</b></td><td class="l mut">${r.note}</td></tr>`;
  }).join('');
})();

/* ---------- fund weekly tables ---------- */
const styleOrder = ['全部','均衡','价值','红利','质量','大盘成长'];
let curStyle = '全部', sortKey = 'aum', sortDir = -1, query = '', curWeek = D.meta.latestWeek;
const styleTabs = document.getElementById('styleTabs');
styleTabs.innerHTML = styleOrder.map(s => `<button class="tab ${s === curStyle ? 'active' : ''}" data-s="${s}">${s}</button>`).join('');
styleTabs.querySelectorAll('.tab').forEach(b => b.onclick = () => { curStyle = b.dataset.s; styleTabs.querySelectorAll('.tab').forEach(x => x.classList.toggle('active', x === b)); renderFundTable(); });
document.getElementById('q').addEventListener('input', e => { query = e.target.value.trim(); renderFundTable(); });
const selFundWeek = document.getElementById('selFundWeek');
selFundWeek.innerHTML = D.weeks.slice().reverse().map(w => `<option value="${w.week}">${w.label}（${wkRange(w)}）${w.partial ? ' 进行中' : ''}</option>`).join('');
selFundWeek.value = curWeek;
selFundWeek.onchange = () => { curWeek = selFundWeek.value; renderFundTable(); };

function fundRows(weekKey){
  const out = [];
  D.funds.forEach(f => {
    const r = (WF[weekKey] || {})[f.code]; if(!r) return;
    const h = D.holdings[f.code] || {};
    const row = Object.assign({}, r, {short:f.short, manager:f.manager, style:f.style, method:f.method, n:h.n, hpos:h.pos, top10:h.top10});
    row.aumPct = (r.aum - r.aum_chg) > 0 ? r.aum_chg / (r.aum - r.aum_chg) * 100 : null;
    out.push(row);
  });
  return out.filter(r => (curStyle === '全部' || r.style === curStyle) && (!query || (r.code + r.short + r.manager).includes(query)));
}
function renderFundTable(){
  let rows = fundRows(curWeek);
  rows.sort((a,b) => { const va = a[sortKey], vb = b[sortKey]; if(typeof va === 'string') return va.localeCompare(vb) * sortDir; return ((va ?? -1e9) - (vb ?? -1e9)) * sortDir; });
  const cols = [
    {label:'代码', key:'code', align:'l', render:r => `<b>${r.code}</b>`},
    {label:'简称', key:'short', align:'l', render:r => `${r.short}<div class="small">${r.manager} · ${r.style}${r.method === '量化' ? ' · 量化' : ''}</div>`},
    {label:'周末规模(亿)', key:'aum', render:r => `<b>${nf(r.aum)}</b>`},
    {label:'周规模变化(亿)', key:'aum_chg', render:r => `<span class="${cls(r.aum_chg)}">${sf(r.aum_chg)}</span>`},
    {label:'规模变化率', key:'aumPct', render:r => `<span class="${cls(r.aumPct)}">${pctf(r.aumPct)}</span>`},
    {label:'周末份额(亿份)', key:'shares', render:r => nf(r.shares)},
    {label:'周份额变化(亿份)', key:'shares_chg', render:r => `<span class="${cls(r.shares_chg)}">${sf(r.shares_chg)}</span>`},
    {label:'周申赎净流入(亿,估)', key:'flow', render:r => `<span class="${cls(r.flow)}">${sf(r.flow)}</span>`},
    {label:'净流入环比Δ', key:'d_flow', render:r => r.d_flow == null ? '—' : `<span class="${cls(r.d_flow)}">${sf(r.d_flow)}</span>`},
    {label:'周净值贡献(亿)', key:'nav_effect', render:r => `<span class="${cls(r.nav_effect)}">${sf(r.nav_effect)}</span>`},
    {label:'周收益率', key:'ret', render:r => `<span class="${cls(r.ret)}">${pctf(r.ret)}</span>`},
    {label:'周成交额(亿)', key:'amount', render:r => nf(r.amount)},
    {label:'成交额环比Δ(亿)', key:'d_amount', render:r => r.d_amount == null ? '—' : `<span class="${cls(r.d_amount)}">${sf(r.d_amount)}</span>`},
    {label:'周日均成交额(亿)', key:'avg_amount', render:r => nf(r.avg_amount)},
    {label:'周换手率', key:'turnover', render:r => r.turnover == null ? '—' : nf(r.turnover) + '%'},
    {label:'换手率环比Δ', key:'d_turnover', render:r => r.d_turnover == null ? '—' : `<span class="${cls(r.d_turnover)}">${sf(r.d_turnover,2)} pct</span>`},
    {label:'周末估算仓位', key:'est_pos', render:r => r.est_pos == null ? '—' : nf(r.est_pos,1) + '%'},
    {label:'前十大权重(最新)', key:'top10', render:r => r.top10 == null ? '—' : nf(r.top10,1) + '%'}
  ];
  buildTable(document.getElementById('t_funds'), cols, rows, {sortable:true, onSort:(k) => {
    if(k === 'short' || k === 'code') { sortKey = k; sortDir = sortDir * -1; }
    else { if(sortKey === k) sortDir *= -1; else { sortKey = k; sortDir = -1; } }
    renderFundTable();
  }});
  const all = fundRows(curWeek);
  const sum = k => all.reduce((s,r) => s + (r[k] || 0), 0);
  const totAum = sum('aum'), totAumChg = sum('aum_chg'), totSh = sum('shares'), totShChg = sum('shares_chg');
  const totFlow = sum('flow'), totDFlow = sum('d_flow'), totNav = sum('nav_effect'), totAmt = sum('amount'), totDAmt = sum('d_amount'), totAvg = sum('avg_amount');
  const wp = W[curWeek];
  document.querySelector('#t_funds tfoot').innerHTML = `<tr><td>合计（${all.length} 只）</td><td class="l">—</td><td>${nf(totAum)}</td>
    <td><span class="${cls(totAumChg)}">${sf(totAumChg)}</span></td><td><span class="${cls(totAumChg)}">${pctf(totAum - totAumChg > 0 ? totAumChg/(totAum - totAumChg)*100 : null)}</span></td>
    <td>${nf(totSh)}</td><td><span class="${cls(totShChg)}">${sf(totShChg)}</span></td><td><span class="${cls(totFlow)}">${sf(totFlow)}</span></td>
    <td><span class="${cls(totDFlow)}">${sf(totDFlow)}</span></td><td><span class="${cls(totNav)}">${sf(totNav)}</span></td><td>—</td>
    <td>${nf(totAmt)}</td><td><span class="${cls(totDAmt)}">${sf(totDAmt)}</span></td><td>${nf(totAvg)}</td><td>${wp && wp.turnover != null ? nf(wp.turnover) + '%' : '—'}</td>
    <td>${wp && wp.d_turnover != null ? sf(wp.d_turnover,2) + ' pct' : '—'}</td><td>—</td><td>—</td></tr>`;
}
renderFundTable();

/* ---------- fund weekly rebalance table ---------- */
const selRebalWeek = document.getElementById('selRebalWeek');
selRebalWeek.innerHTML = D.weeks.slice().reverse().map(w => `<option value="${w.week}">${w.label}（${wkRange(w)}）${w.partial ? ' 进行中' : ''}</option>`).join('');
selRebalWeek.value = D.meta.latestWeek;
function renderRebalFundTable(weekKey){
  const rows = D.funds.map(f => ({f, h:D.holdings[f.code] || {}, r:(WF[weekKey] || {})[f.code] || null}));
  rows.sort((a,b) => ((b.r && b.r.net) || -1e9) - ((a.r && a.r.net) || -1e9));
  const thead = document.querySelector('#t_rebal_fund thead'), tbody = document.querySelector('#t_rebal_fund tbody');
  thead.innerHTML = '<tr><th class="l">基金</th><th>周内新进</th><th>剔除</th><th>增持</th><th>减持</th><th>买入(亿,估)</th><th>卖出(亿,估)</th><th>净买入(亿,估)</th><th>净买入环比Δ</th><th>单边换手</th><th>换手环比Δ</th><th>最新持仓只数</th><th>最新估算仓位</th></tr>';
  tbody.innerHTML = rows.map(x => {
    const f = x.f, h = x.h, r = x.r;
    const base = `<td class="l"><b>${f.code}</b> ${f.short}<div class="small">${f.manager} · ${f.style}</div></td>`;
    if(!r) return `<tr>${base}<td colspan="12" class="c mut">暂无调仓记录</td></tr>`;
    return `<tr>${base}<td>${nf(r.new,0)}</td><td>${nf(r.exit,0)}</td><td>${nf(r.add,0)}</td><td>${nf(r.cut,0)}</td>
      <td>${amtS(r.buy)}</td><td>${amtS(r.sell)}</td><td><span class="${cls(r.net)}">${sf2(r.net)}</span></td>
      <td>${r.d_net == null ? '—' : `<span class="${cls(r.d_net)}">${sf2(r.d_net)}</span>`}</td>
      <td>${r.turnover_est == null ? '—' : nf(r.turnover_est) + '%'}</td>
      <td>${r.d_turnover_est == null ? '—' : `<span class="${cls(r.d_turnover_est)}">${sf(r.d_turnover_est,2)} pct</span>`}</td>
      <td>${h.n ?? '—'}</td><td>${h.pos == null ? '—' : nf(h.pos,1) + '%'}</td></tr>`;
  }).join('');
  const ok = rows.filter(x => x.r);
  const s = k => ok.reduce((a,x) => a + (x.r[k] || 0), 0);
  const s2 = k => ok.reduce((a,x) => a + ((x.r[k] == null) ? 0 : x.r[k]), 0);
  document.querySelector('#t_rebal_fund tfoot').innerHTML = `<tr><td>合计（${ok.length} 只）</td><td>${nf(s('new'),0)}</td><td>${nf(s('exit'),0)}</td><td>${nf(s('add'),0)}</td><td>${nf(s('cut'),0)}</td>
    <td>${nf(s('buy'))}</td><td>${nf(s('sell'))}</td><td><span class="${cls(s('net'))}">${sf(s('net'))}</span></td><td><span class="${cls(s2('d_net'))}">${sf(s2('d_net'))}</span></td><td>—</td><td>—</td><td>—</td><td>—</td></tr>`;
}
selRebalWeek.onchange = () => renderRebalFundTable(selRebalWeek.value);
renderRebalFundTable(D.meta.latestWeek);

/* ---------- consensus table ---------- */
buildTable(document.getElementById('t_cons'), [
  {label:'#', align:'l', render:r => ''},
  {label:'股票', align:'l', render:r => `${r.n} <span class="mut small">${r.s}</span>`},
  {label:'权重合计(%)', render:r => `<b>${nf(r.w,2)}</b>`},
  {label:'持有基金数', render:r => r.holders},
  {label:'持有基金（前3）', align:'l', render:r => { const a = r.funds.split(',').map(c => FMAP[c].short.replace('主动ETF','')); return `<span class="small mut">${a.slice(0,3).join('、')}${a.length > 3 ? ' 等' + a.length + '只' : ''}</span>`; }}
], D.consensus);
document.querySelectorAll('#t_cons tbody tr').forEach((tr,i) => { tr.children[0].textContent = i + 1; });

/* ---------- fund weekly detail ---------- */
const selFund = document.getElementById('selFund'), selWeek = document.getElementById('selWeek');
selFund.innerHTML = D.funds.map(f => `<option value="${f.code}">${f.code} ${f.short}（${f.manager}）</option>`).join('');
selFund.value = '581020';
selWeek.innerHTML = D.weeks.slice().reverse().map(w => `<option value="${w.week}">${w.label}（${wkRange(w)}）${w.partial ? ' 进行中' : ''}</option>`).join('');
selWeek.value = D.meta.latestWeek;

function drawDetail(){
  const c = selFund.value, wk = selWeek.value, f = FMAP[c], w = W[wk];
  const e = (WF[wk] || {})[c] || null;
  const h = D.holdings[c] || null;
  const notice = document.getElementById('detailNotice'), kpis = document.getElementById('detailKpis');
  const rowsAll = ((D.fundStockWeek[wk] || {})[c]) || [];
  document.getElementById('detailHint').textContent = `${w.label}（${fmtDate(w.start)} ~ ${fmtDate(w.end)}，${w.n_days} 个交易日）` + (w.partial ? ' · 进行中' : '');
  if(!e){
    notice.style.display = 'block';
    notice.innerHTML = `暂无 ${f.short}（${c}）在 ${w.label} 的调仓数据。`;
    kpis.innerHTML = h ? `<div class="dk"><div class="k">最新持仓只数</div><div class="v">${h.n}</div></div><div class="dk"><div class="k">最新估算仓位</div><div class="v">${nf(h.pos,1)}%</div></div><div class="dk"><div class="k">前十大权重</div><div class="v">${nf(h.top10,1)}%</div></div>` : '';
    document.querySelector('#t_fdetail thead').innerHTML = '';
    document.querySelector('#t_fdetail tbody').innerHTML = '';
  } else {
    notice.style.display = 'none';
    kpis.innerHTML = `
      <div class="dk"><div class="k">周末估算仓位</div><div class="v">${e.est_pos == null ? '—' : nf(e.est_pos,1) + '%'}</div></div>
      <div class="dk"><div class="k">周规模变化</div><div class="v ${cls(e.aum_chg)}">${sf(e.aum_chg)} 亿</div></div>
      <div class="dk"><div class="k">周申赎净流入</div><div class="v ${cls(e.flow)}">${sf(e.flow)} 亿</div></div>
      <div class="dk"><div class="k">周收益率</div><div class="v ${cls(e.ret)}">${pctf(e.ret)}</div></div>
      <div class="dk"><div class="k">周度估算买入</div><div class="v">${nf(e.buy)} 亿</div></div>
      <div class="dk"><div class="k">周度估算卖出</div><div class="v">${nf(e.sell)} 亿</div></div>
      <div class="dk"><div class="k">周度净买入（估）</div><div class="v ${cls(e.net)}">${sf(e.net)} 亿</div></div>
      <div class="dk"><div class="k">估算单边换手</div><div class="v">${nf(e.turnover_est)}%${e.d_turnover_est == null ? '' : `<span class="small ${cls(e.d_turnover_est)}"> ${sf(e.d_turnover_est,2)}pct</span>`}</div></div>
      <div class="dk"><div class="k">周内新进 / 剔除</div><div class="v">${nf(e.new,0)} / ${nf(e.exit,0)}</div></div>
      <div class="dk"><div class="k">周内增持 / 减持</div><div class="v">${nf(e.add,0)} / ${nf(e.cut,0)}</div></div>`;
    const rows = rowsAll.slice(0, 40);
    buildTable(document.getElementById('t_fdetail'), [
      {label:'股票', align:'l', render:r => `${r.n} <span class="mut small">${r.s}</span>`},
      {label:'周内类型', align:'c', render:r => { const k = r.t === '新进' || r.t === '增持' ? 'r' : (r.t === '剔除' ? 'g' : 'a'); return `<span class="pill ${k}">${r.t}</span>`; }},
      {label:'期初数量(股)', render:r => nf(r.q0,0)},
      {label:'期末数量(股)', render:r => nf(r.q1,0)},
      {label:'数量变化(股)', render:r => `<span class="${cls(r.delta)}">${sf(r.delta,0)}</span>`},
      {label:'估算净额(万元)', render:r => r.amt == null ? '—' : `<span class="${cls(r.amt)}">${sf(r.amt*10000,0)}</span>`},
      {label:'期间买入(万元)', render:r => r.buy == null ? '—' : nf(r.buy*10000,0)},
      {label:'期间卖出(万元)', render:r => r.sell == null ? '—' : nf(r.sell*10000,0)},
      {label:'权重变化(pct)', render:r => r.wChg == null ? '—' : `<span class="${cls(r.wChg)}">${sf(r.wChg,2)}</span>`},
      {label:'变动天数', render:r => r.days || '—'}
    ], rows);
  }
  const hl = document.getElementById('holdList');
  const top = (h && h.top) ? h.top : [];
  const maxW = Math.max(...top.map(x => x.w || 0), 0.01);
  hl.innerHTML = top.length ? top.map((x,i) => `<li><span class="mut small" style="width:14px">${i+1}</span><span class="nm">${x.n}</span><span class="bar" style="width:${Math.max(2, (x.w || 0)/maxW*120)}px"></span><span class="wt">${nf(x.w,2)}%</span></li>`).join('') : '<li class="mut">暂无持仓数据</li>';
  disposeChart('c_fundbar');
  const el = document.getElementById('c_fundbar');
  const sel = rowsAll.slice(0, 8).slice().reverse();
  if(sel.length){
    const ch = echarts.init(el);
    ch.setOption({
      title:{text:'周内调仓估算净额 Top 8（万元）', left:2, top:2, textStyle:{fontSize:11.5, color:'#64748b', fontWeight:500}},
      grid:{left:68, right:42, top:30, bottom:18},
      tooltip:{trigger:'axis', formatter:p => { const x = sel[p[0].dataIndex]; return x.n + '<br>' + x.t + '：' + sf((x.amt || 0)*10000, 0, ' 万元'); }},
      xAxis:{type:'value', ...axisStyle, axisLabel:{color:'#64748b', fontSize:10}},
      yAxis:{type:'category', data:sel.map(x => x.n), ...axisStyle, axisLabel:{color:'#33415c', fontSize:10.5}},
      series:[{type:'bar', barWidth:'55%', data:sel.map(x => ({value:+((x.amt || 0)*10000).toFixed(0), itemStyle:{color:(x.amt || 0) >= 0 ? '#c0392b' : '#1e8449'}})), label:{show:true, position:'right', fontSize:9.5, color:'#475569', formatter:p => (p.value > 0 ? '+' : '') + p.value}}]
    });
    window.addEventListener('resize', () => ch.resize());
  } else { el.innerHTML = '<div class="small mut" style="padding-top:90px;text-align:center">暂无调仓明细</div>'; }
}
selFund.onchange = drawDetail; selWeek.onchange = drawDetail;
drawDetail();
</script>
</body>
</html>
"""

# ---------- placeholders ----------
LATEST_WEEK_LABEL = f"第{latest['idx']}周"
PREV_WEEK_LABEL = f"第{prev['idx']}周" if prev else "—"
LATEST_RANGE = f"{md(latest['start'])} 至 {md(latest['end'])}"
PARTIAL_NOTE = (f"{md(part['start'])} 为第{part['idx']}周首个交易日，该周作为“进行中”周单列展示，不参与周环比比较（周内后续交易日披露后自动滚动为完整周）"
                if part else "当前数据已覆盖最新完整周")
repl = {
    "__AS_OF_FUND__": AS_OF_FUND, "__AS_OF_PCF__": AS_OF_PCF, "__MD_FUND__": MD_FUND, "__MD_PCF__": MD_PCF,
    "__START_DATE__": cn_date(dates_all[0]), "__END_DATE__": cn_date(dates_all[-1]),
    "__NWEEKS__": str(len(weekly)), "__NFULLWEEKS__": str(len(full)), "__NTRADING__": str(len(dates_all)),
    "__NALLWEEKS__": str(len(weekly)), "__GEN__": datetime.now().strftime("%Y-%m-%d %H:%M"),
    "__LATEST_WEEK_LABEL__": LATEST_WEEK_LABEL, "__PREV_WEEK_LABEL__": PREV_WEEK_LABEL,
    "__LATEST_RANGE__": LATEST_RANGE, "__PARTIAL_NOTE__": PARTIAL_NOTE,
    "__HERO_CHIPS__": HERO_CHIPS, "__KPI_CARDS__": KPI_CARDS, "__ONGOING__": ONGOING_HTML,
    "__INSIGHTS__": INSIGHTS_HTML, "__INSIGHT_HEAD__": INSIGHT_HEAD,
}
html = HTML
for k, v in repl.items():
    html = html.replace(k, v)
html = html.replace("__ECHARTS__", echarts_js).replace("__DATA__", payload_json)
out_html = os.path.join(OUT, f"主动ETF规模与调仓周报_{pcf_latest}.html")
open(out_html, "w", encoding="utf-8").write(html)
site_dir = os.path.join(BASE, "site")
os.makedirs(site_dir, exist_ok=True)
open(os.path.join(site_dir, "index.html"), "w", encoding="utf-8").write(html)
print("HTML written:", out_html, len(html), "chars")
print("Site mirrored:", os.path.join(site_dir, "index.html"))
print("latest week:", latest["week"], "prev:", prev["week"] if prev else None, "partial:", part["week"] if part else None)
