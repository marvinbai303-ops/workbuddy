# -*- coding: utf-8 -*-
"""SVG charts for the layer-majority-vote win-rate report."""
import pandas as pd, numpy as np, html, os
OUT = 'out'
FONT = "PingFang SC, Hiragino Sans GB, Microsoft YaHei, Arial, sans-serif"
res = pd.read_csv(os.path.join(OUT, 'vote_winrate_by_horizon.csv'))
HS = [1, 3, 5, 10, 20, 60, 120]
LAYERS = ['环境层', '结构层', '波动层', '三层多数']
COL = {'环境层': '#1f77b4', '结构层': '#d62728', '波动层': '#2ca02c', '三层多数': '#9467bd'}

# ---- Chart 1: win rate by horizon ----
w, h = 980, 440
pl, pr, pt, pb = 70, 30, 66, 56
lo, hi = 42, 65
X = lambda i: pl + i * (w - pl - pr) / (len(HS) - 1)
Y = lambda v: h - pb - (v - lo) / (hi - lo) * (h - pt - pb)
p = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="{FONT}">',
     '<rect width="100%" height="100%" fill="#ffffff"/>',
     f'<text x="{pl}" y="30" font-size="17" font-weight="700" fill="#1f2937">各层多数投票结论的方向胜率（2022-01~2026-06，n=1,074）</text>']
for v in range(42, 66, 4):
    y = Y(v)
    p.append(f'<line x1="{pl}" y1="{y:.1f}" x2="{w-pr}" y2="{y:.1f}" stroke="#e5e7eb"/><text x="{pl-8}" y="{y+4:.1f}" font-size="10" text-anchor="end" fill="#6b7280">{v}%</text>')
y50 = Y(50)
p.append(f'<line x1="{pl}" y1="{y50:.1f}" x2="{w-pr}" y2="{y50:.1f}" stroke="#9ca3af" stroke-width="1.3" stroke-dasharray="6 4"/><text x="{w-pr-4}" y="{y50-5:.1f}" font-size="10" text-anchor="end" fill="#6b7280">50% 随机线</text>')
for i, hh in enumerate(HS):
    x = X(i)
    p.append(f'<line x1="{x:.1f}" y1="{pt}" x2="{x:.1f}" y2="{h-pb}" stroke="#f3f4f6"/>')
    p.append(f'<text x="{x:.1f}" y="{h-pb+20}" font-size="11" text-anchor="middle" fill="#374151">T+{hh}</text>')
for lay in LAYERS:
    x = res[res.layer == lay].set_index('horizon').loc[HS, 'win_overall'].values
    pts = ' '.join(f'{X(i):.1f},{Y(v):.2f}' for i, v in enumerate(x))
    p.append(f'<polyline fill="none" stroke="{COL[lay]}" stroke-width="2.2" points="{pts}"/>')
    for i, v in enumerate(x):
        p.append(f'<circle cx="{X(i):.1f}" cy="{Y(v):.2f}" r="3.2" fill="{COL[lay]}"/>')
    p.append(f'<text x="{X(len(HS)-1)+7:.1f}" y="{Y(x[-1])+4:.2f}" font-size="10" fill="{COL[lay]}">{x[-1]:.1f}</text>')
lx = w - pr - 470
for i, lay in enumerate(LAYERS):
    p.append(f'<rect x="{lx+i*118}" y="14" width="12" height="12" rx="2" fill="{COL[lay]}"/><text x="{lx+i*118+17}" y="25" font-size="11" fill="#374151">{lay}</text>')
p.append(f'<text x="{pl}" y="{h-12}" font-size="10" fill="#9ca3af">胜率：看多且未来上涨，或看空且未来下跌；持平不计胜。虚线=50%；随机同向基准约48–50%。</text>')
p.append('</svg>')
open(os.path.join(OUT, 'fig_vote_winrate_horizon.svg'), 'w', encoding='utf-8').write('\n'.join(p))

# ---- Chart 2: yearly T+120 win rate ----
df = pd.read_csv('data/feature_panel_bt.csv', index_col=0, parse_dates=True)
L = pd.read_csv(os.path.join(OUT, 'vote_signals_daily.csv'), index_col=0, parse_dates=True)
d = df.loc['2022-01-04':'2026-06-12']; L = L.loc[d.index]
years = [2022, 2023, 2024, 2025, 2026]
yv = {lay: [] for lay in LAYERS}
for y in years:
    m = L.index.year == y
    for lay, col in zip(LAYERS, ['env_vote', 'str_vote', 'vol_vote', 'three_vote']):
        v = L.loc[m, col]; f = d.loc[m, 'fwd120']; mm = v.notna() & f.notna()
        v = v[mm]; f = f[mm]
        yv[lay].append(float(((((v == 1) & (f > 0)) | ((v == 0) & (f < 0))).sum() / len(f)) * 100))
w, h = 980, 420
pl, pr, pt, pb = 70, 30, 66, 55
lo, hi = 0, 100
Y = lambda v: h - pb - (v - lo) / (hi - lo) * (h - pt - pb)
gw = (w - pl - pr) / len(years)
bw, gap = 26, 4
p = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="{FONT}">',
     '<rect width="100%" height="100%" fill="#ffffff"/>',
     f'<text x="{pl}" y="30" font-size="17" font-weight="700" fill="#1f2937">T+120 方向胜率分年：环境层较稳，结构层/波动层摆动</text>']
for v in range(0, 101, 20):
    y = Y(v)
    p.append(f'<line x1="{pl}" y1="{y:.1f}" x2="{w-pr}" y2="{y:.1f}" stroke="#e5e7eb"/><text x="{pl-8}" y="{y+4:.1f}" font-size="10" text-anchor="end" fill="#6b7280">{v}%</text>')
p.append(f'<line x1="{pl}" y1="{Y(50):.1f}" x2="{w-pr}" y2="{Y(50):.1f}" stroke="#9ca3af" stroke-dasharray="6 4"/><text x="{w-pr-4}" y="{Y(50)-5:.1f}" font-size="10" text-anchor="end" fill="#6b7280">50%</text>')
for gi, yr in enumerate(years):
    gx = pl + gi * gw
    start = gx + (gw - (4 * bw + 3 * gap)) / 2
    for li, lay in enumerate(LAYERS):
        v = yv[lay][gi]
        x = start + li * (bw + gap)
        top = Y(v); hh = max(Y(0) - top, 0.5)
        p.append(f'<rect x="{x:.1f}" y="{top:.1f}" width="{bw}" height="{hh:.1f}" rx="2" fill="{COL[lay]}"/>')
        p.append(f'<text x="{x+bw/2:.1f}" y="{top-4:.1f}" font-size="8.5" text-anchor="middle" fill="#4b5563">{v:.0f}</text>')
    p.append(f'<text x="{gx+gw/2:.1f}" y="{h-pb+20}" font-size="11" text-anchor="middle" fill="#374151">{yr}{"（至6/12）" if yr==2026 else ""}</text>')
lx = w - pr - 470
for i, lay in enumerate(LAYERS):
    p.append(f'<rect x="{lx+i*118}" y="14" width="12" height="12" rx="2" fill="{COL[lay]}"/><text x="{lx+i*118+17}" y="25" font-size="11" fill="#374151">{lay}</text>')
p.append(f'<text x="{pl}" y="{h-12}" font-size="10" fill="#9ca3af">T+120 = 信号日后第 120 个交易日收盘相对当日收盘；2026 行信号仅覆盖 1–6 月。</text>')
p.append('</svg>')
open(os.path.join(OUT, 'fig_vote_winrate_year.svg'), 'w', encoding='utf-8').write('\n'.join(p))
print('vote charts written')
