# -*- coding: utf-8 -*-
"""Generate simple SVG charts for the backtest report (no external deps)."""
import pandas as pd, numpy as np, os, html
OUT = 'out'
os.makedirs(OUT, exist_ok=True)
FONT = "PingFang SC, Hiragino Sans GB, Microsoft YaHei, Arial, sans-serif"
COLORS = {20: '#4C78A8', 60: '#F58518', 120: '#54A24B'}

def svg_bar(groups, series, values, title, ylab, path, fmt='{:.3f}', w=980, h=440, ymin=None, ymax=None):
    # groups: list labels; series: list keys; values: dict[group][series] -> float
    pl, pr, pt, pb = 74, 28, 64, 58
    allv = [v for g in groups for v in values[g].values() if not np.isnan(v)]
    lo, hi = (min(allv) if ymin is None else ymin), (max(allv) if ymax is None else ymax)
    span = (hi - lo) or 1
    lo -= span * 0.12; hi += span * 0.16
    def Y(v):
        return h - pb - (v - lo) / (hi - lo) * (h - pt - pb)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="{FONT}">',
             f'<rect width="100%" height="100%" fill="#ffffff"/>',
             f'<text x="{pl}" y="30" font-size="17" font-weight="700" fill="#1f2937">{html.escape(title)}</text>']
    # grid & y axis
    for i in range(5):
        v = lo + (hi - lo) * i / 4
        y = Y(v)
        parts.append(f'<line x1="{pl}" y1="{y:.1f}" x2="{w-pr}" y2="{y:.1f}" stroke="#e5e7eb" stroke-width="1"/>')
        parts.append(f'<text x="{pl-8}" y="{y+4:.1f}" font-size="10" text-anchor="end" fill="#6b7280">{fmt.format(v)}</text>')
    y0 = Y(0)
    parts.append(f'<line x1="{pl}" y1="{y0:.1f}" x2="{w-pr}" y2="{y0:.1f}" stroke="#374151" stroke-width="1.2"/>')
    # legend
    lx = w - pr - 250
    for i, s in enumerate(series):
        c = COLORS.get(s, '#888')
        parts.append(f'<rect x="{lx+i*78}" y="14" width="12" height="12" fill="{c}" rx="2"/><text x="{lx+i*78+17}" y="25" font-size="11" fill="#374151">T+{s}日</text>')
    # bars
    gw = (w - pl - pr) / len(groups)
    bw = min(30, gw / (len(series) + 2.2))
    gap = 5
    for gi, g in enumerate(groups):
        gx = pl + gw * gi
        total = len(series) * bw + (len(series) - 1) * gap
        start = gx + (gw - total) / 2
        for si, s in enumerate(series):
            v = values[g].get(s, np.nan)
            if np.isnan(v):
                continue
            x = start + si * (bw + gap)
            yv = Y(v)
            top = min(y0, yv); hh = abs(yv - y0)
            parts.append(f'<rect x="{x:.1f}" y="{top:.1f}" width="{bw:.1f}" height="{max(hh,0.1):.1f}" fill="{COLORS.get(s,"#888")}" rx="2"/>')
            ty = yv - 5 if v >= 0 else yv + 13
            parts.append(f'<text x="{x+bw/2:.1f}" y="{ty:.1f}" font-size="9" text-anchor="middle" fill="#4b5563">{fmt.format(v)}</text>')
        parts.append(f'<text x="{gx+gw/2:.1f}" y="{h-pb+22}" font-size="11" text-anchor="middle" fill="#374151">{html.escape(g)}</text>')
    parts.append(f'<text x="{pl}" y="{h-12}" font-size="10" fill="#9ca3af">{html.escape(ylab)}</text>')
    parts.append('</svg>')
    open(path, 'w', encoding='utf-8').write('\n'.join(parts))

# Chart 1: IC by horizon
ic = pd.read_csv(os.path.join(OUT, 'layer_ic_matrix.csv'))
scores = ['s_B3', 's_B2', 's_E1', 's_E2', 's_V', 'C_v1', 'C_core']
labels = ['B3 股债利差', 'B2 等权PE', 'E1 沪深300PE', 'E2 利率趋势', 'V 波动综合', 'v1.0 三层合成', 'v1.1 核心分']
vals = {}
for sc, lab in zip(scores, labels):
    vals[lab] = {h: float(ic[(ic.score == sc) & (ic.horizon == h)]['ic'].iloc[0]) for h in [20, 60, 120]}
svg_bar(labels, [20, 60, 120], vals, '各信号在 T+20 / T+60 / T+120 的秩相关（2022-01~2026-06，n=1,074）',
        '纵轴：Spearman 秩相关；正值表示信号方向与未来收益同向。数据：沪深300。',
        os.path.join(OUT, 'fig1_horizon_ic.svg'), fmt='{:.2f}', ymin=-0.25, ymax=0.45)

# Chart 2: quintile returns for C_core
q = pd.read_csv(os.path.join(OUT, 'quintile_stats.csv'))
q = q[q.score == 'C_core'].set_index('horizon')
groups = [f'Q{i}' for i in range(1, 6)]
vals2 = {f'Q{i}': {h: float(q.loc[h, f'Q{i}']) for h in [20, 60, 120]} for i in range(1, 6)}
svg_bar(groups, [20, 60, 120], vals2, 'v1.1 核心分五分组：未来 20/60/120 日平均收益（%）',
        '纵轴：区间平均涨跌幅（%）；Q1=最低分，Q5=最高分。数据：沪深300。',
        os.path.join(OUT, 'fig2_core_quintiles.svg'), fmt='{:.2f}', ymin=-4.0, ymax=8.5)

# Chart 3: strategy vs buyhold cumulative (C_core weekly)
d = pd.read_csv(os.path.join(OUT, 'strategy_sim_daily.csv'), index_col=0, parse_dates=True)
d['nav_s'] = (1 + d['strat']).cumprod()
d['nav_b'] = (1 + d['bh']).cumprod()
w, h = 980, 420
pl, pr, pt, pb = 74, 30, 64, 56
lo = min(d['nav_s'].min(), d['nav_b'].min()) - 0.05
hi = max(d['nav_s'].max(), d['nav_b'].max()) + 0.03
x0, x1 = d.index[0], d.index[-1]
X = lambda dt: pl + (dt - x0).total_seconds() / (x1 - x0).total_seconds() * (w - pl - pr)
Y = lambda v: h - pb - (v - lo) / (hi - lo) * (h - pt - pb)
parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="{FONT}">',
         '<rect width="100%" height="100%" fill="#ffffff"/>',
         f'<text x="{pl}" y="30" font-size="17" font-weight="700" fill="#1f2937">v1.1 核心分周度仓位示意：净值对比（2022-01~2026-06，未计交易成本）</text>']
for i in range(5):
    v = lo + (hi - lo) * i / 4; y = Y(v)
    parts.append(f'<line x1="{pl}" y1="{y:.1f}" x2="{w-pr}" y2="{y:.1f}" stroke="#e5e7eb"/><text x="{pl-8}" y="{y+4:.1f}" font-size="10" text-anchor="end" fill="#6b7280">{v:.2f}</text>')
for yr in range(2022, 2027):
    dt = pd.Timestamp(f'{yr}-01-01')
    if dt < x0 or dt > x1: continue
    x = X(dt)
    parts.append(f'<line x1="{x:.1f}" y1="{pt}" x2="{x:.1f}" y2="{h-pb}" stroke="#f3f4f6"/><text x="{x:.1f}" y="{h-pb+18}" font-size="10" text-anchor="middle" fill="#6b7280">{yr}</text>')
for col, color, lab in [('nav_b', '#9ca3af', '沪深300 买入持有'), ('nav_s', '#1f77b4', '三层系统（C_core 周度仓位，0~100%）')]:
    pts = ' '.join(f'{X(i):.1f},{Y(v):.2f}' for i, v in d[col].items())
    parts.append(f'<polyline fill="none" stroke="{color}" stroke-width="1.8" points="{pts}"/>')
parts.append(f'<line x1="{w-pr-320}" y1="14" x2="{w-pr-300}" y2="14" stroke="#9ca3af" stroke-width="2"/><text x="{w-pr-294}" y="18" font-size="11" fill="#374151">沪深300 买入持有</text>')
parts.append(f'<line x1="{w-pr-150}" y1="14" x2="{w-pr-130}" y2="14" stroke="#1f77b4" stroke-width="2"/><text x="{w-pr-124}" y="18" font-size="11" fill="#374151">三层系统</text>')
parts.append(f'<text x="{pl}" y="{h-12}" font-size="10" fill="#9ca3af">仓位=50%+50%×C_core，按周调仓，仅在周五信号后下一周生效；无手续费/滑点。</text>')
parts.append('</svg>')
open(os.path.join(OUT, 'fig3_equity_curve.svg'), 'w', encoding='utf-8').write('\n'.join(parts))
print('charts written')
