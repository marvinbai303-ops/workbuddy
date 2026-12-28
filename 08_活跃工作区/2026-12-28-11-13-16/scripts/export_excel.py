# -*- coding: utf-8 -*-
"""Export processed data to a formatted Excel workbook."""
import os, csv, json
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROC = os.path.join(BASE, "data", "processed")
OUT = os.path.join(BASE, "output")
os.makedirs(OUT, exist_ok=True)

master = json.load(open(os.path.join(BASE, "data", "funds", "master.json"), encoding="utf-8"))
FMAP = {f["code"]: f for f in master["funds"]}
fund_daily = list(csv.DictReader(open(os.path.join(PROC, "fund_daily.csv"), encoding="utf-8")))
market_daily = list(csv.DictReader(open(os.path.join(PROC, "market_daily.csv"), encoding="utf-8")))
fund_event = list(csv.DictReader(open(os.path.join(PROC, "rebalance_fund_daily.csv"), encoding="utf-8")))
market_event = list(csv.DictReader(open(os.path.join(PROC, "market_event.csv"), encoding="utf-8")))
stock_event = list(csv.DictReader(open(os.path.join(PROC, "rebalance_stock_daily.csv"), encoding="utf-8")))
holdings = json.load(open(os.path.join(PROC, "holdings_latest.json"), encoding="utf-8"))

HDR_FILL = PatternFill("solid", fgColor="16325C")
HDR_FONT = Font(color="FFFFFF", bold=True, size=10, name="PingFang SC")
BODY_FONT = Font(size=10, name="PingFang SC")
THIN = Side(style="thin", color="D9E0EA")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
ALT_FILL = PatternFill("solid", fgColor="F5F8FC")


def fnum(x):
    try:
        return float(x)
    except Exception:
        return None


def write_sheet(wb, title, headers, rows, widths, num_formats=None, freeze="A2"):
    ws = wb.create_sheet(title)
    ws.append(headers)
    for c in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=c)
        cell.fill = HDR_FILL; cell.font = HDR_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = BORDER
    ws.row_dimensions[1].height = 30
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


def main():
    wb = Workbook(); wb.remove(wb.active)
    # 1 latest snapshot
    last_date = max(r["date"] for r in fund_daily)
    latest_ev = max(r["trade_date"] for r in fund_event)
    pcf_date = max(r["pcf_date"] for r in fund_event)
    ld = {r["code"]: r for r in fund_daily if r["date"] == last_date}
    le = {r["code"]: r for r in fund_event if r["trade_date"] == latest_ev}
    rows = []
    for f in master["funds"]:
        c = f["code"]; d = ld[c]; e = le.get(c, {}); h = holdings.get(c, {})
        aum = fnum(d["aum"]); aum_chg = fnum(d["aum_chg"])
        prev = aum - aum_chg
        rows.append([c, f["short"], f["manager"], f["exchange"], f["style"], f["method"], f["benchmark"], "、".join(f["pm"]),
                     aum, aum_chg, (aum_chg / prev) if prev else None, fnum(d["shares"]), fnum(d["shares_chg"]), fnum(d["flow"]),
                     fnum(d["nav_effect"]), fnum(d["nav"]), fnum(d["nav_chg"]), fnum(d["close"]), fnum(d["premium"]),
                     fnum(d["amount"]), fnum(d["turnover"]), fnum(d["ret_since_list"]), h.get("n_stocks"), h.get("est_pos"),
                     h.get("top10_weight"), e.get("new"), e.get("exit"), e.get("add"), e.get("cut"),
                     fnum(e.get("buy")) if e else None, fnum(e.get("sell")) if e else None, fnum(e.get("net")) if e else None,
                     fnum(e.get("turnover_est")) if e else None])
    rows.sort(key=lambda r: -(r[8] or 0))
    headers = ["代码", "简称", "管理人", "交易所", "策略风格", "投资方法", "业绩比较基准", "基金经理", "最新规模(亿元)", "规模日变(亿元)",
               "规模日变(%)", "份额(亿份)", "份额日变(亿份)", "申赎净流入(亿元,估)", "净值贡献(亿元)", "单位净值", "净值日涨跌(%)",
               "收盘价", "溢折价率(%)", "成交额(亿元)", "换手率(%)", "上市以来净值涨跌(%)", "PCF持仓只数", "PCF估算仓位(%)",
               "前十大权重(%)", "12-25新进", "12-25剔除", "12-25增持", "12-25减持", "12-25估算买入(亿元)", "12-25估算卖出(亿元)",
               "12-25估算净买入(亿元)", "单边换手(%,估)"]
    fmts = [None]*8 + ["0.00", "+0.00;-0.00;0.00", "0.00%", "0.00", "+0.00;-0.00;0.00", "+0.00;-0.00;0.00", "+0.00;-0.00;0.00",
                       "0.0000", "+0.00%;-0.00%;0.00%", "0.000", "+0.00%;-0.00%;0.00%", "0.00", "0.00", "+0.00%;-0.00%;0.00%",
                       "0", "0.00", "0.00", "0", "0", "0", "0", "0.00", "0.00", "+0.00;-0.00;0.00", "0.00"]
    write_sheet(wb, "最新规模与资金", headers, rows, [8, 24, 12, 8, 9, 11, 20, 14] + [13]*25, fmts)

    # 2 daily fund metrics
    rows = []
    for r in fund_daily:
        f = FMAP[r["code"]]
        rows.append([r["date"], r["code"], f["short"], fnum(r["aum"]), fnum(r["aum_chg"]), fnum(r["shares"]), fnum(r["shares_chg"]),
                     fnum(r["flow"]), fnum(r["nav_effect"]), fnum(r["nav"]), fnum(r["nav_chg"]), fnum(r["close"]),
                     fnum(r["premium"]), fnum(r["amount"]), fnum(r["turnover"]), fnum(r["ret_since_list"])])
    write_sheet(wb, "每日规模资金_18只", ["日期", "代码", "简称", "规模(亿元)", "规模日变(亿元)", "份额(亿份)", "份额日变(亿份)", "申赎净流入(亿元,估)",
                                     "净值贡献(亿元)", "单位净值", "净值涨跌(%)", "收盘价", "溢折价率(%)", "成交额(亿元)", "换手率(%)", "上市以来净值涨跌(%)"],
                rows, [10, 8, 24, 12, 13, 12, 13, 15, 12, 10, 11, 9, 11, 12, 10, 15],
                [None, None, None, "0.00", "+0.00;-0.00;0.00", "0.00", "+0.00;-0.00;0.00", "+0.00;-0.00;0.00", "+0.00;-0.00;0.00",
                 "0.0000", "+0.00;-0.00;0.00", "0.000", "+0.00;-0.00;0.00", "0.00", "0.00", "+0.00;-0.00;0.00"])

    # 3 market daily summary
    rows = []
    for m in market_daily:
        e = next((x for x in market_event if x["trade_date"] == m["date"]), None)
        rows.append([m["date"], fnum(m["aum"]), fnum(m["aum_chg"]), fnum(m["shares"]), fnum(m["shares_chg"]), fnum(m["flow"]), fnum(m["nav_effect"]),
                     fnum(m["amount"]), fnum(m["avg_nav_chg"]),
                     int(e["new"]) if e else None, int(e["exit"]) if e else None, int(e["add"]) if e else None, int(e["cut"]) if e else None,
                     fnum(e["buy"]) if e else None, fnum(e["sell"]) if e else None, fnum(e["net"]) if e else None,
                     fnum(e["avg_pos"]) if e else None, e["pcf_date"] if e else None])
    write_sheet(wb, "每日调仓汇总", ["交易日", "18只合计规模(亿元)", "规模日变(亿元)", "合计份额(亿份)", "份额日变(亿份)", "申赎净流入(亿元,估)", "净值贡献(亿元)",
                                 "成交额(亿元)", "平均净值涨跌(%)", "新进", "剔除", "增持", "减持", "估算买入(亿元)", "估算卖出(亿元)", "估算净买入(亿元)",
                                 "平均估算仓位(%)", "对应PCF披露日"],
                rows, [10, 16, 12, 13, 13, 15, 12, 12, 12, 7, 7, 7, 7, 13, 13, 14, 13, 13],
                [None, "0.00", "+0.00;-0.00;0.00", "0.00", "+0.00;-0.00;0.00", "+0.00;-0.00;0.00", "+0.00;-0.00;0.00", "0.00", "+0.00;-0.00;0.00"] + [None]*10)

    # 4 fund-level rebalance
    rows = []
    for r in fund_event:
        rows.append([r["trade_date"], r["pcf_date"], r["code"], FMAP[r["code"]]["short"], int(r["n_prev"]), int(r["n_cur"]), int(r["new"]), int(r["exit"]),
                     int(r["add"]), int(r["cut"]), fnum(r["buy"]), fnum(r["sell"]), fnum(r["net"]), fnum(r["gross"]),
                     fnum(r["turnover_est"]), fnum(r["est_pos"])])
    write_sheet(wb, "基金调仓明细", ["调仓交易日", "PCF披露日", "基金代码", "基金简称", "期初持仓只数", "期末持仓只数", "新进", "剔除", "增持", "减持",
                                 "估算买入(亿元)", "估算卖出(亿元)", "估算净买入(亿元)", "估算双边金额(亿元)", "单边换手(%,估)", "估算仓位(%)"],
                rows, [11, 11, 9, 24, 11, 11, 7, 7, 7, 7, 13, 13, 14, 16, 13, 12],
                [None, None, None, None, "0", "0", "0", "0", "0", "0", "0.00", "0.00", "+0.00;-0.00;0.00", "0.00", "0.00", "0.00"])

    # 5 stock-level rebalance
    rows = []
    for r in stock_event:
        rows.append([r["trade_date"], r["pcf_date"], r["code"], FMAP[r["code"]]["short"], r["stock"], r["name"], r["type"],
                     int(r["qty_prev"]), int(r["qty_cur"]), fnum(r["delta"]), fnum(r["price"]), fnum(r["amount"]),
                     fnum(r["w_prev"]), fnum(r["w_cur"]), fnum(r["w_chg"])])
    write_sheet(wb, "个股调仓明细", ["调仓交易日", "PCF披露日", "基金代码", "基金简称", "股票代码", "股票简称", "变动类型", "期初数量(股,折算)",
                                 "期末数量(股)", "数量变化(股)", "收盘价(元)", "估算金额(亿元)", "期初权重(%)", "期末权重(%)", "权重变化(pct)"],
                rows, [11, 11, 9, 22, 9, 12, 8, 13, 11, 12, 10, 13, 11, 11, 12],
                [None]*7 + ["0.0", "0", "+0.0;-0.0;0.0", "0.00", "+0.000;-0.000;0.000", "0.000", "0.000", "+0.000;-0.000;0.000"])

    # 6 latest holdings
    rows = []
    for f in master["funds"]:
        c = f["code"]; h = holdings.get(c)
        if not h:
            continue
        for it in sorted(h["items"], key=lambda z: -(z["weight"] or 0)):
            rows.append([c, f["short"], it["stock"], it["name"], it["qty"], it["price"], it["weight"], it["flag"], h["pcf_date"]])
    write_sheet(wb, f"最新持仓_{pcf_date[4:]}PCF", ["基金代码", "基金简称", "股票代码", "股票简称", "数量(股,每申赎单位)", "收盘价(元,12-25)", "估算权重(%)", "现金替代标志", "PCF日期"],
                rows, [9, 24, 9, 12, 18, 14, 12, 12, 11], [None, None, None, None, "0", "0.00", "0.000", None, None])

    out = os.path.join(OUT, f"主动ETF规模与调仓数据_{pcf_date}.xlsx")
    wb.save(out)
    print("Excel written:", out)


if __name__ == "__main__":
    main()
