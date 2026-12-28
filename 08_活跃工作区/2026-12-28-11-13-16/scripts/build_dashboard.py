# -*- coding: utf-8 -*-
"""Build the interactive HTML dashboard (self-contained, ECharts inlined) and Excel export."""
import os, json, csv, glob, shutil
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

fund_daily = list(csv.DictReader(open(os.path.join(PROC, "fund_daily.csv"), encoding="utf-8")))
market_daily = list(csv.DictReader(open(os.path.join(PROC, "market_daily.csv"), encoding="utf-8")))
fund_event = list(csv.DictReader(open(os.path.join(PROC, "rebalance_fund_daily.csv"), encoding="utf-8")))
stock_event = json.load(open(os.path.join(PROC, "stock_event.json"), encoding="utf-8"))
stock_event_csv = list(csv.DictReader(open(os.path.join(PROC, "rebalance_stock_daily.csv"), encoding="utf-8")))
holdings = json.load(open(os.path.join(PROC, "holdings_latest.json"), encoding="utf-8"))

dates = sorted({r["date"] for r in fund_daily})
latest_fund_date = dates[-1]  # 20261225
events = sorted({r["trade_date"] for r in fund_event})
latest_event = events[-1]
pcf_latest = "20261228"


def fl(x):
    return float(x) if x not in ("", None) else None


# ---------- payload ----------
payload = {
    "meta": {
        "asOfFund": latest_fund_date, "asOfPcf": pcf_latest, "latestEvent": latest_event,
        "listDate": dates[0], "generated": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "nFunds": len(FUNDS), "nCovered": len({r["code"] for r in fund_event}),
    },
    "funds": [{k: f[k] for k in ("code", "exchange", "short", "manager", "style", "method", "benchmark", "pm")} for f in FUNDS],
    "dates": dates,
    "daily": [{
        "d": r["date"], "c": r["code"], "aum": fl(r["aum"]), "aumChg": fl(r["aum_chg"]),
        "shares": fl(r["shares"]), "sharesChg": fl(r["shares_chg"]), "nav": fl(r["nav"]),
        "navChg": fl(r["nav_chg"]), "flow": fl(r["flow"]), "navEff": fl(r["nav_effect"]),
        "close": fl(r["close"]), "prem": fl(r["premium"]), "amt": fl(r["amount"]),
        "turn": fl(r["turnover"]), "ret": fl(r["ret_since_list"]),
    } for r in fund_daily],
    "market": [{
        "d": r["date"], "aum": fl(r["aum"]), "aumChg": fl(r["aum_chg"]), "shares": fl(r["shares"]),
        "sharesChg": fl(r["shares_chg"]), "flow": fl(r["flow"]), "navEff": fl(r["nav_effect"]),
        "amt": fl(r["amount"]), "avgChg": fl(r["avg_nav_chg"]), "adv": int(r["advancers"]), "dec": int(r["decliners"]),
    } for r in market_daily],
    "events": [],
    "rebalFund": defaultdict(dict),
    "fundStock": defaultdict(lambda: defaultdict(list)),
    "stockEvents": {},
}

for r in fund_event:
    payload["rebalFund"][r["trade_date"]][r["code"]] = {
        "nPrev": int(r["n_prev"]), "nCur": int(r["n_cur"]), "new": int(r["new"]), "exit": int(r["exit"]),
        "add": int(r["add"]), "cut": int(r["cut"]), "buy": fl(r["buy"]), "sell": fl(r["sell"]),
        "net": fl(r["net"]), "gross": fl(r["gross"]), "to": fl(r["turnover_est"]), "pos": fl(r["est_pos"]),
        "cu": int(float(r["cu"])),
    }

me = list(csv.DictReader(open(os.path.join(PROC, "market_event.csv"), encoding="utf-8")))
for r in me:
    payload["events"].append({
        "d": r["trade_date"], "pcf": r["pcf_date"], "n": int(r["n_funds"]), "new": int(r["new"]), "exit": int(r["exit"]),
        "add": int(r["add"]), "cut": int(r["cut"]), "buy": fl(r["buy"]), "sell": fl(r["sell"]),
        "net": fl(r["net"]), "gross": fl(r["gross"]), "pos": fl(r["avg_pos"]),
    })

# stock-level events
by_date_stock = defaultdict(list)
for x in stock_event:
    by_date_stock[x["trade_date"]].append(x)

# holders (from PCF of event's pcf_date) per stock per event
pcf_cache = {}


def load_pcf(code, d):
    key = (code, d)
    if key not in pcf_cache:
        p = os.path.join(DATA, "pcf", code, d + ".json")
        pcf_cache[key] = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None
    return pcf_cache[key]


for ev in payload["events"]:
    d, pcfd = ev["d"], ev["pcf"]
    holders = defaultdict(int)
    for c, fp in payload["rebalFund"][d].items():
        info = load_pcf(c, pcfd)
        if not info:
            continue
        for comp in info["components"]:
            if comp["qty"] > 0:
                holders[comp["code"]] += 1
    rows = []
    for x in sorted(by_date_stock.get(d, []), key=lambda z: -(z["net"] or 0)):
        rows.append({
            "s": x["stock"], "n": x["name"], "net": round(x["net"], 4), "buy": round(x["buy"], 4),
            "sell": round(x["sell"], 4), "nAdd": x["n_add"], "nCut": x["n_cut"], "nNew": x["n_new"],
            "nExit": x["n_exit"], "wChg": round(x.get("w_chg", 0), 3), "holders": holders.get(x["stock"], 0),
        })
    payload["stockEvents"][d] = rows

# fund-stock detail per event
for r in stock_event_csv:
    td, c = r["trade_date"], r["code"]
    payload["fundStock"][td][c].append({
        "s": r["stock"], "n": r["name"], "t": r["type"], "q0": int(r["qty_prev"]), "q1": int(r["qty_cur"]),
        "delta": round(float(r["delta"]), 1), "amt": fl(r["amount"]), "w0": fl(r["w_prev"]), "w1": fl(r["w_cur"]),
        "wChg": fl(r["w_chg"]),
    })
for td in payload["fundStock"]:
    for c in payload["fundStock"][td]:
        payload["fundStock"][td][c].sort(key=lambda z: -(abs(z["amt"]) if z["amt"] is not None else -1))

# holdings (latest PCF, all 18)
payload["holdings"] = {}
for c in FCODES:
    h = holdings.get(c)
    if not h:
        continue
    payload["holdings"][c] = {
        "pcfDate": h["pcf_date"], "n": h["n_stocks"], "pos": h["est_pos"], "top10": h["top10_weight"],
        "top": [{"s": it["stock"], "n": it["name"], "w": it["weight"], "q": it["qty"], "p": it["price"]} for it in h["top"]],
    }

# consensus holdings across all 18 funds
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
    consensus.append({"s": s, "n": a["name"], "w": round(a["w"], 2), "holders": a["holders"],
                      "funds": ",".join(a["codes"])})
consensus.sort(key=lambda z: -z["w"])
payload["consensus"] = consensus[:25]

# ---------- key numbers for narrative ----------
m_last = payload["market"][-1]
m_prev = payload["market"][-2]
first = payload["market"][0]
cum_flow = sum(x["flow"] for x in payload["market"])
cum_nav = sum(x["navEff"] for x in payload["market"])
ev_last = payload["events"][-1]
aum_low = min(x["aum"] for x in payload["market"])
pos_vals = [h["pos"] for h in payload["holdings"].values() if h["pos"]]
pos_avg = round(sum(pos_vals) / len(pos_vals), 1)
pos_min, pos_max = min(pos_vals), max(pos_vals)
n_stock_sum = sum(h["n"] for h in payload["holdings"].values())
last_fund_rows = [x for x in payload["daily"] if x["d"] == latest_fund_date]
best = max(last_fund_rows, key=lambda x: x["ret"]); worst = min(last_fund_rows, key=lambda x: x["ret"])
top_buy = payload["stockEvents"][latest_event][:5]
top_sell = sorted(payload["stockEvents"][latest_event], key=lambda z: z["net"])[:5]
cons3 = payload["consensus"][:3]
biggest_ev = max(payload["events"], key=lambda x: x["gross"])

K = dict(
    aum=m_last["aum"], aum_chg=m_last["aumChg"], aum_chg_pct=round(m_last["aumChg"] / m_prev["aum"] * 100, 2),
    aum_vs_list=round((m_last["aum"] / first["aum"] - 1) * 100, 1), aum_vs_issue=round((m_last["aum"] / 360 - 1) * 100, 1),
    shares=m_last["shares"], shares_chg=m_last["sharesChg"],
    shares_vs_issue=round((m_last["shares"] / 360 - 1) * 100, 1),
    flow=m_last["flow"], nav_eff=m_last["navEff"], amt=m_last["amt"],
    cum_flow=round(cum_flow, 2), cum_nav=round(cum_nav, 2),
    ev=ev_last, pos_avg=pos_avg, pos_min=pos_min, pos_max=pos_max, n_stock_sum=n_stock_sum,
    biggest=biggest_ev,
)


def fmt_date(d):
    return f"{d[:4]}-{d[4:6]}-{d[6:]}"


def md(d):
    return f"{int(d[4:6])}/{int(d[6:])}"


def sgn(x, digits=2, unit=""):
    return f"{'+' if x >= 0 else ''}{x:.{digits}f}{unit}"


# ---------- build HTML ----------
payload_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
echarts_js = open(os.path.join(BASE, "assets", "echarts.min.js"), encoding="utf-8").read()

HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>主动ETF 规模与调仓日报 · __AS_OF_FUND__</title>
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
.hero h1{margin:8px 0 8px;font-size:32px;line-height:1.25;font-weight:700;letter-spacing:.5px}
.hero .sub{color:#cfe0f5;font-size:14px;max-width:980px}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:16px}
.chip{background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.18);border-radius:999px;padding:5px 12px;font-size:12px;color:#e6effa}
.chip b{color:#fff;font-weight:600}
.topnav{display:flex;flex-wrap:wrap;gap:6px;margin-top:18px}
.topnav a{color:#dbe8f7;font-size:13px;padding:5px 12px;border-radius:6px;background:rgba(255,255,255,.07)}
.topnav a:hover{background:rgba(255,255,255,.16)}
/* cards */
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;box-shadow:0 1px 2px rgba(16,24,40,.04);padding:20px 22px;margin-bottom:18px}
.card h2{margin:0 0 4px;font-size:18px;font-weight:700;color:var(--navy);display:flex;align-items:center;gap:8px}
.card h2 .tag{font-size:11px;font-weight:600;color:#fff;background:var(--navy);border-radius:4px;padding:1px 7px;letter-spacing:.04em}
.card .desc{color:var(--muted);font-size:12.5px;margin-bottom:14px}
.sec-title{display:flex;align-items:baseline;gap:10px;margin:30px 0 12px}
.sec-title h3{margin:0;font-size:20px;color:var(--navy)}
.sec-title span{color:var(--muted);font-size:12.5px}
/* insights */
.insight{border-left:4px solid var(--blue);background:#f7faff;border-radius:10px;padding:16px 20px;margin-bottom:18px}
.insight h4{margin:0 0 8px;font-size:14px;color:var(--navy)}
.insight ol{margin:0;padding-left:20px}
.insight li{margin:6px 0;color:var(--ink2);font-size:13.5px}
.insight b{color:var(--ink)}
/* kpi grid */
.kpis{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin-bottom:6px}
.kpi{background:#fff;border:1px solid var(--line);border-radius:12px;padding:16px 18px;position:relative;overflow:hidden}
.kpi .k{font-size:12.5px;color:var(--muted)}
.kpi .v{font-size:26px;font-weight:700;color:var(--navy);line-height:1.3;margin-top:2px}
.kpi .v small{font-size:13px;font-weight:600;color:var(--muted);margin-left:3px}
.kpi .d{font-size:12.5px;color:var(--ink2);margin-top:6px;display:flex;flex-wrap:wrap;gap:10px}
.kpi .d .up{color:var(--red)} .kpi .d .down{color:var(--green)}
.kpi:after{content:"";position:absolute;right:-22px;top:-22px;width:70px;height:70px;border-radius:50%;background:var(--soft)}
/* charts */
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.grid2>*{min-width:0}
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
@media(max-width:980px){.kpis{grid-template-columns:1fr 1fr}.grid2,.two-col{grid-template-columns:1fr}.hero h1{font-size:25px}}
@media(max-width:620px){.kpis{grid-template-columns:1fr}.wrap{padding:0 14px 48px}}
</style>
</head>
<body>

<div class="hero">
  <div class="wrap">
    <div class="eyebrow">全市场主动ETF · 每日跟踪</div>
    <h1>主动ETF 规模与调仓日报</h1>
    <div class="sub">覆盖境内首批全部 <b>18 只</b>主动管理型 ETF（沪市 9 只 / 深市 9 只，截至 2026-12-28 无第二批获批产品）。每交易日更新最新规模、份额、资金流向，并以交易所/基金公司盘前披露的 PCF 申购赎回清单还原前一交易日的组合调仓。</div>
    <div class="chips">
      <div class="chip">规模 / 净值 / 行情口径：<b>__AS_OF_FUND__ 收盘</b></div>
      <div class="chip">持仓口径：<b>__AS_OF_PCF__ 盘前 PCF</b>（基于 __MD_FUND__ 收盘组合）</div>
      <div class="chip">生成时间：<b>__GEN__</b></div>
      <div class="chip">调仓覆盖：<b>16 / 18 只</b>（581060、581080 历史待补）</div>
    </div>
    <div class="topnav">
      <a href="#kpi">核心指标</a><a href="#trend">规模与资金趋势</a><a href="#rebalance">每日调仓</a>
      <a href="#sizing">最新规模总表</a><a href="#holdings">持仓穿透</a><a href="#funddetail">单只基金明细</a><a href="#notes">口径与来源</a>
    </div>
  </div>
</div>

<div class="wrap">

  <div class="insight">
    <h4>__INSIGHT_HEAD__</h4>
    <ol>__INSIGHTS__</ol>
  </div>

  <div class="kpis" id="kpi">
    <div class="kpi"><div class="k">合计规模（亿元）</div><div class="v">__AUM__<small>亿元</small></div>
      <div class="d"><span class="down">日变动 __K_AUM_CHG__ 亿元（__K_AUM_CHG_PCT__%）</span><span>较上市首日 __AUM_VS_LIST__</span></div></div>
    <div class="kpi"><div class="k">合计份额（亿份）</div><div class="v">__SHARES__<small>亿份</small></div>
      <div class="d"><span class="down">日变动 __K_SHARES_CHG__ 亿份</span><span>较发行 360 亿份 __SHARES_VS_ISSUE__</span></div></div>
    <div class="kpi"><div class="k">__MD_FUND__ 申赎净流入（估算，亿元）</div><div class="v down">__K_FLOW__<small>亿元</small></div>
      <div class="d"><span class="down">净值变动贡献 __K_NAV_EFF__ 亿元</span><span>成交额 __AMT__ 亿元</span></div></div>
    <div class="kpi"><div class="k">__MD_FUND__ 调仓净买入（估算，亿元）</div><div class="v">+__EV_NET__<small>亿元</small></div>
      <div class="d"><span>买入 __EV_BUY__ 亿元</span><span>卖出 __EV_SELL__ 亿元</span></div></div>
    <div class="kpi"><div class="k">__MD_FUND__ 调仓广度（__N_COVERED__ 只基金）</div><div class="v">__EV_ADD__<small>笔增持</small></div>
      <div class="d"><span>减持 __EV_CUT__ 笔</span><span>新进 __EV_NEW__ 只</span><span>剔除 __EV_EXIT__ 只</span></div></div>
    <div class="kpi"><div class="k">PCF 篮子估算仓位 / 持仓只数</div><div class="v">__POS_AVG__<small>% 平均</small></div>
      <div class="d"><span>区间 __POS_MIN__%–__POS_MAX__%</span><span>18 只合计持仓 __NSTOCK__ 只</span></div></div>
  </div>

  <div class="sec-title" id="trend"><h3>一、规模、份额与资金流向</h3><span>18 只主动 ETF 合计 · __START_DATE__ 至 __AS_OF_FUND__（__NDAYS__ 个交易日）</span></div>
  <div class="grid2">
    <div class="card"><h2>合计规模与份额</h2><div class="desc">左轴：合计规模（亿元，柱）；右轴：合计份额（亿份，线）。规模 = 份额 × 单位净值。</div><div id="c_aum" class="chart"></div>
      <div class="src">数据来源：同花顺 iFinD（基金规模、份额、净值，T 日盘后）。</div></div>
    <div class="card"><h2>规模日变动拆解：申赎 vs 净值</h2><div class="desc">申赎净流入 =（当日份额 − 前日份额）× 前日单位净值；净值贡献 = 当日份额 ×（当日净值 − 前日净值）；两者之和等于规模变动。</div><div id="c_flow" class="chart"></div>
      <div class="src">数据来源：同花顺 iFinD；上市首日以发行份额 20 亿份、面值 1.00 元为基准。</div></div>
  </div>

  <div class="sec-title" id="rebalance"><h3>二、每日调仓汇总（PCF 还原）</h3><span>调仓交易日 T 由 T+1 日盘前 PCF 与 T 日 PCF 的成分数量差还原；金额按当日收盘价估算</span></div>
  <div class="grid2">
    <div class="card"><h2>每日调仓估算金额</h2><div class="desc">16 只样本基金合计：估算买入 / 卖出金额（亿元，柱）与净买入（亿元，线）。</div><div id="c_rebal" class="chart"></div>
      <div class="src">数据来源：沪深交易所及基金公司官网 PCF 申购赎回清单；个股收盘价来自腾讯行情。</div></div>
    <div class="card"><h2>每日调仓广度</h2><div class="desc">16 只样本基金合计：新进 / 增持 / 减持 / 剔除的个股次（按基金-个股对计数）。</div><div id="c_breadth" class="chart"></div>
      <div class="src">注：新进/剔除以 PCF 篮子中数量从 0 变为正 / 从正变为 0 判定；数量已按申赎单位变化归一化。</div></div>
  </div>

  <div class="card">
    <h2>每日调仓汇总表 <span class="tag">16 只样本</span></h2>
    <div class="desc">按调仓交易日倒序。金额单位：亿元；申赎净流入、规模、份额覆盖 18 只基金；调仓金额与广度覆盖 16 只（不含 581060、581080）。</div>
    <div class="tbl-wrap" style="max-height:520px"><table id="t_market"><thead></thead><tbody></tbody></table></div>
    <div class="note">__NEXT_NOTE__</div>
  </div>

  <div class="card">
    <h2>__MD_FUND__ 个股调仓榜 <span class="tag">估算净买入 / 净卖出</span></h2>
    <div class="desc">按 16 只样本基金在 12-25 的净买入金额（估算）排序；持有基金数为 __MD_PCF__ PCF 中持有该股的样本基金数。</div>
    <div class="two-col">
      <div><div class="small" style="margin-bottom:6px"><span class="legend-dot" style="background:#c0392b"></span>净买入居前（估算，万元）</div><div id="c_stockbuy" class="chart" style="height:300px"></div></div>
      <div><div class="small" style="margin-bottom:6px"><span class="legend-dot" style="background:#1e8449"></span>净卖出居前（估算，万元）</div><div id="c_stocksell" class="chart" style="height:300px"></div></div>
    </div>
    <div class="controls" style="margin-top:14px"><div class="small">完整榜单（按净买入额排序，前 <b id="stockN">30</b> 条）</div><div class="sp"></div><button class="tab" id="btnStockAll">展开全部</button></div>
    <div class="tbl-wrap" style="max-height:420px"><table id="t_stock"><thead></thead><tbody></tbody></table></div>
  </div>

  <div class="sec-title" id="sizing"><h3>三、最新规模与资金总表（18 只）</h3><span>规模 / 份额 / 净值 / 行情截至 2026-12-25 收盘</span></div>
  <div class="card">
    <div class="controls">
      <div class="tabs" id="styleTabs"></div>
      <div class="sp"></div>
      <input type="search" id="q" placeholder="搜索代码 / 简称 / 管理人">
      <span class="small">点击表头可排序</span>
    </div>
    <div class="tbl-wrap" style="max-height:980px"><table id="t_funds"><thead></thead><tbody></tbody><tfoot></tfoot></table></div>
    <div class="note">日变动为相对 2026-12-24 的变动；申赎净流入为估算值（份额变动 × 前日净值）；溢折价率 = 收盘价 / 单位净值 − 1；换手率来源 iFinD。合计行中规模、份额、成交额加总，比例为合计口径。</div>
    <div class="src">数据来源：同花顺 iFinD（规模、份额、净值、收盘价、成交额、换手率）；iFinD 盘中不更新当日日频数据，故 12-28 盘前最新完整口径为 12-25 收盘。</div>
  </div>

  <div class="card">
    <h2>最新持仓与 __MD_FUND__ 调仓总表 <span class="tag">18 只持仓 / 16 只调仓</span></h2>
    <div class="desc">持仓只数、估算仓位、前十大权重来自 __AS_OF_PCF__ 盘前 PCF（18 只）；调仓笔数与估算金额为 __AS_OF_FUND__ 交易日（__N_COVERED__ 只样本，永赢/招商暂无历史基线）。</div>
    <div class="tbl-wrap" style="max-height:920px"><table id="t_rebal"><thead></thead><tbody></tbody></table></div>
    <div class="note">估算仓位 = PCF 成份股数量 × 12-25 收盘价 ÷ 最小申赎单位净值，可能因现金差额略高于 100%；调仓金额为估算值，用于刻画方向与量级，不等同于基金真实成交金额。</div>
  </div>

  <div class="sec-title" id="holdings"><h3>四、持仓穿透：全市场共识重仓（__MD_PCF__ PCF）</h3><span>18 只基金合计，权重 = 各基金 PCF 篮子权重之和</span></div>
  <div class="card">
    <div class="grid2" style="grid-template-columns:minmax(0,1.4fr) minmax(0,.6fr)">
      <div><div class="tbl-wrap" style="max-height:560px"><table id="t_cons"><thead></thead><tbody></tbody></table></div></div>
      <div>
        <h2 style="font-size:15px;margin-bottom:8px">最新规模排行（亿元）</h2>
        <div id="c_rank" class="chart tall"></div>
        <div class="src">按 2026-12-25 规模排序；颜色代表策略风格。</div>
      </div>
    </div>
  </div>

  <div class="sec-title" id="funddetail"><h3>五、单只基金：调仓与持仓明细</h3><span>选择基金与调仓交易日，查看当日 PCF 还原的个股增减持明细</span></div>
  <div class="card">
    <div class="detail-head">
      <span class="small">基金</span><select id="selFund"></select>
      <span class="small">调仓交易日</span><select id="selDate"></select>
      <span class="small" id="detailHint"></span>
    </div>
    <div id="detailNotice" class="notice" style="display:none"></div>
    <div class="detail-kpis" id="detailKpis"></div>
    <div class="two-col" style="grid-template-columns:1.25fr .75fr">
      <div>
        <div class="small" style="margin-bottom:6px">当日调仓明细（按估算金额绝对值排序，展示前 40 条）</div>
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
    <div class="desc">本页所有指标均可按以下口径复现；数据文件同时保存在项目 data/processed 目录。</div>
    <ol style="margin:0;padding-left:20px;color:var(--ink2);font-size:13px">
      <li><b>样本范围：</b>2026 年 10 月获批、11 月 23 日上市的首批 18 只主动管理型 ETF（上交所 9 只：581000/581010/581020/581030/581050/581060/581070/581080/581090；深交所 9 只：158900/158901/158902/158903/158905/158906/158907/158908/158909）。截至 2026-12-28 未检索到第二批获批信息。</li>
      <li><b>规模与资金口径：</b>单位净值、份额、规模、收盘价、成交额、换手率取自同花顺 iFinD 日频数据；规模 = 份额 × 单位净值。申赎净流入（估算）=（当日份额 − 前日份额）× 前日单位净值；净值贡献 = 当日份额 ×（当日净值 − 前日净值）。上市首日（11-23）以发行份额 20 亿份、面值 1.00 元作为前值。</li>
      <li><b>PCF 调仓口径：</b>主动 ETF 每交易日开市前披露 PCF（申购赎回清单），其组合成份对应<b>上一交易日收盘</b>持仓。日度调仓以相邻两期 PCF（T 日 vs T−1 日）成份股数量差还原，对应交易日 T−1；数量按申赎单位变化归一化（如 158901、158908 曾调整最小申赎单位）。估算金额 = 数量变化（折算至当日总份额）× 当日收盘价；权重变化 = 数量 × 收盘价 ÷（申赎单位 × 当日单位净值）。</li>
      <li><b>持仓口径：</b>最新持仓为 __AS_OF_PCF__ 盘前 PCF（对应 __MD_FUND__ 收盘组合）；估算仓位 = Σ(成份股数量 × __MD_FUND__ 收盘价) ÷ 最小申赎单位净值。PCF 为申赎篮子，可能与基金全部真实持仓存在差异；成份股数量为 0 的“必须现金替代”项不计入持仓只数。</li>
      <li><b>数据来源：</b>同花顺 iFinD（规模/份额/净值/行情，T 日盘后）；上交所 ETF 申购赎回清单（__MD_PCF__ 最新）；摩根基金、汇添富基金、华安基金、华夏基金、易方达基金、平安基金、华泰柏瑞基金官网 PCF 历史查询；深交所申购赎回清单（reportdocs.static.szse.cn）；腾讯行情（个股日线收盘价）；基金合同/公司公告（基准、费率、基金经理）。</li>
      <li><b>已知限制：</b>① 永赢（581060）、招商（581080）历史 PCF 暂未取得，仅纳入最新规模与 12-28 最新持仓，不参与历史调仓汇总（样本 16 只）；② 调仓金额为基于 PCF 篮子数量与收盘价的估算，不含盘中交易、现金替代与费用，不能等同于真实成交；③ PCF 差异也可能来自申赎篮子优化、现金替代设置或成份股调整，需结合公告判断；④ 规模、份额为日频盘后披露，存在 T+1 时滞。</li>
    </ol>
  </div>

  <div class="footer">
    <p>主动ETF 规模与调仓日报 · 数据截至 __AS_OF_FUND__ 收盘（持仓口径 __AS_OF_PCF__ 盘前 PCF）· 页面为离线自包含文件，可直接在浏览器打开。</p>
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
const cls = x => x > 0 ? 'up' : (x < 0 ? 'down' : 'mut');
const pctf = x => x === null || x === undefined ? '—' : (x > 0 ? '+' : '') + Number(x).toFixed(2) + '%';
const amtS = x => (x === null || x === undefined || Math.abs(x) < 0.005) ? '0.00' : Number(x).toFixed(2);
const sf2 = x => (x === null || x === undefined || Math.abs(x) < 0.005) ? '0.00' : (x > 0 ? '+' : '') + Number(x).toFixed(2);

function initChart(id, option){
  const el = document.getElementById(id); if(!el) return null;
  const ch = echarts.init(el, null, {renderer:'canvas'});
  ch.setOption(option);
  window.addEventListener('resize', () => ch.resize());
  return ch;
}
const axisStyle = {axisLine:{lineStyle:{color:'#cbd5e1'}}, axisLabel:{color:'#64748b', fontSize:11}, axisTick:{show:false}, splitLine:{lineStyle:{color:'#eef2f7'}}};
const baseGrid = {left:52, right:58, top:42, bottom:34};

/* ---------- Charts ---------- */
(function(){
  const labels = D.dates.map(fmtD);
  const aum = D.market.map(x=>x.aum), shares = D.market.map(x=>x.shares);
  initChart('c_aum', {
    tooltip:{trigger:'axis', valueFormatter:null, formatter: p => { const i=p[0].dataIndex; return fmtDate(D.dates[i]) + '<br>' + p.map(s=>s.marker+s.seriesName+'：'+Number(s.value).toFixed(2)+(s.seriesName.includes('规模')?' 亿元':' 亿份')).join('<br>'); }},
    legend:{top:4, textStyle:{color:'#475569', fontSize:12}},
    grid:baseGrid,
    xAxis:{type:'category', data:labels, ...axisStyle, axisLabel:{color:'#64748b', fontSize:11, interval:2}},
    yAxis:[{type:'value', name:'规模（亿元）', nameTextStyle:{color:'#64748b', fontSize:11}, ...axisStyle},
           {type:'value', name:'份额（亿份）', nameTextStyle:{color:'#64748b', fontSize:11}, ...axisStyle, splitLine:{show:false}}],
    series:[
      {name:'合计规模', type:'bar', data:aum, barWidth:'58%', itemStyle:{color:'#a9c3e8', borderRadius:[3,3,0,0]}, emphasis:{itemStyle:{color:'#7da6dc'}}},
      {name:'合计份额', type:'line', yAxisIndex:1, data:shares, smooth:true, symbolSize:5, lineStyle:{color:AMBER, width:2.5}, itemStyle:{color:AMBER}}
    ]
  });

  const flow = D.market.map(x=>({value:x.flow, itemStyle:{color:x.flow>=0?RED:GREEN}}));
  const navE = D.market.map(x=>({value:x.navEff, itemStyle:{color:x.navEff>=0?'#d98c2b':'#5b8def'}}));
  initChart('c_flow', {
    tooltip:{trigger:'axis', formatter: p => { const i=p[0].dataIndex; const m=D.market[i]; return fmtDate(m.d)+'<br>申赎净流入：'+sf(m.flow,2,' 亿元')+'<br>净值贡献：'+sf(m.navEff,2,' 亿元')+'<br>规模变动：'+sf(m.aumChg,2,' 亿元'); }},
    legend:{top:4, textStyle:{color:'#475569', fontSize:12}},
    grid:baseGrid,
    xAxis:{type:'category', data:labels, ...axisStyle, axisLabel:{color:'#64748b', fontSize:11, interval:2}},
    yAxis:{type:'value', name:'亿元', nameTextStyle:{color:'#64748b', fontSize:11}, ...axisStyle},
    series:[
      {name:'申赎净流入（估算）', type:'bar', stack:'x', data:flow, barWidth:'56%'},
      {name:'净值变动贡献', type:'bar', stack:'x', data:navE}
    ]
  });

  const evLabels = D.events.map(x=>fmtD(x.d));
  initChart('c_rebal', {
    tooltip:{trigger:'axis', formatter: p => { const i=p[0].dataIndex; const e=D.events[i]; return '调仓交易日 '+fmtDate(e.d)+'<br>买入：'+nf(e.buy)+' 亿元<br>卖出：'+nf(e.sell)+' 亿元<br>净买入：'+sf(e.net)+' 亿元<br>覆盖基金：'+e.n+' 只'; }},
    legend:{top:4, textStyle:{color:'#475569', fontSize:12}},
    grid:baseGrid,
    xAxis:{type:'category', data:evLabels, ...axisStyle, axisLabel:{color:'#64748b', fontSize:11, interval:2}},
    yAxis:[{type:'value', name:'亿元', nameTextStyle:{color:'#64748b', fontSize:11}, ...axisStyle}],
    series:[
      {name:'估算买入', type:'bar', data:D.events.map(x=>x.buy), barWidth:'30%', itemStyle:{color:'#e8b4ae', borderRadius:[2,2,0,0]}},
      {name:'估算卖出', type:'bar', data:D.events.map(x=>x.sell), barWidth:'30%', itemStyle:{color:'#a9cfb6', borderRadius:[2,2,0,0]}},
      {name:'净买入', type:'line', data:D.events.map(x=>x.net), smooth:true, symbolSize:4, lineStyle:{color:NAVY, width:2}, itemStyle:{color:NAVY}}
    ]
  });

  initChart('c_breadth', {
    tooltip:{trigger:'axis', formatter: p => { const i=p[0].dataIndex; const e=D.events[i]; return '调仓交易日 '+fmtDate(e.d)+'<br>新进：'+e.new+'　剔除：'+e.exit+'<br>增持：'+e.add+'　减持：'+e.cut; }},
    legend:{top:4, textStyle:{color:'#475569', fontSize:12}},
    grid:baseGrid,
    xAxis:{type:'category', data:evLabels, ...axisStyle, axisLabel:{color:'#64748b', fontSize:11, interval:2}},
    yAxis:{type:'value', name:'个股次', nameTextStyle:{color:'#64748b', fontSize:11}, ...axisStyle},
    series:[
      {name:'新进', type:'bar', data:D.events.map(x=>x.new), barWidth:'16%', itemStyle:{color:'#c0392b'}},
      {name:'增持', type:'bar', data:D.events.map(x=>x.add), barWidth:'16%', itemStyle:{color:'#e6a23c'}},
      {name:'减持', type:'bar', data:D.events.map(x=>x.cut), barWidth:'16%', itemStyle:{color:'#4f86c6'}},
      {name:'剔除', type:'bar', data:D.events.map(x=>x.exit), barWidth:'16%', itemStyle:{color:'#1e8449'}}
    ]
  });

  // latest stock net buy / sell top10
  const st = (D.stockEvents[D.meta.latestEvent] || []).slice();
  const topB = st.filter(x=>x.net>0).slice(0,10).reverse();
  const topS = st.filter(x=>x.net<0).sort((a,b)=>a.net-b.net).slice(0,10).reverse();
  const mkBar = (id, arr, color) => initChart(id, {
    tooltip:{trigger:'axis', formatter: p => { const x=arr[p[0].dataIndex]; return x.n+'（'+x.s+'）<br>净买入：'+sf(x.net*10000,0,' 万元')+'<br>增持基金：'+x.nAdd+' 只，减持基金：'+x.nCut+' 只'; }},
    grid:{left:74, right:56, top:8, bottom:22},
    xAxis:{type:'value', ...axisStyle, axisLabel:{color:'#64748b', fontSize:10, formatter: v=>Math.abs(v).toFixed(0)}},
    yAxis:{type:'category', data:arr.map(x=>x.n), ...axisStyle, axisLabel:{color:'#33415c', fontSize:11.5}},
    series:[{type:'bar', data:arr.map(x=>+(x.net*10000).toFixed(0)), barWidth:'56%', itemStyle:{color:color, borderRadius:3},
      label:{show:true, position:'right', color:'#475569', fontSize:10.5, formatter: p=> (p.value>0?'+':'')+p.value}}]
  });
  mkBar('c_stockbuy', topB, '#c0392b');
  mkBar('c_stocksell', topS, '#1e8449');

  // rank chart
  const lastD = D.meta.asOfFund;
  const fr = D.daily.filter(x=>x.d===lastD).sort((a,b)=>a.aum-b.aum);
  initChart('c_rank', {
    tooltip:{trigger:'axis', formatter: p => { const x=fr[p[0].dataIndex]; const f=FMAP[x.c]; return f.short+'（'+x.c+'）<br>规模：'+nf(x.aum)+' 亿元<br>日变动：'+sf(x.aumChg)+' 亿元<br>策略：'+f.style+' / '+f.method; }},
    grid:{left:150, right:58, top:6, bottom:20},
    xAxis:{type:'value', ...axisStyle, axisLabel:{color:'#64748b', fontSize:10}},
    yAxis:{type:'category', data:fr.map(x=>FMAP[x.c].short.replace('主动ETF','')), ...axisStyle, axisLabel:{color:'#33415c', fontSize:11}},
    series:[{type:'bar', data:fr.map(x=>({value:x.aum, itemStyle:{color:STYLE_COLOR[FMAP[x.c].style]||'#4c7fc7'}})), barWidth:'62%',
      label:{show:true, position:'right', color:'#33415c', fontSize:10.5, formatter:p=>Number(p.value).toFixed(1)}}]
  });
})();

/* ---------- helper for building tables ---------- */
function buildTable(tbl, cols, rows, opts={}){
  const thead = tbl.querySelector('thead'), tbody = tbl.querySelector('tbody');
  thead.innerHTML = '<tr>' + cols.map(c=>`<th class="${c.align||'r'}" data-key="${c.key||''}">${c.label}</th>`).join('') + '</tr>';
  tbody.innerHTML = rows.map(r=>'<tr>'+cols.map(c=>{
    const v = c.render ? c.render(r) : (r[c.key] ?? '—');
    return `<td class="${c.align||'r'}">${v}</td>`;
  }).join('')+'</tr>').join('');
  if(opts.sortable){
    thead.querySelectorAll('th').forEach(th=>{
      const key = th.dataset.key; if(!key) return;
      th.style.cursor='pointer';
      th.onclick = ()=>{ if(opts.onSort) opts.onSort(key); };
    });
  }
}

/* ---------- market daily table ---------- */
const mktRows = D.market.slice().reverse().map(m=>{
  const e = D.events.find(x=>x.d===m.d) || {};
  return Object.assign({}, m, e);
});
buildTable(document.getElementById('t_market'), [
  {label:'交易日', key:'d', align:'l', render:r=>fmtDate(r.d)},
  {label:'合计规模(亿)', key:'aum', render:r=>nf(r.aum)},
  {label:'规模日变(亿)', key:'aumChg', render:r=>`<span class="${cls(r.aumChg)}">${sf(r.aumChg)}</span>`},
  {label:'合计份额(亿份)', key:'shares', render:r=>nf(r.shares)},
  {label:'份额日变(亿份)', key:'sharesChg', render:r=>`<span class="${cls(r.sharesChg)}">${sf(r.sharesChg)}</span>`},
  {label:'申赎净流入(亿,估)', key:'flow', render:r=>`<span class="${cls(r.flow)}">${sf(r.flow)}</span>`},
  {label:'净值贡献(亿)', key:'navEff', render:r=>`<span class="${cls(r.navEff)}">${sf(r.navEff)}</span>`},
  {label:'成交额(亿)', key:'amt', render:r=>nf(r.amt)},
  {label:'新进', key:'new', render:r=>r.n?r.new:'—'},
  {label:'剔除', key:'exit', render:r=>r.n?r.exit:'—'},
  {label:'增持', key:'add', render:r=>r.n?r.add:'—'},
  {label:'减持', key:'cut', render:r=>r.n?r.cut:'—'},
  {label:'买入(亿,估)', key:'buy', render:r=>r.n?amtS(r.buy):'—'},
  {label:'卖出(亿,估)', key:'sell', render:r=>r.n?amtS(r.sell):'—'},
  {label:'净买入(亿,估)', key:'net', render:r=>r.n?`<span class="${cls(r.net)}">${sf2(r.net)}</span>`:'—'}
], mktRows);

/* ---------- latest stock event table ---------- */
const stAll = D.stockEvents[D.meta.latestEvent] || [];
let stExpanded = false;
function renderStockTable(){
  const rows = stExpanded ? stAll.slice() : stAll.slice(0, 30);
  buildTable(document.getElementById('t_stock'), [
    {label:'股票', key:'n', align:'l', render:r=>`${r.n} <span class="mut small">${r.s}</span>`},
    {label:'估算净买入(万元)', key:'net', render:r=>`<span class="${cls(r.net)}">${sf(r.net*10000,0)}</span>`},
    {label:'买入(万元)', key:'buy', render:r=>nf(r.buy*10000,0)},
    {label:'卖出(万元)', key:'sell', render:r=>nf(r.sell*10000,0)},
    {label:'增持基金数', key:'nAdd', render:r=>r.nAdd},
    {label:'减持基金数', key:'nCut', render:r=>r.nCut},
    {label:'新进/剔除', key:'nNew', render:r=>`${r.nNew} / ${r.nExit}`},
    {label:'持有基金数', key:'holders', render:r=>r.holders},
    {label:'权重合计变化(pct)', key:'wChg', render:r=>`<span class="${cls(r.wChg)}">${sf(r.wChg,2)}</span>`}
  ], rows);
}
renderStockTable();
document.getElementById('btnStockAll').onclick = function(){ stExpanded = !stExpanded; this.textContent = stExpanded ? '收起' : '展开全部'; document.getElementById('stockN').textContent = stExpanded ? stAll.length : Math.min(30, stAll.length); renderStockTable(); };

/* ---------- funds table ---------- */
const styleOrder = ['全部','均衡','价值','红利','质量','大盘成长'];
let curStyle = '全部', sortKey = 'aum', sortDir = -1, query = '';
const styleTabs = document.getElementById('styleTabs');
styleTabs.innerHTML = styleOrder.map(s=>`<button class="tab ${s===curStyle?'active':''}" data-s="${s}">${s}</button>`).join('');
styleTabs.querySelectorAll('.tab').forEach(b=>b.onclick = ()=>{ curStyle=b.dataset.s; styleTabs.querySelectorAll('.tab').forEach(x=>x.classList.toggle('active', x===b)); renderFundTable(); });
document.getElementById('q').addEventListener('input', e=>{ query = e.target.value.trim(); renderFundTable(); });

function latestFundRows(){
  const rows = D.daily.filter(x=>x.d===D.meta.asOfFund).map(x=>{
    const f = FMAP[x.c]; const h = D.holdings[x.c] || {};
    return Object.assign({}, x, {short:f.short, manager:f.manager, style:f.style, method:f.method, n:h.n, pos:h.pos, top10:h.top10});
  });
  return rows.filter(r=> (curStyle==='全部'||r.style===curStyle) && (!query || (r.c+r.short+r.manager).includes(query)) );
}
function renderFundTable(){
  let rows = latestFundRows();
  rows.sort((a,b)=>{ const va=a[sortKey], vb=b[sortKey]; if(typeof va==='string') return va.localeCompare(vb)*sortDir; return ((va??-1e9)-(vb??-1e9))*sortDir; });
  const cols = [
    {label:'代码', key:'c', align:'l', render:r=>`<b>${r.c}</b>`},
    {label:'简称', key:'short', align:'l', render:r=>`${r.short}<div class="small">${r.manager} · ${r.style}${r.method==='量化'?' · 量化':''}</div>`},
    {label:'最新规模(亿)', key:'aum', render:r=>`<b>${nf(r.aum)}</b>`},
    {label:'规模日变(亿)', key:'aumChg', render:r=>`<span class="${cls(r.aumChg)}">${sf(r.aumChg)}</span>`},
    {label:'规模日变(%)', key:'aumPct', render:r=>{ const p=(r.aum - r.aumChg)>0 ? r.aumChg/(r.aum-r.aumChg)*100 : null; return `<span class="${cls(p)}">${pctf(p)}</span>`; }},
    {label:'份额(亿份)', key:'shares', render:r=>nf(r.shares)},
    {label:'份额日变(亿份)', key:'sharesChg', render:r=>`<span class="${cls(r.sharesChg)}">${sf(r.sharesChg)}</span>`},
    {label:'申赎净流入(亿,估)', key:'flow', render:r=>`<span class="${cls(r.flow)}">${sf(r.flow)}</span>`},
    {label:'单位净值', key:'nav', render:r=>nf(r.nav,4)},
    {label:'净值日涨跌', key:'navChg', render:r=>`<span class="${cls(r.navChg)}">${pctf(r.navChg)}</span>`},
    {label:'收盘价', key:'close', render:r=>nf(r.close,3)},
    {label:'溢折价率', key:'prem', render:r=>`<span class="${cls(r.prem)}">${pctf(r.prem)}</span>`},
    {label:'成交额(亿)', key:'amt', render:r=>nf(r.amt)},
    {label:'换手率', key:'turn', render:r=>r.turn==null?'—':nf(r.turn,2)+'%'},
    {label:'上市以来净值', key:'ret', render:r=>`<span class="${cls(r.ret)}">${pctf(r.ret)}</span>`}
  ];
  buildTable(document.getElementById('t_funds'), cols, rows, {sortable:true, onSort:(k)=>{
    if(k==='short'||k==='c') { sortKey = k; sortDir = sortDir*-1; }
    else { if(sortKey===k) sortDir*=-1; else { sortKey=k; sortDir=-1; } }
    if(k==='aumPct') sortKey='aumChg';
    renderFundTable();
  }});
  // footer totals
  const all = latestFundRows();
  const totAum = all.reduce((s,r)=>s+r.aum,0), totAumChg = all.reduce((s,r)=>s+r.aumChg,0);
  const totSh = all.reduce((s,r)=>s+r.shares,0), totShChg = all.reduce((s,r)=>s+r.sharesChg,0);
  const totFlow = all.reduce((s,r)=>s+r.flow,0), totAmt = all.reduce((s,r)=>s+(r.amt||0),0);
  const tfoot = document.querySelector('#t_funds tfoot');
  tfoot.innerHTML = `<tr><td>合计（${all.length} 只）</td><td class="l">—</td><td>${nf(totAum)}</td><td><span class="${cls(totAumChg)}">${sf(totAumChg)}</span></td><td><span class="${cls(totAumChg)}">${pctf(totAumChg/(totAum-totAumChg)*100)}</span></td><td>${nf(totSh)}</td><td><span class="${cls(totShChg)}">${sf(totShChg)}</span></td><td><span class="${cls(totFlow)}">${sf(totFlow)}</span></td><td>—</td><td>—</td><td>—</td><td>—</td><td>${nf(totAmt)}</td><td>—</td><td>—</td></tr>`;
}
renderFundTable();

function drawRebalTable(){
  const evD = D.meta.latestEvent;
  const rows = D.funds.map(f=>({f, h:D.holdings[f.code]||{}, e:(D.rebalFund[evD]||{})[f.code]||null}));
  const thead = document.querySelector('#t_rebal thead'), tbody = document.querySelector('#t_rebal tbody');
  thead.innerHTML = '<tr><th class="l">基金</th><th>持仓只数</th><th>估算仓位</th><th>前十大权重</th><th>新进</th><th>剔除</th><th>增持</th><th>减持</th><th>买入(亿,估)</th><th>卖出(亿,估)</th><th>净买入(亿,估)</th><th>单边换手(估)</th></tr>';
  tbody.innerHTML = rows.map(r=>{
    const base = `<td class="l"><b>${r.f.code}</b> ${r.f.short}<div class="small">${r.f.manager} · ${r.f.style}</div></td><td>${r.h.n??'—'}</td><td>${r.h.pos==null?'—':nf(r.h.pos,1)+'%'}</td><td>${r.h.top10==null?'—':nf(r.h.top10,1)+'%'}</td>`;
    if(!r.e) return `<tr>${base}<td colspan="8" class="c mut">历史 PCF 待补，仅纳入最新持仓与规模</td></tr>`;
    return `<tr>${base}<td>${r.e.new}</td><td>${r.e.exit}</td><td>${r.e.add}</td><td>${r.e.cut}</td><td>${amtS(r.e.buy)}</td><td>${amtS(r.e.sell)}</td><td><span class="${cls(r.e.net)}">${sf2(r.e.net)}</span></td><td>${nf(r.e.to,2)}%</td></tr>`;
  }).join('');
}
drawRebalTable();

/* ---------- consensus table ---------- */
buildTable(document.getElementById('t_cons'), [
  {label:'#', align:'l', render:(r,i)=>''},
  {label:'股票', align:'l', render:r=>`${r.n} <span class="mut small">${r.s}</span>`},
  {label:'权重合计(%)', render:r=>`<b>${nf(r.w,2)}</b>`},
  {label:'持有基金数', render:r=>r.holders},
  {label:'持有基金（前3）', align:'l', render:r=>{ const a=r.funds.split(',').map(c=>FMAP[c].short.replace('主动ETF','')); return `<span class="small mut">${a.slice(0,3).join('、')}${a.length>3?' 等'+a.length+'只':''}</span>`; }}
], D.consensus.map((r,i)=>Object.assign({idx:i+1}, r)));
document.querySelectorAll('#t_cons tbody tr').forEach((tr,i)=>{ tr.children[0].textContent = i+1; });

/* ---------- fund detail ---------- */
const selFund = document.getElementById('selFund'), selDate = document.getElementById('selDate');
selFund.innerHTML = D.funds.map(f=>`<option value="${f.code}">${f.code} ${f.short}（${f.manager}）</option>`).join('');
selFund.value = '581020';
const eventDates = D.events.map(e=>e.d).slice().reverse();
selDate.innerHTML = eventDates.map(d=>`<option value="${d}">${fmtDate(d)}</option>`).join('');
selDate.value = D.meta.latestEvent;

function drawDetail(){
  const c = selFund.value, d = selDate.value, f = FMAP[c];
  const e = (D.rebalFund[d]||{})[c] || null;
  const h = D.holdings[c] || null;
  const notice = document.getElementById('detailNotice');
  const kpis = document.getElementById('detailKpis');
  const rowsAll = ((D.fundStock[d]||{})[c]) || [];
  const evInfo = D.events.find(x=>x.d===d);
  document.getElementById('detailHint').textContent = `PCF 披露日：${evInfo?fmtDate(evInfo.pcf):'—'}（反映 ${fmtDate(d)} 收盘组合）`;
  if(!e){
    notice.style.display = 'block';
    notice.innerHTML = `暂无 ${f.short}（${c}）在 ${fmtDate(d)} 的调仓数据：该基金历史 PCF 尚未补齐，当前仅提供 12-28 最新持仓与规模。`;
    kpis.innerHTML = h ? `<div class="dk"><div class="k">最新持仓只数</div><div class="v">${h.n}</div></div><div class="dk"><div class="k">估算仓位</div><div class="v">${nf(h.pos,1)}%</div></div><div class="dk"><div class="k">前十大权重</div><div class="v">${nf(h.top10,1)}%</div></div>` : '';
    document.querySelector('#t_fdetail thead').innerHTML = '';
    document.querySelector('#t_fdetail tbody').innerHTML = '';
  } else {
    notice.style.display = 'none';
    const chg = rowsAll.length;
    kpis.innerHTML = `
      <div class="dk"><div class="k">持仓只数（${fmtD(evInfo.pcf)} PCF）</div><div class="v">${e.nCur}</div></div>
      <div class="dk"><div class="k">新进 / 剔除</div><div class="v">${e.new} / ${e.exit}</div></div>
      <div class="dk"><div class="k">增持 / 减持</div><div class="v">${e.add} / ${e.cut}</div></div>
      <div class="dk"><div class="k">估算买入</div><div class="v">${nf(e.buy)} 亿</div></div>
      <div class="dk"><div class="k">估算卖出</div><div class="v">${nf(e.sell)} 亿</div></div>
      <div class="dk"><div class="k">净买入（估）</div><div class="v ${cls(e.net)}">${sf(e.net)} 亿</div></div>
      <div class="dk"><div class="k">估算单边换手</div><div class="v">${nf(e.to,2)}%</div></div>
      <div class="dk"><div class="k">估算篮子仓位</div><div class="v">${nf(e.pos,1)}%</div></div>`;
    const rows = rowsAll.slice(0, 40);
    buildTable(document.getElementById('t_fdetail'), [
      {label:'股票', align:'l', render:r=>`${r.n} <span class="mut small">${r.s}</span>`},
      {label:'类型', align:'c', render:r=>{ const k = r.t==='新进'||r.t==='增持' ? 'r' : (r.t==='剔除'?'g':'a'); return `<span class="pill ${k}">${r.t}</span>`; }},
      {label:'数量变化(股)', render:r=>`<span class="${cls(r.delta)}">${sf(r.delta,0)}</span>`},
      {label:'估算金额(万元)', render:r=>r.amt==null?'—':`<span class="${cls(r.amt)}">${sf(r.amt*10000,0)}</span>`},
      {label:'权重变化(pct)', render:r=>r.wChg==null?'—':`<span class="${cls(r.wChg)}">${sf(r.wChg,2)}</span>`}
    ], rows);
  }
  // holdings list
  const hl = document.getElementById('holdList');
  const top = (h && h.top) ? h.top : [];
  const maxW = Math.max(...top.map(x=>x.w||0), 0.01);
  hl.innerHTML = top.length ? top.map((x,i)=>`<li><span class="mut small" style="width:14px">${i+1}</span><span class="nm">${x.n}</span><span class="bar" style="width:${Math.max(2, (x.w||0)/maxW*120)}px"></span><span class="wt">${nf(x.w,2)}%</span></li>`).join('') : '<li class="mut">暂无持仓数据</li>';
  // mini bar chart: top 8 changes by abs amount
  const el = document.getElementById('c_fundbar'); let ch = echarts.getInstanceByDom(el); if(ch) ch.dispose();
  const sel = rowsAll.slice(0, 8).slice().reverse();
  if(sel.length){
    ch = echarts.init(el);
    ch.setOption({
      title:{text:'当日调仓估算金额 Top 8（万元）', left:2, top:2, textStyle:{fontSize:11.5, color:'#64748b', fontWeight:500}},
      grid:{left:68, right:42, top:30, bottom:18},
      tooltip:{trigger:'axis', formatter:p=>{ const x=sel[p[0].dataIndex]; return x.n+'<br>'+x.t+'：'+sf((x.amt||0)*10000,0,' 万元'); }},
      xAxis:{type:'value', ...axisStyle, axisLabel:{color:'#64748b', fontSize:10}},
      yAxis:{type:'category', data:sel.map(x=>x.n), ...axisStyle, axisLabel:{color:'#33415c', fontSize:10.5}},
      series:[{type:'bar', barWidth:'55%', data:sel.map(x=>({value:+((x.amt||0)*10000).toFixed(0), itemStyle:{color:(x.amt||0)>=0?'#c0392b':'#1e8449'}})), label:{show:true, position:'right', fontSize:9.5, color:'#475569', formatter:p=>(p.value>0?'+':'')+p.value}}]
    });
    window.addEventListener('resize', ()=>ch.resize());
  } else { el.innerHTML = '<div class="small mut" style="padding-top:90px;text-align:center">暂无调仓明细</div>'; }
}
selFund.onchange = drawDetail; selDate.onchange = drawDetail;
drawDetail();
</script>
</body>
</html>
"""

# replace static placeholders
repl = {
    "__GEN__": datetime.now().strftime("%Y-%m-%d %H:%M"),
    "__AUM__": f"{K['aum']:.2f}", "__FIRST_AUM__": f"{first['aum']:.2f}",
    "__AUM_VS_LIST__": f"{K['aum_vs_list']:+.1f}%", "__AUM_VS_ISSUE__": f"{K['aum_vs_issue']:+.1f}%",
    "__AUM_CHG__": f"{abs(K['aum_chg']):.2f}", "__AUM_CHG_PCT__": f"{K['aum_chg_pct']:+.2f}",
    "__SHARES__": f"{K['shares']:.2f}", "__SHARES_CHG__": f"{abs(K['shares_chg']):.2f}",
    "__SHARES_VS_ISSUE__": f"{K['shares_vs_issue']:+.1f}%",
    "__NAV_EFF__": f"{abs(K['nav_eff']):.2f}", "__FLOW__": f"{abs(K['flow']):.2f}", "__AMT__": f"{K['amt']:.2f}",
    "__CUM_FLOW__": f"{abs(K['cum_flow']):.2f}",
    "__K_AUM_CHG__": f"{K['aum_chg']:+.2f}", "__K_AUM_CHG_PCT__": f"{K['aum_chg_pct']:+.2f}",
    "__K_SHARES_CHG__": f"{K['shares_chg']:+.2f}", "__K_FLOW__": f"{K['flow']:+.2f}", "__K_NAV_EFF__": f"{K['nav_eff']:+.2f}",
    "__EV_BUY__": f"{ev_last['buy']:.2f}", "__EV_SELL__": f"{ev_last['sell']:.2f}", "__EV_NET__": f"{ev_last['net']:.2f}",
    "__EV_NEW__": str(ev_last['new']), "__EV_EXIT__": str(ev_last['exit']),
    "__EV_ADD__": str(ev_last['add']), "__EV_CUT__": str(ev_last['cut']),
    "__POS_AVG__": f"{pos_avg:.1f}", "__POS_MIN__": f"{pos_min:.1f}", "__POS_MAX__": f"{pos_max:.1f}",
    "__NSTOCK__": str(n_stock_sum),
    "__TOP_BUY__": "、".join(f"{x['n']}（+{x['net']*10000:.0f} 万元）" for x in top_buy[:2]),
    "__TOP_SELL__": "、".join(f"{x['n']}（{x['net']*10000:.0f} 万元）" for x in top_sell[:3]),
    "__CONS__": "、".join(f"{x['n']}（{x['holders']} 只，权重合计 {x['w']:.1f}%）" for x in cons3),
}
# ---------- dynamic labels & auto-generated insights ----------
from datetime import timedelta


def cn_date(d):
    return f"{d[:4]}-{d[4:6]}-{d[6:]}"


AS_OF_FUND = cn_date(latest_fund_date)
AS_OF_PCF = cn_date(pcf_latest)
MD_FUND = f"{latest_fund_date[4:6]}-{latest_fund_date[6:]}"
MD_PCF = f"{pcf_latest[4:6]}-{pcf_latest[6:]}"
START_CN = cn_date(dates[0])
NDAYS = len(dates)
N_COVERED = len({r["code"] for r in fund_event})
next_d = datetime.strptime(pcf_latest, "%Y%m%d").date() + timedelta(days=1)
while next_d.weekday() >= 5:
    next_d += timedelta(days=1)
NEXT_NOTE = f"最新一行（{MD_FUND}）对应 {MD_PCF} 盘前披露的 PCF；{MD_PCF} 当日调仓将在 {next_d.month}-{next_d.day} 盘前 PCF 中体现。"

mkt = payload["market"]
prev = mkt[-2] if len(mkt) >= 2 else mkt[-1]


def flow_word(x):
    if x > 0.005: return f"净流入 {x:.2f} 亿元"
    if x < -0.005: return f"净流出 {abs(x):.2f} 亿元"
    return "基本持平"


def fmt_date_short(d):
    return f"{int(d[4:6])}-{int(d[6:])}"


run = 0
i = len(mkt) - 2
while i >= 0 and mkt[i]["flow"] > 0.005:
    run += 1; i -= 1
if run >= 2:
    streak_dates = "、".join(fmt_date_short(x["d"]) for x in mkt[len(mkt)-1-run:len(mkt)-1])
    streak_vals = "、".join(f"+{x['flow']:.2f}" for x in mkt[len(mkt)-1-run:len(mkt)-1])
    fund_word = f"{streak_dates} 连续 {run} 日申赎净流入（{streak_vals} 亿元），{MD_FUND} 转为{flow_word(m_last['flow'])}" if m_last["flow"] <= 0.005 else f"{streak_dates} 连续 {run+1} 日申赎净流入（累计 {sum(x['flow'] for x in mkt[len(mkt)-1-run:]):+.2f} 亿元）"
elif m_last["flow"] > 0.005:
    fund_word = f"{MD_FUND} 申赎净流入 {m_last['flow']:.2f} 亿元"
else:
    fund_word = f"{MD_FUND} 申赎{flow_word(m_last['flow'])}"


insights = []
insights.append(f"<b>规模延续收缩，但赎回压力较上市初期明显缓解。</b>18 只合计规模 <b>{K['aum']:.2f} 亿元</b>，较上市首日（{first['aum']:.2f} 亿元）{K['aum_vs_list']:+.1f}%，较发行募集 360 亿元 {K['aum_vs_issue']:+.1f}%；{MD_FUND} 规模日变 {K['aum_chg']:+.2f} 亿元，其中净值贡献 {K['nav_eff']:+.2f} 亿元、申赎净流入 {K['flow']:+.2f} 亿元。上市以来累计申赎净流出约 {abs(K['cum_flow']):.2f} 亿元，是规模缩水主因。")
insights.append(f"<b>资金面：</b>{fund_word}；最新交易日规模 {K['aum']:.2f} 亿元，处于上市以来{'低位附近' if K['aum'] <= min(x['aum'] for x in mkt) * 1.02 else '区间中部'}。当日 18 只产品中 {m_last['adv']} 只净值上涨、{m_last['dec']} 只下跌。")
insights.append(f"<b>{MD_FUND} 调仓（{MD_PCF} PCF，覆盖 {ev_last['n']} 只）：小幅{'净买入' if ev_last['net'] >= 0 else '净卖出'}，增持多于减持。</b>合计增持 <b>{ev_last['add']}</b> 笔、减持 <b>{ev_last['cut']}</b> 笔，新进 <b>{ev_last['new']}</b> 只、剔除 <b>{ev_last['exit']}</b> 只；估算买入 {ev_last['buy']:.2f} 亿元、卖出 {ev_last['sell']:.2f} 亿元，<b>净买入 {ev_last['net']:+.2f} 亿元</b>。个股净买入居前：{'、'.join(f"{x['n']}（{x['net']*10000:+.0f} 万元）" for x in top_buy[:2])}；净卖出居前：{'、'.join(f"{x['n']}（{x['net']*10000:.0f} 万元）" for x in top_sell[:3])}。")
insights.append(f"<b>持仓结构：龙头共识仍在，但仓位分化。</b>{MD_PCF} PCF 显示 18 只基金合计覆盖 <b>{n_stock_sum}</b> 只个股；权重合计居前为 {'、'.join(f"{x['n']}（{x['holders']} 只，权重合计 {x['w']:.1f}%）" for x in cons3)}。PCF 篮子估算仓位区间 {pos_min:.1f}%–{pos_max:.1f}%，平均 {pos_avg:.1f}%，显示部分产品仍保留较多现金或处于建仓期。")
insights.append(f"<b>覆盖说明：</b>永赢景气均衡（581060）、招商价值智选（581080）历史 PCF 尚未取得，仅纳入最新规模与 {MD_PCF} 最新持仓，不进入 {len(payload["events"])} 个交易日的日度调仓汇总（样本 {N_COVERED} 只）；其历史调仓将在数据补齐后回溯。")
INSIGHTS_HTML = "".join(f"<li>{x}</li>" for x in insights)
INSIGHT_HEAD = f"今日要点（规模/净值口径 {AS_OF_FUND} 收盘；持仓与调仓对应 {AS_OF_PCF} 盘前 PCF）"

repl.update({
    "__AS_OF_FUND__": AS_OF_FUND, "__AS_OF_PCF__": AS_OF_PCF, "__MD_FUND__": MD_FUND, "__MD_PCF__": MD_PCF,
    "__START_DATE__": START_CN, "__NDAYS__": str(NDAYS), "__N_COVERED__": str(N_COVERED),
    "__NEXT_NOTE__": NEXT_NOTE, "__INSIGHTS__": INSIGHTS_HTML, "__INSIGHT_HEAD__": INSIGHT_HEAD,
})

html = HTML
for k, v in repl.items():
    html = html.replace(k, v)
html = html.replace("__ECHARTS__", echarts_js).replace("__DATA__", payload_json)
out_html = os.path.join(OUT, f"主动ETF规模与调仓日报_{pcf_latest}.html")
open(out_html, "w", encoding="utf-8").write(html)
print("HTML written:", out_html, len(html), "chars")
print("K:", json.dumps(K, ensure_ascii=False)[:600])
