#!/usr/bin/env python3
"""
自选股日报构建脚本 v2（2026-12-25）
流程：
 1) R1：生成前调用妙想自选接口刷新最新自选清单（可用 --no-refresh 跳过，离线重算）
 2) 读取 mapping.json（分组/主题/优先级）、history_3d.json（近3日行情）、margin_1224.json（融资）、lhb_1225.json（龙虎榜）、indices.json（指数与股债）
 3) 计算分组统计、主题强弱、异动、融资占比排序
 4) 注入 template_v2.html → 输出工作区根目录 HTML
用法：python3 build.py [--no-refresh]
"""
import json, re, os, subprocess, sys, statistics as st
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
SKILL = Path.home() / ".workbuddy/skills/mx-zixuan/mx_zixuan.py"
RAW = HERE / "mx_zixuan_我的自选股列表_raw.json"
TPL = HERE / "template_v2.html"

GROUPS = {
    "tech": "科技组（TMT）", "mfg": "制造组", "cyc": "周期组", "cons": "消费组",
    "pharma": "医药组（单列）", "fin": "金融地产（单列）", "ungrouped": "未分组",
}
THEMES = {
    "compute": "AI算力·光通信", "semi": "半导体设备·材料", "pharma": "医药生物", "gold": "黄金·有色",
    "consumer": "消费·出口", "robot": "锂电·机器人·软件", "finance": "金融·地产", "defense": "军工·船舶",
    "ungrouped": "未分组",
}


def get_apikey():
    z = Path.home() / ".zshrc"
    m = re.findall(r"^\s*(?:export\s+)?MX_APIKEY=['\"]?([^'\"\s]+)", z.read_text(encoding="utf-8"), re.M)
    return m[-1] if m else os.environ.get("MX_APIKEY", "")


def refresh_watchlist():
    env = dict(os.environ, MX_APIKEY=get_apikey())
    r = subprocess.run([sys.executable, str(SKILL), "query", "--output-dir", str(HERE)],
                       capture_output=True, text=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"refresh failed: {r.stderr[-500:]}")
    m = re.search(r"共\s*(\d+)\s*只自选股", r.stdout)
    print(f"[R1] 妙想自选接口已刷新：{m.group(1) if m else '?'} 只")


def val(s):
    if s is None:
        return None
    s = str(s).strip()
    if not s or s == "-":
        return None
    try:
        if s.endswith("万亿"): return float(s[:-2]) * 10000
        if s.endswith("亿"): return float(s[:-1])
        if s.endswith("万"): return float(s[:-1]) * 1e-4
        return float(s.replace(",", ""))
    except Exception:
        return None


def pick(r, sub):
    for k in r:
        if sub in k:
            return r[k]
    return None


def parse_snapshot():
    d = json.loads(RAW.read_text(encoding="utf-8"))
    dl = d["data"]["allResults"]["result"]["dataList"]
    out = {}
    for r in dl:
        code = r["SECURITY_CODE"]
        c = val(r.get("CHG"))
        s = dict(
            code=code, name=r["SECURITY_SHORT_NAME"], mkt=r.get("MARKET_SHORT_NAME"),
            price=val(r.get("NEWEST_PRICE")), chg=c,
            high=val(pick(r, "PEAK_PRICE")), low=val(pick(r, "BOTTOM_PRICE")),
            turn=val(pick(r, "TURNOVER_RATE")), lb=val(pick(r, "LIANGBI")),
            amt=val(pick(r, "TRADING_VOLUMES")), pe=val(pick(r, "PE_D")), pb=val(pick(r, "_PB")),
            mcap=val(pick(r, "TOAL_MARKET_VALUE")), fcap=val(pick(r, "CIRCULATION_MARKET_VALUE")),
        )
        pre = s["price"] / (1 + c / 100) if (s["price"] and c not in (None, -100)) else None
        s["amp"] = round((s["high"] - s["low"]) / pre * 100, 2) if pre and s["high"] and s["low"] else None
        out[code] = s
    return out


def median(a):
    a = [x for x in a if x is not None]
    return round(st.median(a), 2) if a else None


def mean(a):
    a = [x for x in a if x is not None]
    return round(sum(a) / len(a), 2) if a else None


def main():
    do_refresh = "--no-refresh" not in sys.argv
    if do_refresh:
        refresh_watchlist()

    snap = parse_snapshot()
    mapping = json.loads((HERE / "mapping.json").read_text(encoding="utf-8"))
    hist3 = json.loads((HERE / "history_3d.json").read_text(encoding="utf-8"))
    margin = json.loads((HERE / "margin_1224.json").read_text(encoding="utf-8"))
    idxdata = json.loads((HERE / "indices.json").read_text(encoding="utf-8"))
    lhb = json.loads((HERE / "lhb_1225.json").read_text(encoding="utf-8"))["data"]

    old_codes = set()
    try:
        old_codes = {x["code"] for x in json.loads((HERE / "watchlist_meta.json").read_text(encoding="utf-8"))["stocks"]}
    except Exception:
        pass
    added = [c for c in snap if c not in old_codes]
    unmatched = [c for c in snap if c not in mapping]
    if unmatched:
        print("WARN 新自选未分组：", [(c, snap[c]["name"]) for c in unmatched])
        for c in unmatched:
            mapping[c] = dict(group="ungrouped", theme="ungrouped")

    stocks = []
    for code, s in snap.items():
        mp = mapping[code]
        g, t = mp.get("group", "ungrouped"), mp.get("theme", "ungrouped")
        s["group"], s["groupName"] = g, GROUPS.get(g, g)
        s["theme"], s["themeName"] = t, THEMES.get(t, t)
        s["priority"] = mp.get("priority", "未标注")
        fl = []
        if s["chg"] is not None:
            if s["chg"] >= 5: fl.append(["涨幅≥5%", "up"])
            if s["chg"] <= -5: fl.append(["跌幅≥5%", "dn"])
        if s["turn"] is not None and s["turn"] >= 10: fl.append(["换手≥10%", "t"])
        if s["lb"] is not None and s["lb"] >= 1.5: fl.append(["量比≥1.5", "l"])
        if s["amp"] is not None and s["amp"] >= 9: fl.append(["振幅≥9%", "a"])
        s["flags"] = fl
        h = hist3.get(code, [])
        s["hist"] = h
        s["histFlag"] = [
            bool((r["chg"] is not None and abs(r["chg"]) >= 5) or (r["amp"] is not None and r["amp"] >= 9))
            for r in h
        ]
        cum = 1.0
        ok = bool(h)
        for r in h:
            if r["chg"] is None:
                ok = False
                break
            cum *= (1 + r["chg"] / 100)
        s["cum3"] = round((cum - 1) * 100, 2) if ok else None
        m = margin.get(code, {})
        amt24 = next((r["amt"] for r in h if r["date"] == "2026-12-24"), None)  # 亿元
        net_yi = (m["buy"] - m["repay"]) if m.get("buy") is not None else None
        s["margin"] = dict(
            has=net_yi is not None,
            net=round(net_yi * 10000, 0) if net_yi is not None else None,  # 万元
            ratio=round(net_yi / amt24 * 100, 2) if (net_yi is not None and amt24) else None,
            balance=m.get("balance"),
            balRatio=round(m["balance"] / m["fcap"] * 100, 2) if (m.get("balance") and m.get("fcap")) else None,
            amt24=amt24, date="2026-12-24",
        )
        stocks.append(s)

    def gstat(key):
        sub = [s for s in stocks if s["group"] == key]
        return dict(key=key, name=GROUPS[key], n=len(sub),
                    mean=mean([s["chg"] for s in sub]), median=median([s["chg"] for s in sub]),
                    turn=median([s["turn"] for s in sub]),
                    hot=sum(1 for s in sub if s["chg"] is not None and s["chg"] >= 5),
                    cold=sum(1 for s in sub if s["chg"] is not None and s["chg"] <= -5),
                    up=sum(1 for s in sub if s["chg"] and s["chg"] > 0),
                    down=sum(1 for s in sub if s["chg"] is not None and s["chg"] < 0))

    main_groups = [gstat(k) for k in ["tech", "mfg", "cyc", "cons"]]
    extra_groups = [gstat(k) for k in ["pharma", "fin"]]

    theme_stats = []
    for k, name in THEMES.items():
        sub = [s for s in stocks if s["theme"] == k]
        if sub:
            theme_stats.append(dict(key=k, name=name, n=len(sub),
                                    mean=mean([s["chg"] for s in sub]), median=median([s["chg"] for s in sub])))
    ts = sorted([t for t in theme_stats if t["n"] >= 2], key=lambda x: x["median"])
    weakest, strongest = ts[0], ts[-1]

    y_anom = sorted([s for s in stocks if s["flags"]], key=lambda x: x["chg"])
    t_anom = sorted([s for s in stocks if any(s["histFlag"])], key=lambda x: (x["cum3"] if x["cum3"] is not None else 0))

    def mkey(s):
        r = s["margin"]["ratio"]
        return (1, 0) if r is None else (0, r)

    mrows = sorted(stocks, key=mkey)
    has_m = [s for s in stocks if s["margin"]["has"]]
    msum = dict(n=len(stocks), has=len(has_m), missing=len(stocks) - len(has_m),
                net_total_yi=round(sum(s["margin"]["net"] for s in has_m) / 10000, 2),
                buyers=sum(1 for s in has_m if s["margin"]["net"] > 0),
                sellers=sum(1 for s in has_m if s["margin"]["net"] < 0),
                date="2026-12-24")

    codes = set(snap)
    matched = {}
    for it in lhb["stock_items"]:
        if it["ticker"] in codes:
            matched[it["ticker"]] = it
    lhb_sum = dict(date=lhb["trade_date"], total_stocks=lhb.get("stock_count"),
                   total_items=lhb.get("count"), matched=list(matched.values()))

    payload = dict(
        date="2026-12-25", weekday="周五", n=len(stocks),
        groups=main_groups, extraGroups=extra_groups,
        themes=sorted(theme_stats, key=lambda x: x["median"]),
        strongest=strongest, weakest=weakest,
        stocks=stocks, yAnom=[s["code"] for s in y_anom], tAnom=[s["code"] for s in t_anom],
        marginRows=[s["code"] for s in mrows], marginSummary=msum,
        lhb=lhb_sum, indices=idxdata["indices"], bond=idxdata["bond"],
        deltas=dict(added=[dict(code=c, name=snap[c]["name"]) for c in added]),
    )
    (HERE / "report_data.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")

    tpl = TPL.read_text(encoding="utf-8")
    html = tpl.replace("__PAYLOAD__", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    out = ROOT / f"自选股日报_v2_{payload['date'].replace('-', '')}.html"
    out.write_text(html, encoding="utf-8")
    print(f"written: {out} ({out.stat().st_size/1024:.1f} KB)")
    print("groups:", [(g["name"], g["n"], g["mean"], g["median"], g["turn"], g["hot"], g["cold"]) for g in main_groups + extra_groups])
    print("strongest:", strongest["name"], strongest["median"], "| weakest:", weakest["name"], weakest["median"])
    print("yAnom:", len(y_anom), "| 3dAnom:", len(t_anom), "| margin:", msum, "| lhb matched:", len(matched))


if __name__ == "__main__":
    main()
