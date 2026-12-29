# -*- coding: utf-8 -*-
"""Download daily PCF for Shanghai-listed active ETFs.

Sources (official fund-company PCF disclosures, per-date):
  581000 摩根  : https://www.cifm.com/fund/ETF/HisXML/index_<yyyymmdd>.xml  (all funds of the manager)
  581010 汇添富: https://www.99fund.com/cgi-bin/fundproduct/EtfStockAction?function=DownLoad&fundId=581010&tradingDay=<yyyymmdd>&urlType=1
  581020 华安  : https://www.huaan.com.cn/etf/581020/etffiledownload.jsp?etffilename=etfd_581020_<yyyymmdd>.xml
  581030 华夏  : POST https://www.chinaamc.com/front/front/out/etf/tradeList
  581050 易方达: GET  https://api.efunds.com.cn/xcowch/front/etffund/baseinfo + stocklist
  581070 平安  : POST https://fund.pingan.com/servlet/EtfsgshAction
  581090 华泰柏瑞: GET https://www.huatai-pb.com/etf-web/etf/index?fundcode=581090&beginDate=<yyyy-mm-dd>
  581060 永赢  : GET https://owa.maxwealthfund.com/gateway/aresoft-product/etfFile/etfInfo?prdCode=581060&date=<yyyymmdd>
                （官网 ETF 文件信息接口，含历史各交易日；请求头 channel=pc_service、token=1）
  581080 招商  : GET https://www.cmfchina.com/ws-business-server/fund/getEtfSgshqd + getEtfStockList
                （官网前端同款 SM3/SM4 签名，见 scripts/cmf_api.py）
  另保留 SSE official download 作为最新一日交叉校验。
"""
import os, re, json, time, sys
import xml.etree.ElementTree as ET
import requests
from html import unescape

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cmf_api

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, "data", "pcf_raw", "sse")
os.makedirs(RAW, exist_ok=True)

from fetch_szse_pcf import DATES  # dynamic weekday list from 2026-11-23 through today

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
S = requests.Session()
S.headers.update({"User-Agent": UA})


def dstr(d):
    return f"{d[:4]}-{d[4:6]}-{d[6:]}"


def norm_date(x):
    return str(x or "").replace("-", "").replace("/", "").strip()[:8]


def num(x):
    if x is None:
        return None
    s = str(x).replace(",", "").replace("￥", "").replace("元", "").replace("%", "").strip()
    if s in ("", "-", "—", "不限制", "不设上限", "无", "不适用"):
        return None
    try:
        return float(s)
    except Exception:
        return None


def norm_flag(x):
    s = str(x or "").strip()
    if s in ("1", "允许", "A"):
        return "允许"
    if s in ("2", "必须", "M"):
        return "必须"
    if s in ("0", "禁止", "F"):
        return "禁止"
    return s


def parse_std_xml(text):
    """Parse SSE-standard ETFDefinition XML (汇添富 / 华安 / SSE official)."""
    root = ET.fromstring(text.encode("utf-8") if isinstance(text, str) else text)
    g = lambda tag: (root.findtext(tag) or "").strip()
    info = {
        "date": g("TradingDay"), "pretrade_date": g("PreTradingDay"),
        "creation_unit": num(g("CreationRedemptionUnit")),
        "nav": num(g("NAV")), "nav_per_cu": num(g("NAVperCU")),
        "cash_component": num(g("PreCashComponent")),
        "est_cash": num(g("EstimatedCashComponent")),
        "max_cash_ratio": num(g("MaxCashRatio")),
        "record_num": num(g("RecordNumber")),
        "components": [],
    }
    for c in root.iter("Component"):
        cg = lambda t: (c.findtext(t) or "").strip()
        info["components"].append({
            "code": cg("InstrumentID"), "name": cg("InstrumentName"),
            "qty": int(num(cg("Quantity")) or 0),
            "flag": norm_flag(cg("SubstitutionFlag")),
            "premium": num(cg("CreationPremiumRate")),
            "discount": num(cg("RedemptionDiscountRate")),
            "subst_cash": num(cg("SubstitutionCashAmount")),
        })
    return info


def fetch_jpm(code, d):
    """摩根: one XML per date containing all funds of the manager."""
    fn = os.path.join(RAW, f"jpm_{d}.xml")
    if not (os.path.exists(fn) and os.path.getsize(fn) > 50000):
        r = S.get(f"https://www.cifm.com/fund/ETF/HisXML/index_{d}.xml", timeout=30,
                  headers={"Referer": "https://www.cifm.com/fund/581000"})
        r.raise_for_status()
        open(fn, "wb").write(r.content)
    root = ET.parse(fn).getroot()
    info = {"components": []}
    found = False
    for c in root.find("info"):
        if c.attrib.get("fundid") == code:
            found = True
            info["date"] = c.attrib.get("tradingday", "").replace("-", "")
            info["pretrade_date"] = c.attrib.get("pretradingday", "").replace("-", "")
    if not found:
        raise ValueError("fund not found in jpm xml")
    kv = {}
    for c in root.find("pcfday"):
        if c.attrib.get("fundid") == code:
            kv[c.attrib.get("key")] = c.attrib.get("value")
    info["cash_component"] = num(kv.get("CASHCOMPONENT"))
    info["nav_per_cu"] = num(kv.get("NAVPERCU"))
    info["nav"] = num(kv.get("NAV"))
    info["est_cash"] = num(kv.get("ESTIMATECASHCOMPONENT"))
    info["max_cash_ratio"] = (num(kv.get("MAXCASHRATIO")) or 0) / 100 if kv.get("MAXCASHRATIO") else None
    info["creation_unit"] = num(kv.get("CREATIONREDEMPTIONUNIT"))
    info["record_num"] = num(str(kv.get("RECORDNUM", "")).replace("只", ""))
    for s in root.find("pcfstock"):
        if s.attrib.get("fundid") != code:
            continue
        info["components"].append({
            "code": s.attrib.get("stockcode", "").strip(),
            "name": s.attrib.get("stockshort", "").strip(),
            "qty": int(num(s.attrib.get("num")) or 0),
            "flag": norm_flag(s.attrib.get("tdbz")),
            "premium": num(s.attrib.get("yjbl")),
            "discount": num(s.attrib.get("zjbl")),
            "subst_cash": num(s.attrib.get("tdje")),
        })
    return info


def fetch_jtff(code, d):
    fn = os.path.join(RAW, f"jtff_{code}_{d}.xml")
    if not (os.path.exists(fn) and os.path.getsize(fn) > 10000):
        r = S.get("https://www.99fund.com/cgi-bin/fundproduct/EtfStockAction",
                  params={"function": "DownLoad", "fundId": code, "tradingDay": d, "urlType": "1"},
                  timeout=40, headers={"Referer": f"https://www.99fund.com/main/products/pofund/{code}/ETFlist.shtml"})
        r.raise_for_status()
        open(fn, "wb").write(r.content)
    raw = open(fn, "rb").read()
    text = raw.decode("utf-8", "ignore")
    info = parse_std_xml(text)
    # 汇添富 XML 中 SubstitutionFlag 为 1/2 数字，已由 norm_flag 处理；rate 为小数比例
    for c in info["components"]:
        # CreationPremiumRate given as decimal (0.1) for 汇添富 -> keep as ratio 0.1
        pass
    info["date"] = info["date"] or d
    return info


def fetch_huaan(code, d):
    fn = os.path.join(RAW, f"huaan_{code}_{d}.xml")
    if not (os.path.exists(fn) and os.path.getsize(fn) > 5000):
        r = S.get(f"https://www.huaan.com.cn/etf/{code}/etffiledownload.jsp",
                  params={"etffilename": f"etfd_{code}_{d}.xml"}, timeout=30,
                  headers={"Referer": f"https://www.huaan.com.cn/etf/{code}/sgshqd.jsp?querydate={dstr(d)}"})
        r.raise_for_status()
        open(fn, "wb").write(r.content)
    return parse_std_xml(open(fn, "rb").read().decode("utf-8", "ignore"))


def fetch_chinaamc(code, d):
    fn = os.path.join(RAW, f"chinaamc_{code}_{d}.json")
    if not (os.path.exists(fn) and os.path.getsize(fn) > 3000):
        r = S.post("https://www.chinaamc.com/front/front/out/etf/tradeList",
                   json={"fundCode": code, "queryDate": dstr(d), "instType": ""},
                   timeout=30, headers={"Referer": f"https://www.chinaamc.com/jgb/zszq/etfssqd/?type=new&fundcode={code}"})
        r.raise_for_status()
        open(fn, "wb").write(r.content)
    j = json.loads(open(fn, "rb").read().decode("utf-8", "ignore"))
    dd = j["data"]
    kv = {x["label"]: x["value"] for x in dd["firstContent"] + dd["secondContent"]}

    def pick(prefix):
        for k, v in kv.items():
            if k.startswith(prefix):
                return v
        return None
    info = {
        "date": dd.get("secondDate", "").replace("-", ""),
        "pretrade_date": dd.get("firstDate", "").replace("-", ""),
        "cash_component": num(pick("现金差额")),
        "nav_per_cu": num(pick("最小申购、赎回单位资产净值")),
        "nav": num(pick("基金份额净值")),
        "est_cash": num(pick("最小申购、赎回单位的预估现金部分")),
        "max_cash_ratio": (num(pick("现金替代比例上限")) or 0) / 100 if pick("现金替代比例上限") else None,
        "creation_unit": num(pick("最小申购、赎回单位")),
        "components": [],
    }
    for x in dd.get("stockResponseList") or []:
        info["components"].append({
            "code": x.get("stockCode", "").strip(), "name": x.get("stockName", "").strip(),
            "qty": int(num(x.get("shareNumber")) or 0),
            "flag": norm_flag(x.get("cashSubstitutionMark")),
            "premium": num(x.get("premiumPercentage")),
            "discount": num(x.get("discountPercentage")),
            "subst_cash": num(x.get("replaceAmount")),
        })
    return info


def fetch_efunds(code, d):
    fb = os.path.join(RAW, f"efunds_{code}_{d}_base.json")
    fs = os.path.join(RAW, f"efunds_{code}_{d}_stocks.json")
    hdr = {"Referer": f"https://www.efunds.com.cn/fund/{code}.shtml"}
    if not (os.path.exists(fb) and os.path.exists(fs)):
        p = {"fundCode": code, "tDate": dstr(d), "listType": "1"}
        rb = S.get("https://api.efunds.com.cn/xcowch/front/etffund/baseinfo", params=p, headers=hdr, timeout=30)
        rs = S.get("https://api.efunds.com.cn/xcowch/front/etffund/stocklist", params=p, headers=hdr, timeout=30)
        open(fb, "wb").write(rb.content)
        open(fs, "wb").write(rs.content)
    jb = json.loads(open(fb, "rb").read().decode("utf-8", "ignore"))
    js = json.loads(open(fs, "rb").read().decode("utf-8", "ignore"))
    mp = jb["data"]["map"]
    info = {
        "date": d,
        "pretrade_date": norm_date(mp.get("PRETRADINGDAY")),
        "nav": num(mp.get("NAV")), "nav_per_cu": num(mp.get("NAVPERCU")),
        "cash_component": num(mp.get("CASHCOMPONENT")),
        "est_cash": num(mp.get("ESTIMATECASHCOMPONENT")),
        "max_cash_ratio": num(mp.get("MAXCASHRATIO")),
        "creation_unit": num(mp.get("CREATIONREDEMPTIONUNIT")),
        "record_num": num(mp.get("RECORDNUM")),
        "components": [],
    }
    for x in js.get("data") or []:
        info["components"].append({
            "code": str(x.get("C_STOCKCODE", "")).strip(), "name": (x.get("C_STOCKSHORT") or "").strip(),
            "qty": int(num(x.get("L_NUMBER")) or 0),
            "flag": norm_flag(x.get("C_TDBZName") or x.get("C_TDBZ")),
            "premium": num(x.get("F_YJBL")), "discount": num(x.get("F_DISCOUNTRATIO")),
            "subst_cash": num(x.get("F_TDJE")),
        })
    return info


def fetch_pingan(code, d):
    fn = os.path.join(RAW, f"pingan_{code}_{d}.json")
    if not (os.path.exists(fn) and os.path.getsize(fn) > 3000):
        r = S.post("https://fund.pingan.com/servlet/EtfsgshAction", data={"fundcode": code, "tdate": d},
                   timeout=30, headers={"Referer": f"https://fund.pingan.com/main/peanutFinance/yingPeanut/fundDetailV2/{code}.shtml"})
        r.raise_for_status()
        open(fn, "wb").write(r.content)
    j = json.loads(open(fn, "rb").read().decode("utf-8", "ignore"))
    e = j["etfadv"]
    info = {
        "date": norm_date(e.get("tdate", d)), "pretrade_date": norm_date(e.get("pre_date", "")),
        "cash_component": num(e.get("yesterday_cash")), "nav": num(e.get("yesterday_nav")),
        "nav_per_cu": num(e.get("yesterday_cnetvalue")), "est_cash": num(e.get("estimate_cash")),
        "max_cash_ratio": (num(e.get("max_cash_ratio")) or 0) / 100 if e.get("max_cash_ratio") else None,
        "creation_unit": num(e.get("creation_redemption_unit")),
        "components": [],
    }
    for x in e.get("infodetail") or []:
        info["components"].append({
            "code": str(x.get("inter_code", "")).strip(), "name": (x.get("stock_name") or "").strip(),
            "qty": int(num(x.get("calcul_amount")) or 0), "flag": norm_flag(x.get("calcul_replace")),
            "premium": num(x.get("creation_premium_rate")), "discount": num(x.get("redemption_discount_rate")),
            "subst_cash": num(x.get("calcul_balance")),
        })
    return info


def fetch_huatai(code, d):
    fn = os.path.join(RAW, f"huatai_{code}_{d}.html")
    if not (os.path.exists(fn) and os.path.getsize(fn) > 30000):
        r = S.get("https://www.huatai-pb.com/etf-web/etf/index",
                  params={"fundcode": code, "beginDate": dstr(d)}, timeout=30)
        r.raise_for_status()
        open(fn, "wb").write(r.content)
    h = open(fn, "rb").read().decode("utf-8", "ignore")
    txt = re.sub(r"<script.*?</script>", "", h, flags=re.S)
    txt = unescape(re.sub(r"<[^>]+>", " ", txt))
    txt = re.sub(r"\s+", " ", txt)
    info = {"date": d, "components": []}
    m = re.search(r"最新公告日期\s*(\d{4}-\d{2}-\d{2})", txt)
    if m:
        info["date"] = m.group(1).replace("-", "")
    m = re.search(r"(\d{4}-\d{2}-\d{2})\s*日信息内容\s*现金差额\(单位：元\)\s*([\d,\.\-]+)", txt)
    if m:
        info["pretrade_date"] = m.group(1).replace("-", "")
        info["cash_component"] = num(m.group(2))
    m = re.search(r"最小申购、赎回单位资产净值\(单位：元\)\s*([\d,\.\-]+)", txt)
    if m: info["nav_per_cu"] = num(m.group(1))
    m = re.search(r"基金份额净值\(单位：元\)\s*([\d,\.\-]+)", txt)
    if m: info["nav"] = num(m.group(1))
    m = re.search(r"预估现金部分（单位：元）\s*([\d,\.\-]+)", txt)
    if m: info["est_cash"] = num(m.group(1))
    m = re.search(r"现金替代比例上限\s*([\d\.]+)%", txt)
    if m: info["max_cash_ratio"] = float(m.group(1)) / 100
    m = re.search(r"最小申购、赎回单位\(单位：份\)\s*([\d,\.]+)", txt)
    if m: info["creation_unit"] = num(m.group(1))
    # rows
    i = h.find("成份股信息内容")
    seg = h[i:] if i >= 0 else h
    for tr in re.findall(r'<tr align="center">(.*?)</tr>', seg, flags=re.S):
        tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, flags=re.S)
        if len(tds) < 9:
            continue
        scode = re.sub(r"<[^>]+>", "", tds[0]).strip()
        if not re.fullmatch(r"\d{6}", scode):
            continue
        sm = re.search(r'var\s+s\s*=\s*"(\d+)"', tds[3])
        fmap = {"0": "禁止", "1": "允许", "2": "必须", "3": "允许", "4": "必须", "5": "允许", "6": "必须", "7": "允许", "8": "必须"}
        flag = fmap.get(sm.group(1), "") if sm else re.sub(r"<[^>]+>", "", tds[3]).strip()
        info["components"].append({
            "code": scode, "name": re.sub(r"<[^>]+>", "", tds[1]).strip(),
            "qty": int(num(re.sub(r"<[^>]+>", "", tds[2])) or 0), "flag": flag,
            "premium": num(re.sub(r"<[^>]+>", "", tds[4])), "discount": num(re.sub(r"<[^>]+>", "", tds[5])),
            "subst_cash": num(re.sub(r"<[^>]+>", "", tds[6])),
        })
    return info


def fetch_sse_official(code, d):
    """SSE official download endpoint (only latest trading day is served)."""
    fn = os.path.join(RAW, f"sse_official_{code}_{d}.xml")
    if not (os.path.exists(fn) and os.path.getsize(fn) > 5000):
        r = S.get("https://query.sse.com.cn/etfDownload/downloadETF2Bulletin.do",
                  params={"fundCode": code}, timeout=30,
                  headers={"Referer": "https://www.sse.com.cn/disclosure/fund/etflist/"})
        r.raise_for_status()
        open(fn, "wb").write(r.content)
    raw = open(fn, "rb").read()
    info = parse_std_xml(raw.decode("utf-8", "ignore"))
    return info


def fetch_yongying(code, d):
    """永赢基金官网 ETF 文件信息接口：返回指定交易日的完整申赎清单（历史可查）。"""
    fn = os.path.join(RAW, f"yongying_{code}_{d}.json")
    if not (os.path.exists(fn) and os.path.getsize(fn) > 1000):
        r = S.get("https://owa.maxwealthfund.com/gateway/aresoft-product/etfFile/etfInfo",
                  params={"prdCode": code, "date": d}, timeout=40,
                  headers={"Referer": "https://www.maxwealthfund.com/", "Origin": "https://www.maxwealthfund.com",
                           "channel": "pc_service", "token": "1"})
        r.raise_for_status()
        j = r.json()
        if j.get("code") != "0000" or not (j.get("data") or {}).get("list"):
            raise ValueError(f"yongying empty: code={j.get('code')} msg={j.get('msg')}")
        open(fn, "wb").write(r.content)
        time.sleep(0.2)
    j = json.loads(open(fn, "rb").read().decode("utf-8"))
    dd = j["data"]
    info = {
        "date": norm_date(dd.get("tradyingDay")),
        "pretrade_date": norm_date(dd.get("preTradingDay") or dd.get("fundDate")),
        "creation_unit": num(dd.get("creationRedemptionUnit")),
        "nav": num(dd.get("foundNav")),
        "nav_per_cu": num(dd.get("navPerCu")),
        "cash_component": num(dd.get("preCashComponent")),
        "est_cash": num(dd.get("estimatedCashComponent")),
        "max_cash_ratio": num(dd.get("maxCashRatio")),
        "record_num": num(dd.get("recordNumber")),
        "components": [],
    }
    for x in dd["list"]:
        info["components"].append({
            "code": str(x.get("instrumentId", "")).strip(),
            "name": (x.get("instrumentName") or "").strip(),
            "qty": int(num(x.get("quantity")) or 0),
            "flag": norm_flag(x.get("substitutionFlag")),
            "premium": num(x.get("creationPremiumRate")),
            "discount": num(x.get("redemptionPremiumRate")),
            "subst_cash": num(x.get("substitutionCashAmount")),
        })
    return info


_CMF_FLAG = {"0": "禁止", "1": "允许", "2": "必须", "6": "必须"}


def fetch_cmf(code, d):
    """招商基金官网申赎清单接口（基本信息 + 成分股清单，前端同款 SM3/SM4 签名）。"""
    fb = os.path.join(RAW, f"cmf_{code}_{d}_base.json")
    fs = os.path.join(RAW, f"cmf_{code}_{d}_stocks.json")
    if not (os.path.exists(fb) and os.path.exists(fs)
            and os.path.getsize(fb) > 100 and os.path.getsize(fs) > 1000):
        base = cmf_api.get_sgshqd(code, d)
        stocks = cmf_api.get_stock_list(code, d)
        json.dump(base, open(fb, "w", encoding="utf-8"), ensure_ascii=False)
        json.dump(stocks, open(fs, "w", encoding="utf-8"), ensure_ascii=False)
    base = json.load(open(fb, encoding="utf-8"))
    stocks = json.load(open(fs, encoding="utf-8"))
    max_cash = num(base.get("maxCashtd"))
    info = {
        "date": norm_date(base.get("tradeDate")),
        "pretrade_date": norm_date(base.get("ptradeDate")),
        "creation_unit": num(base.get("minShdy")),
        "nav": num(base.get("shareValue")),
        "nav_per_cu": num(base.get("minUnitAssetval")),
        "cash_component": num(base.get("cashBalance")),
        "est_cash": num(base.get("ygcashBalance")),
        "max_cash_ratio": max_cash / 100 if max_cash is not None else None,
        "record_num": num(base.get("totalCombsecNum")),
        "components": [],
    }
    for x in stocks:
        flag = _CMF_FLAG.get(str(x.get("cashFlag", "")).strip(), str(x.get("cashFlag", "")).strip())
        sg = num(x.get("sgXjtd"))
        sh = num(x.get("shXjtd"))
        info["components"].append({
            "code": str(x.get("stockCode", "")).strip(),
            "name": (x.get("stockName") or "").strip(),
            "qty": int(num(x.get("stockNum")) or 0),
            "flag": flag,
            "premium": sg / 100 if sg is not None else None,
            "discount": sh / 100 if sh is not None else None,
            "subst_cash": num(x.get("tdAmount")),
        })
    return info


FETCHERS = {
    "581000": fetch_jpm, "581010": fetch_jtff, "581020": fetch_huaan, "581030": fetch_chinaamc,
    "581050": fetch_efunds, "581060": fetch_yongying, "581070": fetch_pingan, "581080": fetch_cmf,
    "581090": fetch_huatai,
}


def main():
    only = sys.argv[1:] or None
    log = []
    for code, fn in FETCHERS.items():
        if only and code not in only:
            continue
        ok, fail = 0, []
        for d in DATES:
            try:
                info = fn(code, d)
                if not info.get("components") or len(info["components"]) < 10:
                    fail.append((d, "no_components"))
                    continue
                if str(info.get("date", "")) != d:
                    fail.append((d, f"date_mismatch:{info.get('date')}"))
                    continue
                ok += 1
            except Exception as e:
                fail.append((d, repr(e)[:100]))
            time.sleep(0.05)
        msg = f"{code}: ok={ok}/{len(DATES)} fail={fail[:4]}"
        print(msg, flush=True)
        log.append(msg)
    # SSE official latest (12/28) for all 9 SSE funds
    for code in ["581000", "581010", "581020", "581030", "581050", "581060", "581070", "581080", "581090"]:
        if only and code not in only:
            continue
        if only and len(only) <= 2 and code not in FETCHERS:
            pass
        try:
            latest = DATES[-1]
            info = fetch_sse_official(code, latest)
            print(code, "SSE official latest:", info.get("date"), len(info.get("components", [])), "nav", info.get("nav"))
        except Exception as e:
            print(code, "SSE official ERR", repr(e)[:100])


if __name__ == "__main__":
    main()
