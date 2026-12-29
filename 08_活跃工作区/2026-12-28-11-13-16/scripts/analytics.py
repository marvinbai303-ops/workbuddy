# -*- coding: utf-8 -*-
"""Compute daily fund metrics, flow decomposition and PCF-based daily rebalancing."""
import os, json, csv, glob, math
from collections import defaultdict, Counter

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
OUT = os.path.join(DATA, "processed")
os.makedirs(OUT, exist_ok=True)

master = json.load(open(os.path.join(DATA, "funds", "master.json"), encoding="utf-8"))
FUNDS = master["funds"]
FCODES = [f["code"] for f in FUNDS]
FMAP = {f["code"]: f for f in FUNDS}

# ---------- load daily fund metrics ----------
rows = list(csv.DictReader(open(os.path.join(DATA, "funds", "daily_funds.csv"), encoding="utf-8")))
by_fund = defaultdict(list)
for r in rows:
    rr = {k: (float(v) if k not in ("date", "code", "name") and v not in ("", None) else v) for k, v in r.items()}
    by_fund[rr["code"]].append(rr)
for c in by_fund:
    by_fund[c].sort(key=lambda x: x["date"])
DATES_FUND = sorted({r["date"] for r in rows})
FIRST_DATE = DATES_FUND[0]

fund_daily = []
prev_state = {c: {"shares": 20.0, "nav": 1.0, "aum": 20.0} for c in FCODES}  # issue size 20亿份 @1.00
for d in DATES_FUND:
    for c in FCODES:
        rec = next(x for x in by_fund[c] if x["date"] == d)
        p = prev_state[c]
        flow = (rec["shares_yi"] - p["shares"]) * p["nav"]
        nav_eff = rec["shares_yi"] * (rec["nav"] - p["nav"])
        fund_daily.append({
            "date": d, "code": c, "aum": rec["aum_yi"], "shares": rec["shares_yi"], "nav": rec["nav"],
            "nav_chg": rec["nav_chg_pct"], "close": rec["close"], "amount": rec["amount_yi"], "turnover": rec["turnover_pct"],
            "shares_chg": round(rec["shares_yi"] - p["shares"], 4),
            "aum_chg": round(rec["aum_yi"] - p["aum"], 4),
            "flow": round(flow, 4), "nav_effect": round(nav_eff, 4),
            "flow_pct_aum": round(flow / p["aum"] * 100, 3) if p["aum"] else None,
            "premium": round((rec["close"] / rec["nav"] - 1) * 100, 3) if rec["close"] and rec["nav"] else None,
            "ret_since_list": round((rec["nav"] - 1) * 100, 2),
        })
        prev_state[c] = {"shares": rec["shares_yi"], "nav": rec["nav"], "aum": rec["aum_yi"]}

# market daily totals
market_daily = []
for d in DATES_FUND:
    rs = [x for x in fund_daily if x["date"] == d]
    tot_aum = sum(x["aum"] for x in rs); tot_shares = sum(x["shares"] for x in rs)
    market_daily.append({
        "date": d, "aum": round(tot_aum, 2), "shares": round(tot_shares, 2),
        "aum_chg": round(sum(x["aum_chg"] for x in rs), 2), "shares_chg": round(sum(x["shares_chg"] for x in rs), 2),
        "flow": round(sum(x["flow"] for x in rs), 2), "nav_effect": round(sum(x["nav_effect"] for x in rs), 2),
        "amount": round(sum(x["amount"] or 0 for x in rs), 2),
        "avg_nav_chg": round(sum(x["nav_chg"] for x in rs) / len(rs), 2),
        "advancers": sum(1 for x in rs if x["nav_chg"] > 0), "decliners": sum(1 for x in rs if x["nav_chg"] < 0),
    })

# ---------- load prices ----------
prices = {}
for r in csv.DictReader(open(os.path.join(DATA, "stocks", "prices.csv"), encoding="utf-8")):
    prices[(r["date"], r["code"])] = float(r["close"])

# ---------- PCF ----------
PCF_DIR = os.path.join(DATA, "pcf")
pcf_dates = {}
pcf = {}
for c in FCODES:
    ds = sorted(os.path.basename(p)[:-5] for p in glob.glob(os.path.join(PCF_DIR, c, "*.json")))
    pcf_dates[c] = ds
    for d in ds:
        pcf[(c, d)] = json.load(open(os.path.join(PCF_DIR, c, d + ".json"), encoding="utf-8"))


STD_CU = {500000, 1000000, 1500000, 2000000, 2500000, 3000000, 4000000, 5000000, 6000000, 8000000, 10000000}


def cu_of(info):
    """Creation/redemption unit in shares. Trust an explicit standard unit; otherwise derive from NAVperCU / NAV."""
    nav, npc = info.get("nav"), info.get("nav_per_cu")
    cu = info.get("creation_unit")
    if cu and int(round(cu)) in STD_CU:
        return int(round(cu))
    if nav and npc:
        cand = npc / nav
        snapped = round(cand / 100000) * 100000
        if snapped in STD_CU and abs(snapped - cand) / cand < 0.03:
            return int(snapped)
    if cu and 500000 <= cu <= 10000000:
        return int(round(cu))
    return 1000000


# sanity: creation unit stability per fund
for c in FCODES:
    cus = {cu_of(pcf[(c, d)]) for d in pcf_dates[c]}
    if len(cus) > 1:
        print("WARN creation unit varies", c, cus)

stock_names = {}
rebal_rows = []       # per fund per event per stock
fund_event = []       # per fund per event summary
market_event = []     # per event market summary
stock_event = []      # per event per stock aggregate

for c in FCODES:
    ds = pcf_dates[c]
    if len(ds) < 2:
        continue
    shares_map = {x["date"]: x for x in fund_daily if x["code"] == c}
    for i in range(1, len(ds)):
        d_prev, d_cur = ds[i - 1], ds[i]
        trade_date = d_prev  # PCF d_cur reflects portfolio at close of d_prev -> trades on d_prev
        p_prev, p_cur = pcf[(c, d_prev)], pcf[(c, d_cur)]
        if p_cur.get("pretrade_date") and p_cur["pretrade_date"] != trade_date:
            print("WARN pretrade mismatch", c, d_cur, p_cur.get("pretrade_date"), trade_date)
        cu = cu_of(p_cur)
        cu_prev = cu_of(p_prev)
        fr = shares_map.get(trade_date)
        if fr is None:
            print("NO fund row", c, trade_date); continue
        shares = fr["shares"] * 1e8
        nav = fr["nav"]
        scale = shares / cu  # baskets outstanding
        q_prev = {x["code"]: x for x in p_prev["components"] if x["qty"] > 0}
        q_cur = {x["code"]: x for x in p_cur["components"] if x["qty"] > 0}
        for sc in set(q_prev) | set(q_cur):
            nm = (q_cur.get(sc) or q_prev.get(sc))["name"]
            stock_names[sc] = nm
        rows_e = []
        for sc in sorted(set(q_prev) | set(q_cur)):
            a_raw = q_prev.get(sc, {}).get("qty", 0)
            b_raw = q_cur.get(sc, {}).get("qty", 0)
            # normalize previous basket quantity to current creation-unit basis (handles CU changes)
            a = a_raw * cu / cu_prev
            if abs(a - round(a)) < 0.02:
                a = int(round(a))
            b = b_raw
            if a == b:
                continue
            px = prices.get((trade_date, sc))
            if px is None:
                # fallback: last known price before trade date
                cand = [prices.get((dd, sc)) for dd in DATES_FUND if dd <= trade_date and prices.get((dd, sc))]
                px = cand[-1] if cand else None
            nm = stock_names.get(sc, sc)
            delta = b - a
            amt = (delta * px * scale / 1e8) if px else None  # 亿元
            w_prev = (a_raw * px / (cu_prev * nav) * 100) if px and nav else None
            w_cur = (b_raw * px / (cu * nav) * 100) if px and nav else None
            if a == 0:
                typ = "新进"
            elif b == 0:
                typ = "剔除"
            elif delta > 0:
                typ = "增持"
            else:
                typ = "减持"
            rows_e.append({
                "trade_date": trade_date, "pcf_date": d_cur, "code": c, "stock": sc, "name": nm, "type": typ,
                "qty_prev": a, "qty_cur": b, "delta": delta, "price": px, "amount": round(amt, 4) if amt is not None else None,
                "w_prev": round(w_prev, 3) if w_prev is not None else None,
                "w_cur": round(w_cur, 3) if w_cur is not None else None,
                "w_chg": round(w_cur - w_prev, 3) if (w_prev is not None and w_cur is not None) else None,
            })
        for r in rows_e:
            rebal_rows.append(r)
        cnt = Counter(r["type"] for r in rows_e)
        buy = sum(r["amount"] for r in rows_e if r["amount"] is not None and r["delta"] > 0)
        sell = sum(-r["amount"] for r in rows_e if r["amount"] is not None and r["delta"] < 0)
        # stock position estimate: basket stock value / (cu*nav)
        stock_val = sum(x["qty"] * (prices.get((trade_date, x["code"])) or 0) for x in p_cur["components"])
        est_pos = stock_val / (cu * nav) * 100 if nav else None
        fund_event.append({
            "trade_date": trade_date, "pcf_date": d_cur, "code": c, "n_prev": len(q_prev), "n_cur": len(q_cur),
            "new": cnt.get("新进", 0), "exit": cnt.get("剔除", 0), "add": cnt.get("增持", 0), "cut": cnt.get("减持", 0),
            "buy": round(buy, 4), "sell": round(sell, 4), "net": round(buy - sell, 4),
            "gross": round(buy + sell, 4), "turnover_est": round((buy + sell) / 2 / fr["aum"] * 100, 3) if fr["aum"] else None,
            "est_pos": round(est_pos, 2) if est_pos else None,
            "cu": cu, "scale": round(scale, 1),
        })

# market-level event aggregation over funds with history
events = sorted({x["trade_date"] for x in fund_event})
for td in events:
    fe = [x for x in fund_event if x["trade_date"] == td]
    covered = [x["code"] for x in fe]
    mr = [x for x in rebal_rows if x["trade_date"] == td]
    buy = sum(x["amount"] for x in mr if x["amount"] is not None and x["delta"] > 0)
    sell = sum(-x["amount"] for x in mr if x["amount"] is not None and x["delta"] < 0)
    md = next(x for x in market_daily if x["date"] == td)
    market_event.append({
        "trade_date": td, "pcf_date": next(x["pcf_date"] for x in fe), "n_funds": len(fe), "covered": covered,
        "new": sum(x["new"] for x in fe), "exit": sum(x["exit"] for x in fe),
        "add": sum(x["add"] for x in fe), "cut": sum(x["cut"] for x in fe),
        "buy": round(buy, 2), "sell": round(sell, 2), "net": round(buy - sell, 2), "gross": round(buy + sell, 2),
        "avg_pos": round(sum(x["est_pos"] for x in fe if x["est_pos"]) / len([x for x in fe if x["est_pos"]]), 2),
        "aum18": md["aum"], "flow18": md["flow"], "shares18": md["shares"], "shares_chg18": md["shares_chg"],
        "top_buy_stocks": [x["name"] for x in sorted(mr, key=lambda r: -(r["amount"] or 0))[:5]],
    })
    # per stock aggregate
    agg = defaultdict(lambda: {"net": 0.0, "buy": 0.0, "sell": 0.0, "n_add": 0, "n_cut": 0, "n_new": 0, "n_exit": 0, "holders": 0, "w_prev": 0.0, "w_cur": 0.0})
    for r in mr:
        a = agg[r["stock"]]
        a["name"] = r["name"]
        if r["amount"] is not None:
            if r["delta"] > 0:
                a["buy"] += r["amount"]; a["net"] += r["amount"]
            else:
                a["sell"] += -r["amount"]; a["net"] += r["amount"]
        if r["delta"] > 0: a["n_add"] += 1
        else: a["n_cut"] += 1
        if r["type"] == "新进": a["n_new"] += 1
        if r["type"] == "剔除": a["n_exit"] += 1
        if r["w_chg"] is not None:
            a["w_prev"] += r["w_prev"] or 0; a["w_cur"] += r["w_cur"] or 0
    for sc, a in agg.items():
        a["stock"] = sc; a["trade_date"] = td
        a["net"] = round(a["net"], 4); a["buy"] = round(a["buy"], 4); a["sell"] = round(a["sell"], 4)
        a["w_chg"] = round(a["w_cur"] - a["w_prev"], 3)
        stock_event.append(a)

# ---------- latest holdings snapshot (latest common PCF date across funds with history) ----------
full_codes = [c for c in FCODES if len(pcf_dates[c]) >= 2]
common_dates = set(pcf_dates[full_codes[0]])
for c in full_codes[1:]:
    common_dates &= set(pcf_dates[c])
latest_pcf_date = max(common_dates)
latest_trade_date = max(x["date"] for x in fund_daily if x["date"] < latest_pcf_date) if any(x["date"] < latest_pcf_date for x in fund_daily) else DATES_FUND[-1]
# latest_trade_date is the trading day whose closing portfolio is captured by latest_pcf_date
idx_pcf = DATES_FUND.index(latest_trade_date) if latest_trade_date in DATES_FUND else len(DATES_FUND) - 1
print("latest_pcf_date:", latest_pcf_date, "latest_trade_date:", latest_trade_date)
holdings = {}
for c in FCODES:
    info = pcf.get((c, latest_pcf_date))
    if not info:
        continue
    cu = cu_of(info)
    fr = next(x for x in fund_daily if x["code"] == c and x["date"] == latest_trade_date)
    nav = fr["nav"]
    items = []
    for x in info["components"]:
        if x["qty"] <= 0:
            continue
        px = prices.get((latest_trade_date, x["code"]))
        wt = (x["qty"] * px / (cu * nav) * 100) if px and nav else None
        items.append({"stock": x["code"], "name": x["name"], "qty": x["qty"], "price": px, "weight": round(wt, 3) if wt else None, "flag": x["flag"]})
    items.sort(key=lambda z: -(z["weight"] or 0))
    stock_val = sum((it["qty"] * (it["price"] or 0)) for it in items)
    holdings[c] = {
        "pcf_date": latest_pcf_date, "pcf_nav": info.get("nav"), "nav": nav, "cu": cu,
        "n_stocks": len(items), "est_pos": round(stock_val / (cu * nav) * 100, 2) if nav else None,
        "top10_weight": round(sum(it["weight"] or 0 for it in items[:10]), 2),
        "top": items[:10], "items": items,
    }

# ================= weekly aggregation (Mon-Fri calendar weeks) =================
from datetime import date as _date
from statistics import mean as _mean


def _iso_week(d):
    return _date(int(d[:4]), int(d[4:6]), int(d[6:])).isocalendar()[:2]


_week_order, _week_ds = [], {}
for _d in DATES_FUND:
    _k = _iso_week(_d)
    if _k not in _week_ds:
        _week_order.append(_k); _week_ds[_k] = []
    _week_ds[_k].append(_d)
week_dates = [_week_ds[k] for k in _week_order]
date_week = {d: i for i, ds in enumerate(week_dates) for d in ds}
_today = _date.today()
# 进行中周判定：最新一周与“今天”同处一个 ISO 周且今天仍是工作日 → 该周尚未走完（partial=1）。
# 这样周一运行时上一自然周必然为完整周；节假日提前收官的一周（如周五休市、周四为最后交易日）
# 在下一周运行时也会判为完整周，不会因最后交易日不是周五而被误标为“进行中”。
_latest_partial = 1 if (_week_order[-1] == _today.isocalendar()[:2] and _today.weekday() < 5) else 0
week_meta = [{
    "idx": i + 1, "key": f"W{i+1}", "iso": f"{_week_order[i][0]}-W{_week_order[i][1]:02d}",
    "label": f"第{i+1}周", "start": ds[0], "end": ds[-1], "n_days": len(ds),
    "partial": _latest_partial if i == len(week_dates) - 1 else 0,
} for i, ds in enumerate(week_dates)]

_fd_dc = {(x["code"], x["date"]): x for x in fund_daily}
_fe_w = defaultdict(list)
for _x in fund_event:
    _fe_w[date_week[_x["trade_date"]]].append(_x)
_rs_w = defaultdict(list)
for _x in rebal_rows:
    _rs_w[date_week[_x["trade_date"]]].append(_x)
_pcf_by_trade = {x["trade_date"]: x["pcf_date"] for x in fund_event}

_prev = {c: {"aum": 20.0, "shares": 20.0, "nav": 1.0} for c in FCODES}
weekly_fund = []
for i, ds in enumerate(week_dates):
    for c in FCODES:
        frs = [_fd_dc[(c, d)] for d in ds]
        evs = [x for x in _fe_w[i] if x["code"] == c]
        last = frs[-1]
        p = _prev[c]
        aum_chg = round(last["aum"] - p["aum"], 4)
        shares_chg = round(last["shares"] - p["shares"], 4)
        flow = round(sum(x["flow"] for x in frs), 4)
        nav_effect = round(sum(x["nav_effect"] for x in frs), 4)
        amount = round(sum(x["amount"] for x in frs), 4)
        avg_aum = _mean([x["aum"] for x in frs])
        buy = round(sum(x["buy"] for x in evs), 4)
        sell = round(sum(x["sell"] for x in evs), 4)
        gross = round(buy + sell, 4)
        ret = round((last["nav"] / p["nav"] - 1) * 100, 4) if p["nav"] else None
        weekly_fund.append({
            "week": week_meta[i]["key"], "idx": i + 1, "start": ds[0], "end": ds[-1], "n_days": len(ds),
            "code": c, "aum": last["aum"], "aum_prev": p["aum"], "aum_chg": aum_chg,
            "shares": last["shares"], "shares_chg": shares_chg, "nav": last["nav"], "nav_prev": p["nav"], "ret": ret,
            "flow": flow, "nav_effect": nav_effect, "amount": amount, "avg_amount": round(amount / len(ds), 4),
            "turnover": round(amount / avg_aum * 100, 3) if avg_aum else None,
            "new": sum(x["new"] for x in evs), "exit": sum(x["exit"] for x in evs),
            "add": sum(x["add"] for x in evs), "cut": sum(x["cut"] for x in evs),
            "buy": buy, "sell": sell, "net": round(buy - sell, 4), "gross": gross,
            "turnover_est": round(gross / 2 / avg_aum * 100, 3) if avg_aum else None,
            "est_pos": next((x["est_pos"] for x in reversed(evs) if x.get("est_pos") is not None), None),
        })
        _prev[c] = {"aum": last["aum"], "shares": last["shares"], "nav": last["nav"]}

weekly_market = []
for i, ds in enumerate(week_dates):
    mrows = [x for x in market_daily if x["date"] in ds]
    frows = [x for x in weekly_fund if x["idx"] == i + 1]
    evs = _fe_w[i]
    aum = round(sum(x["aum"] for x in frows), 2)
    shares = round(sum(x["shares"] for x in frows), 2)
    aum_prev = round(sum(x["aum_prev"] for x in frows), 2)
    shares_prev = round(shares - sum(x["shares_chg"] for x in frows), 2)
    flow = round(sum(x["flow"] for x in frows), 2)
    nav_eff = round(sum(x["nav_effect"] for x in frows), 2)
    amount = round(sum(x["amount"] for x in frows), 2)
    avg_aum = _mean([x["aum"] for x in mrows])
    ret_den = sum(x["shares"] * x["nav_prev"] for x in frows)
    ret = round(sum(x["nav_effect"] for x in frows) / ret_den * 100, 2) if ret_den else None
    buy = round(sum(x["buy"] for x in frows), 2)
    sell = round(sum(x["sell"] for x in frows), 2)
    gross = round(buy + sell, 2)
    poss = [x["est_pos"] for x in frows if x["est_pos"] is not None]
    weekly_market.append({
        "week": week_meta[i]["key"], "idx": i + 1, "label": week_meta[i]["label"], "iso": week_meta[i]["iso"],
        "start": ds[0], "end": ds[-1], "n_days": len(ds), "partial": week_meta[i]["partial"],
        "aum": aum, "aum_prev": aum_prev, "aum_chg": round(aum - aum_prev, 2),
        "shares": shares, "shares_prev": shares_prev, "shares_chg": round(shares - shares_prev, 2),
        "flow": flow, "nav_effect": nav_eff, "ret": ret, "amount": amount, "avg_amount": round(amount / len(ds), 2),
        "turnover": round(amount / avg_aum * 100, 2) if avg_aum else None,
        "new": sum(x["new"] for x in frows), "exit": sum(x["exit"] for x in frows),
        "add": sum(x["add"] for x in frows), "cut": sum(x["cut"] for x in frows),
        "buy": buy, "sell": sell, "net": round(buy - sell, 2), "gross": gross,
        "turnover_est": round(gross / 2 / avg_aum * 100, 2) if avg_aum else None,
        "est_pos": round(_mean(poss), 2) if poss else None,
        "adv": sum(1 for x in frows if x["ret"] is not None and x["ret"] > 0),
        "dec": sum(1 for x in frows if x["ret"] is not None and x["ret"] < 0),
        "n_funds": len({x["code"] for x in evs}), "pcf_date": _pcf_by_trade.get(ds[-1]),
    })


def _holders_at(pcfd):
    h = defaultdict(int)
    for c in FCODES:
        info = pcf.get((c, pcfd))
        if not info:
            continue
        for comp in info["components"]:
            if comp["qty"] > 0:
                h[comp["code"]] += 1
    return h


weekly_stock = {}
weekly_fund_stock = {}
for i, ds in enumerate(week_dates):
    pcfd = _pcf_by_trade.get(ds[-1])
    holders = _holders_at(pcfd) if pcfd else {}
    agg = {}
    for r in _rs_w[i]:
        a = agg.setdefault(r["stock"], {
            "s": r["stock"], "n": r["name"], "net": 0.0, "buy": 0.0, "sell": 0.0,
            "nAdd": 0, "nCut": 0, "nNew": 0, "nExit": 0, "wChg": 0.0, "holders": 0,
            "_a": set(), "_c": set(), "_n": set(), "_x": set(), "days": set(),
        })
        amt = r["amount"]
        if amt is not None:
            if r["delta"] > 0:
                a["buy"] += amt; a["net"] += amt
            else:
                a["sell"] += -amt; a["net"] += amt
        if r["delta"] > 0:
            a["_a"].add(r["code"])
        else:
            a["_c"].add(r["code"])
        if r["type"] == "新进":
            a["_n"].add(r["code"])
        if r["type"] == "剔除":
            a["_x"].add(r["code"])
        if r["w_chg"] is not None:
            a["wChg"] += r["w_chg"]
        a["days"].add(r["trade_date"])
    wrows = []
    for s, a in agg.items():
        wrows.append({
            "s": s, "n": a["n"], "net": round(a["net"], 4), "buy": round(a["buy"], 4), "sell": round(a["sell"], 4),
            "nAdd": len(a["_a"]), "nCut": len(a["_c"]), "nNew": len(a["_n"]), "nExit": len(a["_x"]),
            "wChg": round(a["wChg"], 3), "holders": holders.get(s, 0), "days": len(a["days"]),
        })
    wrows.sort(key=lambda z: -z["net"])
    weekly_stock[week_meta[i]["key"]] = wrows

    byf = defaultdict(lambda: defaultdict(list))
    for r in _rs_w[i]:
        byf[r["code"]][r["stock"]].append(r)
    wk = {}
    for c, sd in byf.items():
        out = []
        for s, rs in sd.items():
            rs.sort(key=lambda z: z["trade_date"])
            q0, q1 = rs[0]["qty_prev"], rs[-1]["qty_cur"]
            amt = sum(z["amount"] for z in rs if z["amount"] is not None)
            delta = sum(z["delta"] for z in rs)
            buy = sum(z["amount"] for z in rs if z["amount"] and z["delta"] > 0)
            sell = -sum(z["amount"] for z in rs if z["amount"] and z["delta"] < 0)
            if q0 == 0 and q1 > 0:
                typ = "新进"
            elif q1 == 0 and q0 > 0:
                typ = "剔除"
            elif delta > 0:
                typ = "增持"
            elif delta < 0:
                typ = "减持"
            else:
                typ = "双向"
            w0, w1 = rs[0]["w_prev"], rs[-1]["w_cur"]
            out.append({
                "s": s, "n": rs[-1]["name"], "t": typ, "q0": q0, "q1": q1, "delta": round(delta, 1),
                "amt": round(amt, 4), "buy": round(buy, 4), "sell": round(sell, 4),
                "w0": w0, "w1": w1, "wChg": round(w1 - w0, 3) if (w0 is not None and w1 is not None) else None,
                "days": len({z["trade_date"] for z in rs}),
            })
        out.sort(key=lambda z: -abs(z["amt"]))
        wk[c] = out
    weekly_fund_stock[week_meta[i]["key"]] = wk

# ---------- write outputs ----------
def write_csv(path, rows_, cols):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows_: w.writerow(r)

write_csv(os.path.join(OUT, "fund_daily.csv"), fund_daily,
          ["date", "code", "aum", "aum_chg", "shares", "shares_chg", "nav", "nav_chg", "flow", "nav_effect", "flow_pct_aum", "close", "premium", "amount", "turnover", "ret_since_list"])
write_csv(os.path.join(OUT, "market_daily.csv"), market_daily,
          ["date", "aum", "aum_chg", "shares", "shares_chg", "flow", "nav_effect", "amount", "avg_nav_chg", "advancers", "decliners"])
write_csv(os.path.join(OUT, "rebalance_fund_daily.csv"), fund_event,
          ["trade_date", "pcf_date", "code", "n_prev", "n_cur", "new", "exit", "add", "cut", "buy", "sell", "net", "gross", "turnover_est", "est_pos", "cu", "scale"])
write_csv(os.path.join(OUT, "rebalance_stock_daily.csv"), rebal_rows,
          ["trade_date", "pcf_date", "code", "stock", "name", "type", "qty_prev", "qty_cur", "delta", "price", "amount", "w_prev", "w_cur", "w_chg"])
write_csv(os.path.join(OUT, "market_event.csv"), market_event,
          ["trade_date", "pcf_date", "n_funds", "new", "exit", "add", "cut", "buy", "sell", "net", "gross", "avg_pos", "aum18", "flow18", "shares18", "shares_chg18"])
with open(os.path.join(OUT, "stock_event.json"), "w", encoding="utf-8") as f:
    json.dump(stock_event, f, ensure_ascii=False)
with open(os.path.join(OUT, "holdings_latest.json"), "w", encoding="utf-8") as f:
    json.dump(holdings, f, ensure_ascii=False)
with open(os.path.join(OUT, "weeks.json"), "w", encoding="utf-8") as f:
    json.dump(week_meta, f, ensure_ascii=False)
write_csv(os.path.join(OUT, "weekly_market.csv"), weekly_market,
          ["week", "idx", "label", "iso", "start", "end", "n_days", "partial", "aum", "aum_prev", "aum_chg",
           "shares", "shares_prev", "shares_chg", "flow", "nav_effect", "ret", "amount", "avg_amount", "turnover",
           "new", "exit", "add", "cut", "buy", "sell", "net", "gross", "turnover_est", "est_pos", "adv", "dec", "n_funds", "pcf_date"])
write_csv(os.path.join(OUT, "weekly_fund.csv"), weekly_fund,
          ["week", "idx", "start", "end", "n_days", "code", "aum", "aum_prev", "aum_chg", "shares", "shares_chg",
           "nav", "nav_prev", "ret", "flow", "nav_effect", "amount", "avg_amount", "turnover", "new", "exit", "add", "cut",
           "buy", "sell", "net", "gross", "turnover_est", "est_pos"])
with open(os.path.join(OUT, "weekly_stock.json"), "w", encoding="utf-8") as f:
    json.dump(weekly_stock, f, ensure_ascii=False)
with open(os.path.join(OUT, "weekly_fund_stock.json"), "w", encoding="utf-8") as f:
    json.dump(weekly_fund_stock, f, ensure_ascii=False)

print("weekly_market", len(weekly_market), "weekly_fund", len(weekly_fund),
      "weekly_stock", {k: len(v) for k, v in weekly_stock.items()})

print("fund_daily", len(fund_daily), "market_daily", len(market_daily))
print("fund_event", len(fund_event), "events", len(events), "rebal_rows", len(rebal_rows), "stock_event", len(stock_event))
for m in market_daily[:3] + market_daily[-4:]:
    print(m)
print("--- latest event ---")
print(json.dumps(market_event[-1], ensure_ascii=False, indent=1)[:900])
print("--- latest event per fund ---")
for x in fund_event[-18:]:
    print(x["code"], x["trade_date"], "new", x["new"], "exit", x["exit"], "add", x["add"], "cut", x["cut"], "buy", x["buy"], "sell", x["sell"], "pos", x["est_pos"])
