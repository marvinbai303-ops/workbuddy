# -*- coding: utf-8 -*-
"""Download daily PCF (text) for Shenzhen-listed active ETFs from SZSE official docs."""
import os, re, time, json, sys
import requests

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, "data", "pcf_raw", "szse")
os.makedirs(RAW, exist_ok=True)

CODES = ["158900", "158901", "158902", "158903", "158905", "158906", "158907", "158908", "158909"]
# trading days from 2026-11-23 through today (weekdays; holidays are skipped automatically)
from datetime import date, timedelta


def gen_dates(start=date(2026, 11, 23), end=None):
    end = end or date.today()
    out, d = [], start
    while d <= end:
        if d.weekday() < 5:
            out.append(d.strftime("%Y%m%d"))
        d += timedelta(days=1)
    return out


DATES = gen_dates()

HEAD = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
        "Referer": "https://www.szse.cn/disclosure/fund/currency/index.html"}


def parse_szse_pcf(text, code, date):
    """Parse SZSE PCF plain text into normalized dict."""
    lines = [l.rstrip() for l in text.splitlines()]
    info = {"code": code, "date": date, "market": "SZ", "components": []}
    # summary fields
    for l in lines:
        if "基金份额净值" in l:
            m = re.search(r"([\d\.\-]+)\s*元", l)
            if m: info["nav"] = float(m.group(1))
        if "最小申购、赎回单位资产净值" in l:
            m = re.search(r"([\d\.\-]+)\s*元", l)
            if m: info["nav_per_cu"] = float(m.group(1))
        if "最小申购、赎回单位：" in l or "最小申购、赎回单位:" in l:
            m = re.search(r"([\d,]+)\s*份", l)
            if m: info["creation_unit"] = int(m.group(1).replace(",", ""))
        if "现金差额" in l and "预估" not in l:
            m = re.search(r"(-?[\d\.]+)\s*元", l)
            if m: info["cash_component"] = float(m.group(1))
        if "预估现金差额" in l:
            m = re.search(r"(-?[\d\.]+)\s*元", l)
            if m: info["est_cash"] = float(m.group(1))
        if "现金替代比例上限" in l:
            m = re.search(r"([\d\.]+)%", l)
            if m: info["max_cash_ratio"] = float(m.group(1)) / 100
        if "全部申购赎回组合证券只数" in l:
            m = re.search(r"(\d+)\s*只", l)
            if m: info["record_num"] = int(m.group(1))
    # components: lines after 组合信息内容
    started = False
    pat = re.compile(r"^\s*(\d{6})\s+(.+?)\s{1,}([\d,]+)\s+(允许|必须|禁止)\s+(.*)$")
    for l in lines:
        if "组合信息内容" in l:
            started = True
            continue
        if not started:
            continue
        m = pat.match(l)
        if not m:
            continue
        scode, name, qty, flag, rest = m.groups()
        if scode == "159900":  # cash substitute row
            info["cash_row"] = {"subst_cash": rest.strip()}
            continue
        # rest: 申购保证金率 赎回保证金率 申购替代金额 赎回替代金额 挂牌市场 ...
        nums = re.findall(r"-?[\d,]+\.?\d*%?", rest)
        pct = [x for x in nums if x.endswith("%")]
        prem = pct[0] if len(pct) > 0 else ""
        disc = pct[1] if len(pct) > 1 else ""
        plain = [x for x in nums if not x.endswith("%")]
        # first two plain usually 申购替代金额 / 赎回替代金额
        amts = plain[:2] if len(plain) >= 2 else plain
        info["components"].append({
            "code": scode, "name": name.strip(), "qty": int(qty.replace(",", "")),
            "flag": flag, "premium": prem, "discount": disc,
            "subst_cash": amts[0] if amts else "0", "redeem_cash": amts[1] if len(amts) > 1 else "0",
        })
    return info


def main():
    sess = requests.Session()
    sess.headers.update(HEAD)
    total, ok = 0, 0
    for code in CODES:
        for d in DATES:
            total += 1
            fn = os.path.join(RAW, f"{code}_{d}.txt")
            if not (os.path.exists(fn) and os.path.getsize(fn) > 3000):
                url = f"https://reportdocs.static.szse.cn/files/text/etf/ETF{code}{d}.txt"
                try:
                    r = sess.get(url, timeout=25)
                    if r.status_code == 200 and len(r.content) > 3000:
                        open(fn, "wb").write(r.content)
                    else:
                        print("MISS", code, d, r.status_code, len(r.content))
                except Exception as e:
                    print("ERR", code, d, repr(e)[:80])
                    continue
            try:
                raw = open(fn, "rb").read()
                try:
                    text = raw.decode("gbk")
                except Exception:
                    text = raw.decode("gb18030", "ignore")
                info = parse_szse_pcf(text, code, d)
                if len(info["components"]) < 10:
                    print("SHORT", code, d, len(info["components"]))
                else:
                    ok += 1
            except Exception as e:
                print("PARSE ERR", code, d, repr(e)[:80])
    print(f"done {ok}/{total}")


if __name__ == "__main__":
    main()
