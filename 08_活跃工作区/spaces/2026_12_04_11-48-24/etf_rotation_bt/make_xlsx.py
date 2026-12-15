#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
import engine as E

BASE = os.path.dirname(os.path.abspath(__file__))
D = json.load(open(os.path.join(BASE, 'report_data.json')))
S = json.load(open(os.path.join(BASE, 'sensitivity.json')))
G = json.load(open(os.path.join(BASE, 'diagnostics.json')))

B = dict(abs_mom=False, lag=1, budget_ratio=0.93, cost_rate=0.0005)
navs, tr, tby, dts = E.run(**B)

wb = Workbook()
HDR = PatternFill('solid', fgColor='1F3864')
HF = Font(color='FFFFFF', bold=True, size=10, name='PingFang SC')
BF = Font(size=10, name='PingFang SC')
BOLD = Font(size=10, bold=True, name='PingFang SC')
TITLE = Font(size=14, bold=True, color='1F3864', name='PingFang SC')
GREY = PatternFill('solid', fgColor='F2F2F2')

def style_header(ws, row, ncol):
    for c in range(1, ncol + 1):
        cell = ws.cell(row=row, column=c)
        cell.fill = HDR; cell.font = HF
        cell.alignment = Alignment(horizontal='center', vertical='center')

# ---------- 1 摘要 ----------
ws = wb.active; ws.title = '摘要'
ws['A1'] = 'ETF 行业轮动策略回测 · 半仓轮动 + 半仓科技100'
ws['A1'].font = TITLE
ws['A2'] = f"回测区间 {D['meta']['start']} ~ {D['meta']['end']}｜{D['meta']['years']} 年｜28 个行业/主题指数｜单边成本 5bp｜T+1 成交"
ws['A2'].font = Font(size=9, color='666666', name='PingFang SC')

rows = [['指标', '策略', '沪深300', '科技100', '800成长', '偏股基金', '半仓科技+半仓现金']]
m = D['main']; bm = D['bench']; bl = D['baseline_tech_cash']
rows.append(['年化收益', m['cagr'], bm['沪深300']['cagr'], bm['科技100']['cagr'], bm['800成长']['cagr'], bm['偏股基金']['cagr'], bl['cagr']])
rows.append(['年化波动', m['vol'], bm['沪深300']['vol'], bm['科技100']['vol'], bm['800成长']['vol'], bm['偏股基金']['vol'], bl['vol']])
rows.append(['夏普比率', m['sharpe'], bm['沪深300']['sharpe'], bm['科技100']['sharpe'], bm['800成长']['sharpe'], bm['偏股基金']['sharpe'], bl['sharpe']])
rows.append(['最大回撤', m['mdd'], bm['沪深300']['mdd'], bm['科技100']['mdd'], bm['800成长']['mdd'], bm['偏股基金']['mdd'], bl['mdd']])
rows.append(['Calmar', m['calmar'], bm['沪深300']['calmar'], bm['科技100']['calmar'], bm['800成长']['calmar'], bm['偏股基金']['calmar'], bl['calmar']])
rows.append(['策略超额(该基准为对照)', None, bm['沪深300']['excess'], bm['科技100']['excess'], bm['800成长']['excess'], bm['偏股基金']['excess'], None])
rows.append(['信息比率', None, bm['沪深300']['ir'], bm['科技100']['ir'], bm['800成长']['ir'], bm['偏股基金']['ir'], None])
rows.append(['Beta', 1.0, bm['沪深300']['beta'], bm['科技100']['beta'], bm['800成长']['beta'], bm['偏股基金']['beta'], 0.5])
rows.append(['年化单边换手', m['turnover'], 0, 0, 0, 0, 0])
rows.append(['期末净值', m['nav'], bm['沪深300']['nav'], bm['科技100']['nav'], bm['800成长']['nav'], bm['偏股基金']['nav'], bl['nav']])
for i, r in enumerate(rows, start=4):
    for j, v in enumerate(r, start=1):
        c = ws.cell(row=i, column=j, value=v)
        c.font = BOLD if i == 4 else BF
        if j > 1 and isinstance(v, float):
            c.number_format = '0.000' if abs(v) < 5 and '夏普' in str(rows[i-4][0]) or 'Calmar' in str(rows[i-4][0]) or 'Beta' in str(rows[i-4][0]) else '0.0%'
            if '净值' in str(rows[i-4][0]):
                c.number_format = '0.000'
style_header(ws, 4, 7)

r0 = len(rows) + 6
ws.cell(row=r0, column=1, value='平均仓位结构（日频）').font = BOLD
ws.cell(row=r0+1, column=1, value='科技100').font = BF
ws.cell(row=r0+1, column=2, value=D['attrib']['avg_tech']).number_format = '0.0%'
ws.cell(row=r0+2, column=1, value='行业轮动').font = BF
ws.cell(row=r0+2, column=2, value=D['attrib']['avg_rot']).number_format = '0.0%'
ws.cell(row=r0+3, column=1, value='现金').font = BF
ws.cell(row=r0+3, column=2, value=D['attrib']['avg_cash']).number_format = '0.0%'
for rr in range(r0+1, r0+4):
    ws.cell(row=rr, column=1).font = BF; ws.cell(row=rr, column=2).font = BF

ws.cell(row=r0+5, column=1, value='收益归因（算术，年化）').font = BOLD
ws.cell(row=r0+6, column=1, value='科技100 半仓').font = BF
ws.cell(row=r0+6, column=2, value=D['attrib']['tech_half']).number_format = '0.00%'
ws.cell(row=r0+7, column=1, value='轮动腿（含现金）').font = BF
ws.cell(row=r0+7, column=2, value=D['attrib']['rotation']).number_format = '0.00%'
ws.cell(row=r0+8, column=1, value='几何合计（对数）').font = BF
ws.cell(row=r0+8, column=2, value=D['attrib']['total']).number_format = '0.00%'
for rr in range(r0+6, r0+9):
    ws.cell(row=rr, column=1).font = BF; ws.cell(row=rr, column=2).font = BF

for col, w in zip('ABCDEFG', [22, 14, 14, 14, 14, 14, 20]):
    ws.column_dimensions[col].width = w

# ---------- 2 净值 ----------
ws2 = wb.create_sheet('净值曲线')
ws2.append(['日期', '策略', '沪深300', '科技100', '800成长', '偏股基金'])
style_header(ws2, 1, 6)
bn = {b: E.bench(b) for b in ['沪深300', '科技100', '800成长', '偏股基金']}
for i, d in enumerate(dts):
    ws2.append([d, round(navs[i], 6), round(bn['沪深300'][i], 6), round(bn['科技100'][i], 6),
                round(bn['800成长'][i], 6), round(bn['偏股基金'][i], 6)])
ws2.freeze_panes = 'A2'
for col, w in zip('ABCDEF', [12, 12, 12, 12, 12, 12]):
    ws2.column_dimensions[col].width = w
for row in ws2.iter_rows(min_row=2, max_row=ws2.max_row, min_col=2, max_col=6):
    for c in row: c.number_format = '0.0000'; c.font = BF

# ---------- 3 分年 ----------
ws3 = wb.create_sheet('分年收益')
ws3.append(['年度', '策略', '沪深300', '科技100', '800成长', '偏股基金'])
style_header(ws3, 1, 6)
for y, v in D['annual_table'].items():
    ws3.append([y if y != '2026' else '2026(1-11月)', v['strategy'], v['沪深300'], v['科技100'], v['800成长'], v['偏股基金']])
for row in ws3.iter_rows(min_row=2, max_row=ws3.max_row, min_col=2, max_col=6):
    for c in row: c.number_format = '0.0%'; c.font = BF
    c.font = BF
for r in range(2, ws3.max_row + 1): ws3.cell(row=r, column=1).font = BF
for col, w in zip('ABCDEF', [16, 12, 12, 12, 12, 12]):
    ws3.column_dimensions[col].width = w

# ---------- 4 调仓记录 ----------
ws4 = wb.create_sheet('调仓记录')
ws4.append(['日期', '类型', '单边换手', '调仓后持仓'])
style_header(ws4, 1, 4)
TAG = {'init': '建仓', 'rebal': '月度调仓', 'risk': '均线止损'}
for t in tr:
    hold = '；'.join(f"{k} {v*100:.1f}%" for k, v in sorted(t['hold'].items(), key=lambda x: -x[1]))
    ws4.append([t['date'], TAG.get(t['tag'], t['tag']), t['cost'], hold])
for row in ws4.iter_rows(min_row=2, max_row=ws4.max_row):
    row[0].font = BF; row[1].font = BF; row[2].font = BF; row[2].number_format = '0.0%'
    row[3].font = BF; row[3].alignment = Alignment(wrap_text=False)
for col, w in zip('ABCD', [12, 12, 10, 90]):
    ws4.column_dimensions[col].width = w
ws4.freeze_panes = 'A2'

# ---------- 5 敏感性 ----------
ws5 = wb.create_sheet('参数敏感性')
ws5.append(['方案', '年化收益', '年化波动', '夏普', '最大回撤', '年化单边换手'])
style_header(ws5, 1, 6)
for r in S:
    ws5.append([r['label'], r['cagr'], r['vol'], r['sharpe'], r['mdd'], r['turnover']])
for row in ws5.iter_rows(min_row=2, max_row=ws5.max_row):
    row[0].font = BF
    for c in row[1:]:
        c.font = BF
        c.number_format = '0.00'
    row[1].number_format = '0.0%'; row[2].number_format = '0.0%'
    row[4].number_format = '0.0%'; row[5].number_format = '0.0%'
for col, w in zip('ABCDEF', [30, 12, 12, 10, 12, 14]):
    ws5.column_dimensions[col].width = w

# ---------- 6 假设 ----------
ws6 = wb.create_sheet('假设与局限')
ws6['A1'] = '回测假设与局限'
ws6['A1'].font = TITLE
items = [
    ('候选池', '28 个申万一级行业/主题指数（来自用户文件"轮动池"页签）'),
    ('样本区间', f"{D['meta']['start']} ~ {D['meta']['end']}，60 日动量与 60 日均线预热后开始"),
    ('动量定义', '得分 = 0.5×20日涨幅 + 0.5×60日涨幅（原始收益率）'),
    ('选股规则', '剔除"收盘同时跌破 MA20 与 MA60"的指数，取得分最高的 1-3 只'),
    ('权重规则', '轮动腿目标 50%，等权，单指数不超过总仓位 25%；不足 3 只时剩余留现金'),
    ('科技100', '目标 50%，偏离 ±5pp 时再平衡'),
    ('风控', '日频检查，持仓同时跌破 MA20 与 MA60 即清仓，下个调仓日补回'),
    ('调仓频率', '月末最后交易日生成信号，次日收盘成交（T+1）'),
    ('换手约束', '月度预算制：每月计提 200%/12（可结转 2 个月），不足时优先补仓、其次换仓'),
    ('交易成本', '单边 5bp，按换手额扣减净值'),
    ('无风险利率', '2%（夏普计算用）'),
    ('', ''),
    ('局限1 选样偏差', '候选池为 2026-12 时点构建，存在事后选样；部分指数/ETF 早期规模小、流动性不足'),
    ('局限2 指数回测', '以指数收盘价回测，未计 ETF 跟踪误差、折溢价与停牌'),
    ('局限3 成本假设', '5bp 单边为估算，大额交易冲击成本可能更高'),
    ('局限4 结果敏感', '年化结果对调仓频率、成交时点、换手约束实现方式高度敏感（2.6%~9.5%）'),
]
for i, (a, b) in enumerate(items, start=3):
    ws6.cell(row=i, column=1, value=a).font = BOLD
    ws6.cell(row=i, column=2, value=b).font = BF
    ws6.cell(row=i, column=2).alignment = Alignment(wrap_text=True, vertical='top')
ws6.column_dimensions['A'].width = 18
ws6.column_dimensions['B'].width = 100

# ---------- 7 信号诊断 ----------
ws7 = wb.create_sheet('信号诊断')
ws7.append(['指标', 'Rank IC 均值', 'IC>0 月份占比'])
style_header(ws7, 1, 3)
for k, nm in [('m20', '20日动量'), ('m60', '60日动量'), ('combo', '等权合成')]:
    v = G['ic'][k]
    ws7.append([nm, v['mean'], v['pos']])
ws7.append([])
ws7.append(['纯信号组合（无成本满仓）', '年化'])
ws7.cell(row=ws7.max_row, column=1).font = BOLD; ws7.cell(row=ws7.max_row, column=2).font = BOLD
for nm, k in [('Top3 动量组合', 'top3'), ('28 行业等权', 'eq'), ('Bottom3 动量组合', 'bot3')]:
    ws7.append([nm, G['cagr'][k]])
for row in ws7.iter_rows(min_row=2, max_row=ws7.max_row):
    for c in row: c.font = BF
    if row[1].value is not None and isinstance(row[1].value, float):
        row[1].number_format = '0.000' if row[0].value in ('20日动量', '60日动量', '等权合成') else '0.0%'
ws7.cell(row=1, column=2).number_format = 'General'
for col, w in zip('ABC', [24, 16, 16]):
    ws7.column_dimensions[col].width = w

out = os.path.join(BASE, 'ETF轮动回测结果_20261204.xlsx')
wb.save(out)
print('saved', out)
