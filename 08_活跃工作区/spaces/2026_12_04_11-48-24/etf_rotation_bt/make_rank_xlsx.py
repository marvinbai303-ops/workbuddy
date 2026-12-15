#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
import engine as E

BASE = os.path.dirname(os.path.abspath(__file__))
D = json.load(open(os.path.join(BASE, 'rank_report_data.json')))
R = {r['key']: r for r in D['rows']}

wb = Workbook()
HDR = PatternFill('solid', fgColor='1F3864')
HF = Font(color='FFFFFF', bold=True, size=10, name='PingFang SC')
BF = Font(size=10, name='PingFang SC')
BOLD = Font(size=10, bold=True, name='PingFang SC')
TITLE = Font(size=14, bold=True, color='1F3864', name='PingFang SC')

def hdr(ws, row, n):
    for c in range(1, n + 1):
        cell = ws.cell(row=row, column=c); cell.fill = HDR; cell.font = HF
        cell.alignment = Alignment(horizontal='center', vertical='center')

ws = wb.active; ws.title = '指标对比'
ws['A1'] = '截面Rank打分 vs 原始收益率打分 · 回测对比'; ws['A1'].font = TITLE
ws['A2'] = f"{D['meta']['start']} ~ {D['meta']['end']}｜{D['meta']['years']} 年｜28个行业指数｜5bp单边成本｜T+1"
ws['A2'].font = Font(size=9, color='666666', name='PingFang SC')
rows = [['方案', '年化', '波动', '夏普', '最大回撤', 'Calmar', '年化换手', '前半段', '后半段']]
order = [('raw', 'A 原始收益率打分（现行）'), ('rank', 'B 截面百分位打分'), ('zscore', 'C Z-Score标准化'),
         ('winsor', 'D 5%/95%缩尾'), ('opt_stop', 'E B+趋势过滤（保留逐只止损）'), ('opt', 'F B+趋势过滤（去掉逐只止损）')]
for k, lab in order:
    r = R[k]
    rows.append([lab, r['cagr'], r['vol'], r['sharpe'], r['mdd'], r['calmar'], r['turnover'], r['h1'], r['h2']])
rows.append(['科技100（基准）', D['bench']['科技100']['cagr'], D['bench']['科技100']['vol'],
             D['bench']['科技100']['sharpe'], D['bench']['科技100']['mdd'], None, 0, None, None])
for i, r in enumerate(rows, start=4):
    for j, v in enumerate(r, start=1):
        c = ws.cell(row=i, column=j, value=v); c.font = BOLD if i == 4 else BF
        if j >= 2 and isinstance(v, float):
            c.number_format = '0.00' if j in (4, 6) else '0.0%'
hdr(ws, 4, 9)
for col, w in zip('ABCDEFGHI', [34, 11, 11, 9, 11, 9, 11, 11, 11]):
    ws.column_dimensions[col].width = w

r0 = 12
ws.cell(row=r0, column=1, value='打分机制诊断').font = BOLD
items = [('20日动量截面标准差', D['mech']['std20'], '0.0%'),
         ('60日动量截面标准差', D['mech']['std60'], '0.0%'),
         ('两者截面相关系数', D['mech']['rho'], '0.00'),
         ('原始得分方差占比：20日项', D['mech']['share20'], '0.0%'),
         ('原始得分方差占比：60日项', D['mech']['share60'], '0.0%'),
         ('原始得分方差占比：协方差项', D['mech']['sharecov'], '0.0%'),
         ('Top3 平均重合只数', D['mech']['overlap'], '0.00'),
         ('Top3 完全一致月份占比', D['mech']['same3'], '0.0%')]
for i, (a, b, f) in enumerate(items, start=r0 + 1):
    ws.cell(row=i, column=1, value=a).font = BF
    c = ws.cell(row=i, column=2, value=b); c.font = BF; c.number_format = f

ws2 = wb.create_sheet('净值曲线')
cols = ['raw', 'rank', 'opt']
ws2.append(['日期'] + [R[k]['label'] for k in cols] + ['科技100'])
hdr(ws2, 1, len(cols) + 2)
dts = D['series_meta']['dts'] if 'series_meta' in D else None
navs = {}
for k in cols + ['科技100']:
    navs[k] = E.bench('科技100') if k == '科技100' else None
# 重新取净值（周频已采样，这里用全频）
B = dict(abs_mom=False, lag=1, budget_ratio=0.93, cost_rate=0.0005)
full = {}
full['raw'] = E.run(**B)[0]
full['rank'] = E.run(**dict(B, score_mode='rank'))[0]
full['opt'] = E.run(**dict(B, score_mode='rank', regime_ma=200, risk_rot=False))[0]
dates = E.DATES[E.SI:]
for i, d in enumerate(dates):
    ws2.append([d, round(full['raw'][i], 6), round(full['rank'][i], 6), round(full['opt'][i], 6), round(E.bench('科技100')[i], 6)])
ws2.freeze_panes = 'A2'
for col, w in zip('ABCDE', [12, 14, 14, 14, 14]):
    ws2.column_dimensions[col].width = w
for row in ws2.iter_rows(min_row=2, max_row=ws2.max_row, min_col=2, max_col=5):
    for c in row: c.number_format = '0.0000'; c.font = BF

ws3 = wb.create_sheet('分年收益')
ws3.append(['年度', '原始打分', 'Rank打分', '优化版', '科技100'])
hdr(ws3, 1, 5)
for y in R['raw']['annual']:
    ws3.append([y if y != '2026' else '2026(1-11月)', R['raw']['annual'][y], R['rank']['annual'][y],
                R['opt']['annual'][y], D['bench']['科技100']['annual'][y]])
for row in ws3.iter_rows(min_row=2, max_row=ws3.max_row, min_col=2, max_col=5):
    for c in row: c.number_format = '0.0%'; c.font = BF
for i in range(2, ws3.max_row + 1): ws3.cell(row=i, column=1).font = BF
for col, w in zip('ABCDE', [16, 12, 12, 12, 12]):
    ws3.column_dimensions[col].width = w

ws4 = wb.create_sheet('参数扫描')
ws4.append(['变体', '年化', '波动', '夏普', '最大回撤', '年化换手'])
hdr(ws4, 1, 6)
for s in D['sweep']:
    ws4.append([s['label'], s['cagr'], s['vol'], s['sharpe'], s['mdd'], s['turnover']])
for row in ws4.iter_rows(min_row=2, max_row=ws4.max_row):
    row[0].font = BF
    for c in row[1:]:
        c.font = BF; c.number_format = '0.00'
    row[1].number_format = '0.0%'; row[2].number_format = '0.0%'
    row[4].number_format = '0.0%'; row[5].number_format = '0.0%'
for col, w in zip('ABCDEF', [18, 11, 11, 9, 11, 12]):
    ws4.column_dimensions[col].width = w

ws5 = wb.create_sheet('打分差异样例')
ws5.append(['月份', '原始打分 Top3', 'Rank 打分 Top3', '重合只数'])
hdr(ws5, 1, 4)
for q in D['mech']['pairs'][:8]:
    ws5.append([q['date'], ' / '.join(q['raw']), ' / '.join(q['rank']), q['overlap']])
for row in ws5.iter_rows(min_row=2, max_row=ws5.max_row):
    for c in row: c.font = BF
for col, w in zip('ABCD', [12, 46, 46, 10]):
    ws5.column_dimensions[col].width = w

out = os.path.join(BASE, 'ETF轮动_rank优化回测_20261204.xlsx')
wb.save(out)
print('saved', out)
