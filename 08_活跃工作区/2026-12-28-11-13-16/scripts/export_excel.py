# -*- coding: utf-8 -*-
"""Export weekly-first processed data to a formatted Excel workbook."""
import os, csv, json, shutil
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROC = os.path.join(BASE, "data", "processed")
OUT = os.path.join(BASE, "output")
os.makedirs(OUT, exist_ok=True)

master = json.load(open(os.path.join(BASE, "data", "funds", "master.json"), encoding="utf-8"))
FMAP = {f["code"]: f for f in master["funds"]}
weekly_market = list(csv.DictReader(open(os.path.join(PROC, "weekly_market.csv"), encoding="utf-8")))
weekly_fund = list(csv.DictReader(open(os.path.join(PROC, "weekly_fund.csv"), encoding="utf-8")))
weekly_stock = json.load(open(os.path.join(PROC, "weekly_stock.json"), encoding="utf-8"))
holdings = json.load(open(os.path.join(PROC, "holdings_latest.json"), encoding="utf-8"))
fund_daily = list(csv.DictReader(open(os.path.join(PROC, "fund_daily.csv"), encoding="utf-8")))
market_daily = list(csv.DictReader(open(os.path.join(PROC, "market_daily.csv"), encoding="utf-8")))
market_event = list(csv.DictReader(open(os.path.join(PROC, "market_event.csv"), encoding="utf-8")))

HDR_FILL = PatternFill("solid", fgColor="16325C")
HDR_FONT = Font(color="FFFFFF", bold=True, size=10, name="PingFang SC")
BODY_FONT = Font(size=10, name="PingFang SC")
THIN = Side(style="thin", color="D9E0EA")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
ALT_FILL = PatternFill("solid", fgColor="F5F8FC")


def fnum(x):
    if x in ("", None):
        return None
    try:
        return float(x)
    except Exception:
        return None


def inum(x):
    v = fnum(x)
    return int(round(v)) if v is not None else None


def write_sheet(wb, title, headers, rows, widths, num_formats=None, freeze="A2"):
    ws = wb.create_sheet(title)
    ws.append(headers)
    for c in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=c)
        cell.fill = HDR_FILL; cell.font = HDR_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = BORDER
    ws.row_dimensions[1].height = 32
    for r in rows:
        ws.append(r)
    for ri in range(2, ws.max_row + 1):
        for ci in range(1, len(headers) + 1):
            cell = ws.cell(row=ri, column=ci)
            cell.font = BODY_FONT; cell.border = BORDER
            if ri % 2 == 0:
                cell.fill = ALT_FILL
            if num_formats and ci - 1 < len(num_formats) and num_formats[ci - 1]:
                cell.number_format = num_formats[ci - 1]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = freeze
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{ws.max_row}"
    return ws


def wrange(r):
    return f"{r['start'][4:6]}-{r['start'][6:]} 至 {r['end'][4:6]}-{r['end'][6:]}"


def main():
    wb = Workbook(); wb.remove(wb.active)

    # ---------- 1 weekly market summary (with WoW deltas) ----------
    prev = None
    rows = []
    for r in weekly_market:
        aum, aum_chg, aum_prev = fnum(r["aum"]), fnum(r["aum_chg"]), fnum(r["aum_prev"])
        rates = {}
        for k in ("aum_chg", "shares_chg", "flow", "nav_effect", "amount", "avg_amount", "turnover", "buy", "sell",
                  "net", "new", "exit", "add", "cut", "turnover_est", "est_pos", "ret"):
            rates[k] = (fnum(r[k]) - prev[k]) if prev and fnum(r[k]) is not None and prev[k] is not None else None
        rows.append([
            r["label"], wrange(r), inum(r["n_days"]), "进行中" if inum(r["partial"]) else "完整周",
            aum_prev, aum, aum_chg, (aum_chg / aum_prev) if aum_prev else None,
            fnum(r["shares"]), fnum(r["shares_chg"]), fnum(r["flow"]), rates["flow"], fnum(r["nav_effect"]),
            fnum(r["ret"]), fnum(r["amount"]), rates["amount"], fnum(r["avg_amount"]), fnum(r["turnover"]),
            rates["turnover"], inum(r["new"]), inum(r["exit"]), inum(r["add"]), inum(r["cut"]),
            fnum(r["buy"]), fnum(r["sell"]), fnum(r["net"]), rates["net"], fnum(r["gross"]),
            fnum(r["turnover_est"]), rates["turnover_est"], fnum(r["est_pos"]), inum(r["adv"]), inum(r["dec"]), inum(r["n_funds"]),
        ])
        prev = {k: fnum(r[k]) for k in ("aum_chg", "shares_chg", "flow", "nav_effect", "amount", "avg_amount", "turnover",
                                        "buy", "sell", "net", "new", "exit", "add", "cut", "turnover_est", "est_pos", "ret")}
    headers = ["周次", "区间", "交易日数", "状态", "上周末规模(亿元)", "周末规模(亿元)", "周规模变化(亿元)", "规模变化率(%)",
               "周末份额(亿份)", "周份额变化(亿份)", "周申赎净流入(亿元,估)", "净流入环比(亿元)", "周净值贡献(亿元)",
               "周收益率(%)", "周成交额(亿元)", "成交额环比(亿元)", "周日均成交额(亿元)", "周换手率(%)", "换手率环比(pct)",
               "周度新进(个股次)", "周度剔除(个股次)", "周度增持(个股次)", "周度减持(个股次)", "周度估算买入(亿元)",
               "周度估算卖出(亿元)", "周度估算净买入(亿元)", "净买入环比(亿元)", "双边金额(亿元)", "周度单边换手(%,估)",
               "换手环比(pct)", "周末平均估算仓位(%)", "上涨基金数", "下跌基金数", "覆盖基金数"]
    fmts = [None, None, "0", None, "0.00", "0.00", "+0.00;-0.00;0.00", "+0.00%;-0.00%;0.00%", "0.00", "+0.00;-0.00;0.00",
            "+0.00;-0.00;0.00", "+0.00;-0.00;0.00", "+0.00;-0.00;0.00", "+0.00;-0.00;0.00", "0.00", "+0.00;-0.00;0.00",
            "0.00", "0.00", "+0.00;-0.00;0.00", "0", "0", "0", "0", "0.00", "0.00", "+0.00;-0.00;0.00", "+0.00;-0.00;0.00",
            "0.00", "0.00", "+0.00;-0.00;0.00", "0.00", "0", "0", "0"]
    write_sheet(wb, "周报总表", headers, rows,
                [7, 15, 8, 8, 13, 13, 13, 11, 12, 13, 15, 13, 12, 11, 12, 13, 13, 11, 12, 10, 10, 10, 10, 13, 13, 14, 12, 12, 13, 12, 13, 9, 9, 9], fmts)

    # ---------- 2 weekly fund scale & flows ----------
    prev_by_code = {}
    rows = []
    wm = {r["week"]: r for r in weekly_market}
    for r in weekly_fund:
        c = r["code"]; f = FMAP[c]; w = wm[r["week"]]
        aum, aum_chg = fnum(r["aum"]), fnum(r["aum_chg"])
        p = prev_by_code.get(c)
        df = lambda k: (fnum(r[k]) - p[k]) if p and fnum(r[k]) is not None and p[k] is not None else None
        rows.append([
            w["label"], wrange(w), inum(r["n_days"]), c, f["short"],
            fnum(r["aum_prev"]), aum, aum_chg, (aum_chg / fnum(r["aum_prev"])) if fnum(r["aum_prev"]) else None,
            fnum(r["shares"]), fnum(r["shares_chg"]), fnum(r["flow"]), df("flow"), fnum(r["nav_effect"]),
            fnum(r["ret"]), fnum(r["amount"]), df("amount"), fnum(r["avg_amount"]), fnum(r["turnover"]),
            df("turnover"), fnum(r["est_pos"]),
        ])
        prev_by_code[c] = {k: fnum(r[k]) for k in ("flow", "amount", "turnover")}
    write_sheet(wb, "基金周度规模资金",
                ["周次", "区间", "交易日数", "基金代码", "基金简称", "周初规模(亿元)", "周末规模(亿元)", "周规模变化(亿元)",
                 "规模变化率(%)", "周末份额(亿份)", "周份额变化(亿份)", "周申赎净流入(亿元,估)", "净流入环比(亿元)",
                 "周净值贡献(亿元)", "周收益率(%)", "周成交额(亿元)", "成交额环比(亿元)", "周日均成交额(亿元)",
                 "周换手率(%)", "换手率环比(pct)", "周末估算仓位(%)"],
                rows, [7, 15, 8, 9, 24, 13, 13, 13, 11, 12, 13, 15, 13, 12, 11, 12, 13, 13, 11, 12, 12],
                [None, None, "0", None, None, "0.00", "0.00", "+0.00;-0.00;0.00", "+0.00%;-0.00%;0.00%", "0.00",
                 "+0.00;-0.00;0.00", "+0.00;-0.00;0.00", "+0.00;-0.00;0.00", "+0.00;-0.00;0.00", "+0.00;-0.00;0.00",
                 "0.00", "+0.00;-0.00;0.00", "0.00", "0.00", "+0.00;-0.00;0.00", "0.00"])

    # ---------- 3 weekly fund rebalance ----------
    prev_by_code = {}
    rows = []
    for r in weekly_fund:
        c = r["code"]; f = FMAP[c]; w = wm[r["week"]]
        p = prev_by_code.get(c)
        dnet = (fnum(r["net"]) - p["net"]) if p and fnum(r["net"]) is not None and p["net"] is not None else None
        dto = (fnum(r["turnover_est"]) - p["turnover_est"]) if p and fnum(r["turnover_est"]) is not None and p["turnover_est"] is not None else None
        rows.append([
            w["label"], wrange(w), c, f["short"], inum(r["new"]), inum(r["exit"]), inum(r["add"]), inum(r["cut"]),
            fnum(r["buy"]), fnum(r["sell"]), fnum(r["net"]), dnet, fnum(r["gross"]), fnum(r["turnover_est"]), dto,
            fnum(r["est_pos"]),
        ])
        prev_by_code[c] = {"net": fnum(r["net"]), "turnover_est": fnum(r["turnover_est"])}
    write_sheet(wb, "基金周度调仓",
                ["周次", "区间", "基金代码", "基金简称", "周内新进", "周内剔除", "周内增持", "周内减持", "估算买入(亿元)",
                 "估算卖出(亿元)", "估算净买入(亿元)", "净买入环比(亿元)", "双边金额(亿元)", "单边换手(%,估)",
                 "换手环比(pct)", "周末估算仓位(%)"],
                rows, [7, 15, 9, 24, 9, 9, 9, 9, 12, 12, 13, 13, 12, 13, 13, 13],
                [None, None, None, None, "0", "0", "0", "0", "0.00", "0.00", "+0.00;-0.00;0.00", "+0.00;-0.00;0.00",
                 "0.00", "0.00", "+0.00;-0.00;0.00", "0.00"])

    # ---------- 4 weekly stock rebalance ----------
    rows = []
    for w in weekly_market:
        key = w["week"]
        for x in weekly_stock.get(key, []):
            rows.append([
                w["label"], wrange(w), x["s"], x["n"], fnum(x["net"]), fnum(x["buy"]), fnum(x["sell"]),
                x["nAdd"], x["nCut"], x["nNew"], x["nExit"], fnum(x["wChg"]), x["holders"], x.get("days"),
            ])
    write_sheet(wb, "个股周度调仓",
                ["周次", "区间", "股票代码", "股票简称", "周内净买入(亿元)", "周内买入(亿元)", "周内卖出(亿元)",
                 "增持基金数", "减持基金数", "新进基金数", "剔除基金数", "权重合计变化(pct)", "周末持有基金数", "活跃天数"],
                rows, [7, 15, 10, 12, 13, 12, 12, 10, 10, 10, 10, 13, 12, 9],
                [None, None, None, None, "+0.000;-0.000;0.000", "0.000", "0.000", "0", "0", "0", "0", "+0.000;-0.000;0.000", "0", "0"])

    # ---------- 5 latest holdings ----------
    pcf_date = max(h["pcf_date"] for h in holdings.values())
    md_last = f"{max(r['date'] for r in fund_daily)[4:6]}-{max(r['date'] for r in fund_daily)[6:]}"
    rows = []
    for f in master["funds"]:
        c = f["code"]; h = holdings.get(c)
        if not h:
            continue
        for it in sorted(h["items"], key=lambda z: -(z["weight"] or 0)):
            rows.append([c, f["short"], it["stock"], it["name"], it["qty"], it["price"], it["weight"], it["flag"], h["pcf_date"]])
    write_sheet(wb, f"最新持仓_{pcf_date[4:]}PCF",
                ["基金代码", "基金简称", "股票代码", "股票简称", "数量(股,每申赎单位)", f"收盘价(元,{md_last})", "估算权重(%)", "现金替代标志", "PCF日期"],
                rows, [9, 24, 9, 12, 18, 14, 12, 12, 11], [None, None, None, None, "0", "0.00", "0.000", None, None])

    # ---------- 6 appendix: daily fund metrics ----------
    rows = []
    for r in fund_daily:
        f = FMAP[r["code"]]
        rows.append([r["date"], r["code"], f["short"], fnum(r["aum"]), fnum(r["aum_chg"]), fnum(r["shares"]), fnum(r["shares_chg"]),
                     fnum(r["flow"]), fnum(r["nav_effect"]), fnum(r["nav"]), fnum(r["nav_chg"]), fnum(r["close"]),
                     fnum(r["premium"]), fnum(r["amount"]), fnum(r["turnover"]), fnum(r["ret_since_list"])])
    write_sheet(wb, "附_每日规模资金",
                ["日期", "代码", "简称", "规模(亿元)", "规模日变(亿元)", "份额(亿份)", "份额日变(亿份)", "申赎净流入(亿元,估)",
                 "净值贡献(亿元)", "单位净值", "净值涨跌(%)", "收盘价", "溢折价率(%)", "成交额(亿元)", "换手率(%)", "上市以来净值涨跌(%)"],
                rows, [10, 8, 24, 12, 13, 12, 13, 15, 12, 10, 11, 9, 11, 12, 10, 15],
                [None, None, None, "0.00", "+0.00;-0.00;0.00", "0.00", "+0.00;-0.00;0.00", "+0.00;-0.00;0.00", "+0.00;-0.00;0.00",
                 "0.0000", "+0.00;-0.00;0.00", "0.000", "+0.00;-0.00;0.00", "0.00", "0.00", "+0.00;-0.00;0.00"])

    # ---------- 7 appendix: daily rebalance summary ----------
    rows = []
    for m in market_daily:
        e = next((x for x in market_event if x["trade_date"] == m["date"]), None)
        rows.append([m["date"], fnum(m["aum"]), fnum(m["aum_chg"]), fnum(m["shares"]), fnum(m["shares_chg"]), fnum(m["flow"]),
                     fnum(m["nav_effect"]), fnum(m["amount"]), fnum(m["avg_nav_chg"]),
                     inum(e["new"]) if e else None, inum(e["exit"]) if e else None, inum(e["add"]) if e else None, inum(e["cut"]) if e else None,
                     fnum(e["buy"]) if e else None, fnum(e["sell"]) if e else None, fnum(e["net"]) if e else None,
                     fnum(e["avg_pos"]) if e else None, e["pcf_date"] if e else None])
    write_sheet(wb, "附_每日调仓汇总",
                ["交易日", "18只合计规模(亿元)", "规模日变(亿元)", "合计份额(亿份)", "份额日变(亿份)", "申赎净流入(亿元,估)",
                 "净值贡献(亿元)", "成交额(亿元)", "平均净值涨跌(%)", "新进", "剔除", "增持", "减持", "估算买入(亿元)",
                 "估算卖出(亿元)", "估算净买入(亿元)", "平均估算仓位(%)", "对应PCF披露日"],
                rows, [10, 16, 12, 13, 13, 15, 12, 12, 12, 7, 7, 7, 7, 13, 13, 14, 13, 13],
                [None, "0.00", "+0.00;-0.00;0.00", "0.00", "+0.00;-0.00;0.00", "+0.00;-0.00;0.00", "+0.00;-0.00;0.00",
                 "0.00", "+0.00;-0.00;0.00"] + [None] * 9)

    out = os.path.join(OUT, f"主动ETF规模与调仓数据_{pcf_date}.xlsx")
    wb.save(out)
    site_dir = os.path.join(BASE, "site")
    os.makedirs(site_dir, exist_ok=True)
    shutil.copyfile(out, os.path.join(site_dir, "active-etf-data.xlsx"))
    print("Excel written:", out, "| sheets:", wb.sheetnames)


if __name__ == "__main__":
    main()
