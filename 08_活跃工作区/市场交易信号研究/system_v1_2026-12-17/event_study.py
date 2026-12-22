# -*- coding: utf-8 -*-
"""Horizon event study for volatility extremes on the 2022-2026 sample."""
import pandas as pd, numpy as np

df = pd.read_csv('data/feature_panel_bt.csv', index_col=0, parse_dates=True)
d = df.loc['2022-01-04':'2026-06-12']
print('sample', len(d), d.index.min().date(), d.index.max().date())

def nw_t(s, lag):
    s = s.dropna().values
    n = len(s)
    if n == 0:
        return None
    mu = s.mean()
    e = s - mu
    S = (e @ e) / n
    for l in range(1, lag + 1):
        w = 1 - l / (lag + 1)
        S += 2 * w * (e[l:] @ e[:-l]) / n
    se = np.sqrt(max(S, 1e-12) / n)
    return mu, mu / se, n

for name, mask in [('p<=5%', d['p_pct'] <= 0.05), ('p>=95%', d['p_pct'] >= 0.95),
                   ('mcl<=5%', d['mcl_pct'] <= 0.05), ('mcl>=95%', d['mcl_pct'] >= 0.95)]:
    x = d[mask]
    out = []
    for h, lag in [(5, 5), (20, 20), (60, 60), (120, 120)]:
        r = nw_t(x[f'fwd{h}'], lag)
        out.append(f'h{h} {r[0]*100:+.2f}% t={r[1]:+.2f} n={r[2]}')
    print(name, 'n', len(x), '|', ' | '.join(out))
print('uncond', {h: round(d[f'fwd{h}'].mean() * 100, 2) for h in [5, 20, 60, 120]})
