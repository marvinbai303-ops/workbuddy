#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
import engine3 as E3

BASE = os.path.dirname(os.path.abspath(__file__))
D = json.load(open(os.path.join(BASE, 'v4_data.json')))
T = D['tbl']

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
ws['A1'] = '80%仓位下限 + 中证全指MA120择时 + 红利低波填仓 · 回测结果'; ws['A1'].font = TITLE
ws['A2'] = f"{D['meta']['start']} ~ {D['meta']['end']}｜{D['meta']['years']} 年｜28行业+红利低波+科技100｜5bp单边｜T+1"
ws['A2'].font = Font(size=9, color='666666', name='PingFang SC')
rows = [['方案', '年化', '波动', '夏普', '最大回撤', 'Calmar', '年化换手']]
order = ['main', 'buf2', 'buf3', 'thr', 'notech', 'static50', 'static40']
for k in order:
    r = T[k]
    rows.append([r['label'], r['cagr'], r['vol'], r['sharpe'], r['mdd'], r['calmar'], r['turnover']])
for k in ['科技100', '红利低波', '中证全指', '沪深300', '偏股基金']:
    r = T[k]
    rows.append([r['label'] + '（基准）', r['cagr'], r['vol'], r['sharpe'], r['mdd'], r['calmar'], None])
for i, r in enumerate(rows, start=4):
    for j, v in enumerate(r, start=1):
        c = ws.cell(row=i, column=j, value=v); c.font = BOLD if i == 4 else BF
        if j >= 2 and isinstance(v, float):
            c.number_format = '0.00' if j in (4, 6) else '0.0%'
hdr(ws, 4, 7)
ws.cell(row=6, column=1).font = BOLD
for col, w in zip('ABCDEFG', [36, 11, 11, 9, 11, 9, 11]):
    ws.column_dimensions[col].width = w

ws2 = wb.create_sheet('净值曲线')
keys = ['main', 'buf2', 'notech', 'static50']
navs = {}
navs['main'] = E3.run()[0]
navs['buf2'] = E3.run(regime_buf=0.02)[0]
navs['notech'] = E3.run(tech_w=0.0, rot_w=1.0, top_n=3, min_equity=1.0, regime_buf=0.02)[0]
dts = E3.run()[3]
SI = E3.DATES.index(dts[0])
def smix(a, b, wa):
    sa, sb = E3.PRICE[a], E3.PRICE[b]; w = wa; nav = 1.0; arr = [1.0]
    for i in range(SI + 1, E3.N):
        ra = sa[i] / sa[i-1] - 1; rb = sb[i] / sb[i-1] - 1
        nav *= 1 + w * ra + (1 - w) * rb
        arr.append(nav)
        if E3.ME[i] or i == E3.N - 1: w = wa
        else:
            va = w * (1 + ra); vb = (1 - w) * (1 + rb); w = va / (va + vb)
    return arr
navs['static50'] = smix('科技100', '红利低波', 0.5)
ws2.append(['日期', 'A 主方案', 'B +2%缓冲', 'E 无科技100', 'F 静态50/50', '科技100', '红利低波', '中证全指'])
hdr(ws2, 1, 8)
def b4(c):
    s_ = E3.PRICE[c]; return [v / s_[SI] for v in s_[SI:]]
bm = {c: b4(c) for c in ['科技100', '红利低波', '中证全指']}
for i, d in enumerate(dts):
    ws2.append([d] + [round(navs[k][i], 6) for k in keys] + [round(bm[c][i], 6) for c in ['科技100', '红利低波', '中证全指']])
ws2.freeze_panes = 'A2'
for col, w in zip('ABCDEFGH', [12] + [13] * 7):
    ws2.column_dimensions[col].width = w
for row in ws2.iter_rows(min_row=2, max_row=ws2.max_row, min_col=2, max_col=8):
    for c in row: c.number_format = '0.0000'; c.font = BF

ws3 = wb.create_sheet('分年收益')
ws3.append(['年度', '主方案', '静态50/50', '科技100', '红利低波'])
hdr(ws3, 1, 5)
for y in T['main']['annual']:
    ws3.append([y if y != '2026' else '2026(1-11月)', T['main']['annual'][y], T['static50']['annual'][y],
                T['科技100']['annual'][y], T['红利低波']['annual'][y]])
for row in ws3.iter_rows(min_row=2, max_row=ws3.max_row, min_col=2, max_col=5):
    for c in row: c.number_format = '0.0%'; c.font = BF
for i in range(2, ws3.max_row + 1): ws3.cell(row=i, column=1).font = BF
for col, w in zip('ABCDE', [16, 12, 12, 12, 12]):
    ws3.column_dimensions[col].width = w

ws4 = wb.create_sheet('2022月度路径')
ws4.append(['月份', '上月信号', '当月收益'])
hdr(ws4, 1, 3)
mm = D['monthly']
for i in range(1, len(mm)):
    m, r, on = mm[i][0], mm[i][1], mm[i-1][2]
    if m[:4] != '2022': continue
    ws4.append([m, '多头' if on else '空头', r])
for row in ws4.iter_rows(min_row=2, max_row=ws4.max_row):
    row[0].font = BF; row[1].font = BF; row[2].font = BF; row[2].number_format = '0.0%'
for col, w in zip('ABC', [12, 12, 12]):
    ws4.column_dimensions[col].width = w

ws5 = wb.create_sheet('参数扫描')
ws5.append(['变体', '年化', '波动', '夏普', '最大回撤', '年化换手'])
hdr(ws5, 1, 6)
for s_ in D['sweep']:
    ws5.append([f"缓冲带 {s_['label']}", s_['cagr'], s_['vol'], s_['sharpe'], s_['mdd'], s_['turnover']])
for s_ in D['confirm']:
    ws5.append([s_['label'], s_['cagr'], s_['vol'], s_['sharpe'], s_['mdd'], s_['turnover']])
for row in ws5.iter_rows(min_row=2, max_row=ws5.max_row):
    row[0].font = BF
    for c in row[1:]:
        c.font = BF; c.number_format = '0.00'
    row[1].number_format = '0.0%'; row[2].number_format = '0.0%'
    row[4].number_format = '0.0%'; row[5].number_format = '0.0%'
for col, w in zip('ABCDEF', [18, 11, 11, 9, 11, 12]):
    ws5.column_dimensions[col].width = w

out = os.path.join(BASE, 'ETF轮动_择时红利低波回测_20261204.xlsx')
wb.save(out)
print('saved', out)
