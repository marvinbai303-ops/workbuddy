# -*- coding: utf-8 -*-
"""Normalize raw PCF files into data/pcf/<code>/<date>.json"""
import os, json, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_szse_pcf as sz
import fetch_sse_pcf as sh

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "data", "pcf")
os.makedirs(OUT, exist_ok=True)

DATES = sz.DATES
SZ_CODES = sz.CODES
SH_FULL = ["581000", "581010", "581020", "581030", "581050", "581070", "581090"]
SH_LATEST_ONLY = ["581060", "581080"]
SOURCES = {
    "581000": "摩根基金官网 PCF XML", "581010": "汇添富基金官网 PCF XML", "581020": "华安基金官网 PCF XML",
    "581030": "华夏基金官网 PCF 查询接口", "581050": "易方达基金官网 PCF 查询接口", "581070": "平安基金官网 PCF 查询接口",
    "581090": "华泰柏瑞基金官网 PCF 页面", "581060": "上交所 ETF 申购赎回清单（最新）", "581080": "上交所 ETF 申购赎回清单（最新）",
}


def save(code, date, info):
    info["code"] = code
    info["date"] = date
    info["source"] = SOURCES.get(code, "")
    # normalize numeric fields
    d = os.path.join(OUT, code)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, f"{date}.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False)


def main():
    cov = {}
    for code in SZ_CODES:
        n = 0
        for date in DATES:
            fn = os.path.join(sz.RAW, f"{code}_{date}.txt")
            raw = open(fn, "rb").read()
            try:
                text = raw.decode("gbk")
            except Exception:
                text = raw.decode("gb18030", "ignore")
            info = sz.parse_szse_pcf(text, code, date)
            if info["components"]:
                save(code, date, info)
                n += 1
        cov[code] = n
    for code in SH_FULL:
        fn = sh.FETCHERS[code]
        n = 0
        for date in DATES:
            try:
                info = fn(code, date)
                if str(info.get("date")) != date:
                    print("date mismatch, skip", code, date, info.get("date"))
                    continue
                save(code, date, info)
                n += 1
            except Exception as e:
                print("ERR", code, date, repr(e)[:120])
        cov[code] = n
    for code in SH_LATEST_ONLY:
        info = sh.fetch_sse_official(code, DATES[-1])
        d_latest = str(info.get("date") or DATES[-1])
        save(code, d_latest, info)
        cov[code] = 1
    print(json.dumps(cov, ensure_ascii=False, indent=1))
    # Summary stats
    total = 0
    for code, n in cov.items():
        total += n
    print("total normalized PCF:", total)


if __name__ == "__main__":
    main()
