#!/usr/bin/env python3
"""
自选股日报构建脚本 v3（2026-12-25 数据 / 2026-12-26 改版）
- R1：生成前调用妙想自选接口刷新最新自选清单（--no-refresh 可跳过）
- 六组：科技/制造/周期/消费/医药/金融地产；组内展示 等权/中位/涨跌最大个股/换手率及10-20-60日分位/创近一年新高比例
- 阈值：单日|涨跌|>8%、振幅>12%、换手≥10%、融资净买入占成交额≥5%（量比取消）；三日累计|涨跌|>20% 或 三日振幅>30%
- 融资表按占成交额降序；股债利差五年周频图（±1σ/±2σ）
用法：python3 build_v3.py [--no-refresh]
"""
import json, re, os, subprocess, sys, statistics as st
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
SKILL = Path.home() / ".workbuddy/skills/mx-zixuan/mx_zixuan.py"
RAW = HERE / "mx_zixuan_我的自选股列表_raw.json"
TPL = HERE / "template_v3.html"

GROUPS = {
    "tech": "科技组（TMT）", "mfg": "制造组", "cyc": "周期组", "cons": "消费组",
    "pharma": "医药组", "fin": "金融地产", "ungrouped": "未分组",
}
THEMES = {
    "compute": "AI算力·光通信", "semi": "半导体设备·材料", "pharma": "医药生物", "gold": "黄金·有色",
    "consumer": "消费·出口", "robot": "锂电·机器人·软件", "finance": "金融·地产", "defense": "军工·船舶",
    "ungrouped": "未分组",
}
SIX_GROUPS = ["tech", "mfg", "cyc", "cons", "pharma", "fin"]
REPORT_DATE = "2026-12-31"  # 交易日 D（09:00 批次取上一交易日收盘）

# ---------- R1b：未归类标的按“申万行业分类 + 主营业务”自动归组 ----------
# 申万一级行业 → 六组（默认规则；个股已有 mapping.json 记录时不覆盖）
SW_L1_GROUP = {
    "电子": "tech", "计算机": "tech", "通信": "tech", "传媒": "tech",
    "电力设备": "mfg", "机械设备": "mfg", "国防军工": "mfg", "汽车": "mfg", "环保": "mfg",
    "有色金属": "cyc", "钢铁": "cyc", "煤炭": "cyc", "石油石化": "cyc", "基础化工": "cyc",
    "建筑材料": "cyc", "公用事业": "cyc", "交通运输": "cyc",
    "食品饮料": "cons", "家用电器": "cons", "纺织服饰": "cons", "美容护理": "cons", "商贸零售": "cons",
    "社会服务": "cons", "轻工制造": "cons", "农林牧渔": "cons",
    "医药生物": "pharma",
    "银行": "fin", "非银金融": "fin", "房地产": "fin", "建筑装饰": "fin", "综合": "fin",
}
# 主题判定关键词（在申万二级/三级 + 主营业务 + 证券简称上匹配）
SEMI_KW = ("半导体设备", "半导体材料", "集成电路封测", "封测", "刻蚀", "薄膜沉积", "光刻", "量测",
           "检测设备", "清洗设备", "离子注入", "探针台", "分选机", "测试机", "电子特气", "电子化学品",
           "光刻胶", "硅片", "靶材", "封装基板", "半导体零部件")
COMPUTE_KW = ("光模块", "光通信", "光器件", "光芯片", "光纤", "算力", "服务器", "存储", "芯片设计",
              "数字芯片", "交换机", "PCB", "覆铜板", "液冷", "铜连接", "光学元件", "视觉")


def classify_sw(rec):
    """按申万一级 → 组，按申万二/三级行业 + 主营业务 → 主题。返回 (group, theme)。"""
    l1, l2, l3 = rec.get("sw_l1", ""), rec.get("sw_l2", ""), rec.get("sw_l3", "")
    mb = rec.get("main_business") or ""
    text = " ".join([l2, l3, mb, rec.get("name", "")])
    group = SW_L1_GROUP.get(l1)
    if not group:
        return None, None
    if l1 == "医药生物":
        theme = "pharma"
    elif group == "fin":
        theme = "finance"
    elif l1 == "国防军工":
        theme = "defense"
    elif group == "cons":
        theme = "consumer"
    elif l1 in ("有色金属", "钢铁", "煤炭", "石油石化", "建筑材料"):
        theme = "gold"
    elif l1 == "基础化工":
        theme = "semi" if ("电子化学品" in text or "电子气体" in mb or "半导体" in mb) else "gold"
    elif l1 in ("电子", "通信"):
        if any(k in text for k in SEMI_KW):
            theme = "semi"
        elif l1 == "电子" and l2 == "半导体" and not any(k in text for k in COMPUTE_KW):
            theme = "semi"
        else:
            theme = "compute"
    elif l1 in ("计算机", "传媒"):
        theme = "robot"          # 软件 / IT 服务归入“锂电·机器人·软件”
    elif l1 == "电力设备":
        theme = "semi" if ("半导体" in mb or "电源" in l3) else "robot"
    elif l1 == "环保":
        theme = "robot"
    elif l1 == "机械设备":
        if any(k in text for k in ("半导体", "激光", "面板", "锂电设备", "检测", "量测", "仪器")):
            theme = "semi"
        elif any(k in text for k in ("工具", "手工具")):
            theme = "consumer"
        else:
            theme = "robot"
    elif l1 == "汽车":
        theme = "robot"
    else:
        theme = "gold"
    return group, theme


def auto_classify(snap, mapping, report_date):
    """R1b：读取自选清单后，对未在 mapping.json 归类的标的按申万行业分类 + 主业自动归组，并写回 mapping.json。"""
    p = HERE / "sw_industry.json"
    sw = json.loads(p.read_text(encoding="utf-8")).get("stocks", {}) if p.exists() else {}
    logp = HERE / "auto_classified.json"
    log = json.loads(logp.read_text(encoding="utf-8")) if logp.exists() else {}
    out, changed = [], False
    for code, s in snap.items():
        mp = mapping.get(code)
        if mp and mp.get("group") in SIX_GROUPS:
            continue
        rec = sw.get(code)
        grp, thm = classify_sw(rec) if rec else (None, None)
        if not grp:
            mapping[code] = dict(group="ungrouped", theme="ungrouped")
            print(f"[R1b] WARN {code} {s['name']} 无申万行业缓存，暂列未分组；请在 sw_industry.json 补录后重跑")
            continue
        mapping[code] = dict(group=grp, theme=thm, auto=True, sw_l1=rec.get("sw_l1"), sw_l2=rec.get("sw_l2"),
                             sw_l3=rec.get("sw_l3"), main_business=rec.get("main_business"),
                             classify_source=rec.get("source", "iFinD"), classified_at=rec.get("date"))
        changed = True
        item = dict(code=code, name=s["name"], group=grp, groupName=GROUPS[grp], theme=thm, themeName=THEMES[thm],
                    sw=f"{rec.get('sw_l1')}/{rec.get('sw_l2')}/{rec.get('sw_l3')}",
                    main_business=rec.get("main_business"), source=rec.get("source", "iFinD"))
        out.append(item)
        log.setdefault(report_date, {})[code] = item
        print(f"[R1b] 自动归类 {code} {s['name']}：申万 {item['sw']} → {GROUPS[grp]} / {THEMES[thm]}")
    if changed:
        (HERE / "mapping.json").write_text(json.dumps(mapping, ensure_ascii=False, indent=1), encoding="utf-8")
        logp.write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
    # 同日重跑（mapping 已写回）：把当日已自动归类的条目一并返回，保证页内提示幂等
    seen = {x["code"] for x in out}
    for code, item in log.get(report_date, {}).items():
        if code not in seen and code in snap:
            out.append(item)
    return out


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
    sp = HERE / f"snapshot_{REPORT_DATE[5:7]}{REPORT_DATE[8:10]}.json"
    if sp.exists():
        return json.loads(sp.read_text(encoding="utf-8"))
    d = json.loads(RAW.read_text(encoding="utf-8"))
    dl = d["data"]["allResults"]["result"]["dataList"]
    out = {}
    for r in dl:
        code = r["SECURITY_CODE"]
        c = val(r.get("CHG"))
        s = dict(code=code, name=r["SECURITY_SHORT_NAME"], mkt=r.get("MARKET_SHORT_NAME"),
                 price=val(r.get("NEWEST_PRICE")), chg=c,
                 high=val(pick(r, "PEAK_PRICE")), low=val(pick(r, "BOTTOM_PRICE")),
                 turn=val(pick(r, "TURNOVER_RATE")), lb=val(pick(r, "LIANGBI")),
                 amt=val(pick(r, "TRADING_VOLUMES")), pe=val(pick(r, "PE_D")), pb=val(pick(r, "_PB")),
                 mcap=val(pick(r, "TOAL_MARKET_VALUE")), fcap=val(pick(r, "CIRCULATION_MARKET_VALUE")))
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


def sync_meta(stocks, payload):
    """构建结束后把最新样本写回 watchlist_meta.json（供下一交易日计算“较上次新增/剔除”）。"""
    p = HERE / "watchlist_meta.json"
    try:
        meta = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        meta = {"source": "mx_zixuan", "themes": THEMES, "stocks": []}
    old = {x["code"]: x for x in meta.get("stocks", [])}
    rows = []
    for s in stocks:
        if s["code"] in old:
            rec = old[s["code"]]
            rec.update(name=s["name"], theme=s["theme"], themeName=s["themeName"], group=s["group"], groupName=s["groupName"])
        else:
            rec = {k: s.get(k) for k in ["code", "name", "mkt", "price", "chg", "high", "low", "turn", "lb", "pe", "pb", "mcap", "fcap", "amp"]}
            rec.update(vol=None, theme=s["theme"], themeName=s["themeName"], group=s["group"], groupName=s["groupName"], short=None)
        rows.append(rec)
    meta.update(date=payload["date"], weekday=payload["weekday"], stocks=rows)
    p.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    if "--no-refresh" not in sys.argv:
        refresh_watchlist()

    snap = parse_snapshot()
    mapping = json.loads((HERE / "mapping.json").read_text(encoding="utf-8"))
    hist3 = json.loads((HERE / "history_3d.json").read_text(encoding="utf-8"))
    margin = json.loads((HERE / "margin_1231.json").read_text(encoding="utf-8"))
    idxdata = json.loads((HERE / "indices.json").read_text(encoding="utf-8"))
    lhb = json.loads((HERE / "lhb_1231.json").read_text(encoding="utf-8"))["data"]
    feat_all = json.loads((HERE / "stock_features.json").read_text(encoding="utf-8"))
    feats, three_all = feat_all["features"], feat_all["three"]
    bond = json.loads((HERE / "bond_history.json").read_text(encoding="utf-8"))

    old_codes = set()
    try:
        old_codes = {x["code"] for x in json.loads((HERE / "watchlist_meta.json").read_text(encoding="utf-8"))["stocks"]}
    except Exception:
        pass
    added = [c for c in snap if c not in old_codes]
    # 同日重跑幂等：首次构建记录“较上次新增”，后续同日重跑沿用（sync_meta 已把 meta 更新为当日样本）
    dp = HERE / "report_deltas.json"
    dlog = json.loads(dp.read_text(encoding="utf-8")) if dp.exists() else {}
    if REPORT_DATE in dlog:
        added = [c for c in dlog[REPORT_DATE] if c in snap]
    else:
        dlog[REPORT_DATE] = added
        dp.write_text(json.dumps(dlog, ensure_ascii=False, indent=1), encoding="utf-8")
    # R1b：未归类标的按申万行业分类 + 主业自动归组（不再写死个股，不再默认落“未分组”）
    auto_cls = auto_classify(snap, mapping, REPORT_DATE)

    stocks = []
    for code, s in snap.items():
        mp = mapping[code]
        s["group"], s["groupName"] = mp.get("group", "ungrouped"), GROUPS.get(mp.get("group", "ungrouped"), "未分组")
        s["theme"], s["themeName"] = mp.get("theme", "ungrouped"), THEMES.get(mp.get("theme", "ungrouped"), "未分组")
        s["auto"] = bool(mp.get("auto"))
        s["sw"] = "/".join(x for x in [mp.get("sw_l1"), mp.get("sw_l2"), mp.get("sw_l3")] if x) or None
        ft = feats.get(code, {})
        s["turnPct"] = ft.get("turnPct") or {"10": None, "20": None, "60": None}
        s["newHigh"] = ft.get("newHigh")
        s["covered"] = ft.get("covered", False)
        th = three_all.get(code, {})
        if "cum3" in th:
            s["cum3"] = th["cum3"]
        else:
            h = hist3.get(code, [])
            cum, ok = 1.0, bool(h)
            for r in h:
                if r["chg"] is None:
                    ok = False; break
                cum *= 1 + r["chg"] / 100
            s["cum3"] = round((cum - 1) * 100, 2) if ok else None
        s["amp3"] = th.get("amp3")
        s["hist"] = hist3.get(code, [])
        # 单日触发（量比取消）：|涨跌|>8% · 振幅>12% · 换手≥10%
        fl = []
        if s["chg"] is not None:
            if s["chg"] > 8: fl.append(["涨幅>8%", "up"])
            if s["chg"] < -8: fl.append(["跌幅>8%", "dn"])
        if s["amp"] is not None and s["amp"] > 12: fl.append(["振幅>12%", "a"])
        if s["turn"] is not None and s["turn"] >= 10: fl.append(["换手≥10%", "t"])
        s["flags"] = fl
        # 三日触发：|三日累计|>20% 或 三日振幅>30%
        s["tflag"] = bool((s["cum3"] is not None and abs(s["cum3"]) > 20) or (s["amp3"] is not None and s["amp3"] > 30))
        # 融资
        m = margin.get(code, {})
        amt24 = next((r["amt"] for r in s["hist"] if r["date"] == "2026-12-31"), None)
        net_yi = (m["buy"] - m["repay"]) if m.get("buy") is not None else None
        s["margin"] = dict(has=net_yi is not None,
                           net=round(net_yi * 10000, 0) if net_yi is not None else None,
                           ratio=round(net_yi / amt24 * 100, 2) if (net_yi is not None and amt24) else None,
                           balance=m.get("balance"),
                           balRatio=round(m["balance"] / m["fcap"] * 100, 2) if (m.get("balance") and m.get("fcap")) else None,
                           amt24=amt24, date=m.get("date","2026-12-31"))
        stocks.append(s)

    def gstat(key):
        sub = sorted([s for s in stocks if s["group"] == key], key=lambda x: (x["chg"] if x["chg"] is not None else -999), reverse=True)
        yes = [s for s in sub if s["chg"] is not None]
        cov = [s for s in sub if s["covered"]]
        return dict(key=key, name=GROUPS[key], n=len(sub),
                    mean=mean([s["chg"] for s in sub]), median=median([s["chg"] for s in sub]),
                    turn=median([s["turn"] for s in sub]),
                    hot=sum(1 for s in sub if s["chg"] is not None and s["chg"] > 8),
                    cold=sum(1 for s in sub if s["chg"] is not None and s["chg"] < -8),
                    up=sum(1 for s in sub if s["chg"] and s["chg"] > 0),
                    down=sum(1 for s in sub if s["chg"] is not None and s["chg"] < 0),
                    top=dict(name=yes[0]["name"], code=yes[0]["code"], chg=yes[0]["chg"]) if yes else None,
                    bottom=dict(name=yes[-1]["name"], code=yes[-1]["code"], chg=yes[-1]["chg"]) if yes else None,
                    p10=median([s["turnPct"].get("10") for s in sub]),
                    p20=median([s["turnPct"].get("20") for s in sub]),
                    p60=median([s["turnPct"].get("60") for s in sub]),
                    nh=sum(1 for s in cov if s["newHigh"]), nhBase=len(cov), nhLess=len(sub) - len(cov))

    main_groups = [gstat(k) for k in ["tech", "mfg", "cyc", "cons", "pharma", "fin"]]
    extra_groups = [gstat("ungrouped")] if any(s["group"] == "ungrouped" for s in stocks) else []

    theme_stats = []
    for k, name in THEMES.items():
        sub = [s for s in stocks if s["theme"] == k]
        if sub:
            theme_stats.append(dict(key=k, name=name, n=len(sub), mean=mean([s["chg"] for s in sub]),
                                    median=median([s["chg"] for s in sub])))
    ts = sorted([t for t in theme_stats if t["n"] >= 2], key=lambda x: x["median"])
    weakest, strongest = ts[0], ts[-1]

    y_anom = sorted([s for s in stocks if s["flags"]], key=lambda x: x["chg"])
    t_anom = sorted([s for s in stocks if s["tflag"]], key=lambda x: (x["cum3"] if x["cum3"] is not None else 0))
    amp_sorted = sorted([s for s in stocks if s["amp3"] is not None], key=lambda x: x["amp3"], reverse=True)
    near = dict(amp=dict(name=amp_sorted[0]["name"], code=amp_sorted[0]["code"], amp3=amp_sorted[0]["amp3"], cum3=amp_sorted[0]["cum3"]) if amp_sorted else None)

    def mkey(s):
        r = s["margin"]["ratio"]
        return (1, 0) if r is None else (0, -r)   # 降序，无数据置底

    mrows = sorted(stocks, key=mkey)
    has_m = [s for s in stocks if s["margin"]["has"]]
    msum = dict(n=len(stocks), has=len(has_m), missing=len(stocks) - len(has_m),
                net_total_yi=round(sum(s["margin"]["net"] for s in has_m) / 10000, 2),
                buyers=sum(1 for s in has_m if s["margin"]["net"] > 0),
                sellers=sum(1 for s in has_m if s["margin"]["net"] < 0), date="2026-12-31（沪市）/ 12-30（深市）")

    codes = set(snap)
    matched = {it["ticker"]: it for it in lhb["stock_items"] if it["ticker"] in codes}
    lhb_sum = dict(date=lhb["trade_date"], total_stocks=lhb.get("stock_count"),
                   total_items=lhb.get("count"), matched=list(matched.values()))

    payload = dict(date=REPORT_DATE, weekday="周四", n=len(stocks),
                   groups=main_groups, extraGroups=extra_groups, autoClassified=auto_cls,
                   themes=sorted(theme_stats, key=lambda x: x["median"]), strongest=strongest, weakest=weakest,
                   stocks=stocks, yAnom=[s["code"] for s in y_anom], tAnom=[s["code"] for s in t_anom], tNear=near,
                   marginRows=[s["code"] for s in mrows], marginSummary=msum,
                   lhb=lhb_sum, indices=idxdata["indices"], bond=idxdata["bond"],
                   bondHist=dict(date=bond["date"], freq=bond["freq"], points=bond["points"], stats=bond["stats"]),
                   deltas=dict(added=[dict(code=c, name=snap[c]["name"]) for c in added]))
    (HERE / "report_data.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    sync_meta(stocks, payload)

    tpl = TPL.read_text(encoding="utf-8")
    html = tpl.replace("__PAYLOAD__", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    out_name = f"自选股日报_v3_{payload['date'].replace('-', '')}.html"
    if "--test-batch" in sys.argv:
        html = html.replace('<div class="eyebrow">DAILY WATCHLIST BRIEF · v3</div>',
                            '<div class="eyebrow">DAILY WATCHLIST BRIEF · v3 · 09:00 批次测试 · 融资未更新</div>', 1)
        html = html.replace('<div class="callout ok" style="margin-top:12px;">',
                            '<div class="callout info" style="margin-top:12px;"><span class="tagline">批次测试</span>这是每个交易日 09:00 批次的真实数据测试版：样本经 R1 妙想接口刷新；行情/指数/股债利差为最新已取真实数据；<b>融资融券按要求未更新，沿用 12-24 数据日</b>；公告/卖方/知识星球/日历仍为占位示例。定稿规则与排程见页面 §R / §06。</div>\n<div class="callout ok" style="margin-top:12px;">', 1)
        out_name = "自选股日报_0900批次测试_20261226.html"
    out = ROOT / out_name
    out.write_text(html, encoding="utf-8")
    print(f"written: {out} ({out.stat().st_size/1024:.1f} KB)")
    for g in main_groups:
        print(g["name"], g["n"], g["mean"], g["median"], g["turn"], g["top"]["name"], g["top"]["chg"], g["bottom"]["name"], g["bottom"]["chg"], "tp", g["p10"], g["p20"], g["p60"], "NH", g["nh"], "/", g["nhBase"], "less", g["nhLess"])
    print("yAnom", len(y_anom), "tAnom", len(t_anom), "margin", msum, "lhb", len(matched))
    print("strongest", strongest["name"], strongest["median"], "weakest", weakest["name"], weakest["median"])


if __name__ == "__main__":
    main()
