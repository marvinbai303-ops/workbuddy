# -*- coding: utf-8 -*-
"""Supplementary backtest analyses: strategy sims, extended environment, PCR events."""
import pandas as pd, numpy as np, json, os
os.makedirs('out', exist_ok=True)
df = pd.read_csv('data/feature_panel_bt.csv', index_col=0, parse_dates=True)
ret = df['close'].pct_change()
d2 = pd.DataFrame({'ret': ret})
d2['week'] = d2.index.to_period('W')

def sim(sc):
    pm = df[sc].groupby(d2['week']).apply(lambda s: s.iloc[-1] if len(s) else np.nan).shift(1)
    pos = (0.5 + 0.5 * d2['week'].map(pm).clip(-1, 1)).fillna(0.5)
    r = (pos * d2['ret']).loc['2022-01-04':'2026-06-12']
    pos = pos.loc['2022-01-04':'2026-06-12']
    ret2 = d2['ret'].loc['2022-01-04':'2026-06-12']
    nav = (1 + r).cumprod()
    yrs = len(r) / 242
    ann = nav.iloc[-1] ** (1 / yrs) - 1
    vol = r.std() * np.sqrt(242)
    dd = (nav / nav.cummax() - 1).min()
    navb = (1 + ret2).cumprod()
    annb = navb.iloc[-1] ** (1 / yrs) - 1
    volb = ret2.std() * np.sqrt(242)
    ddb = (navb / navb.cummax() - 1).min()
    return dict(score=sc, total=round((nav.iloc[-1] - 1) * 100, 2), ann=round(ann * 100, 2),
                vol=round(vol * 100, 2), sharpe=round(ann / vol, 2), maxdd=round(dd * 100, 2),
                avg_pos=round(float(pos.mean() * 100), 1), trades=int((pos.diff().abs() > 0.05).sum()),
                bh_total=round((navb.iloc[-1] - 1) * 100, 2), bh_ann=round(annb * 100, 2),
                bh_vol=round(volb * 100, 2), bh_sharpe=round(annb / volb, 2), bh_maxdd=round(ddb * 100, 2))

res = [sim(c) for c in ['C_core', 'C_v1', 'C_strat', 'C_equal', 's_B3']]
out = pd.DataFrame(res)
out.to_csv('out/strategy_sim_compare.csv', index=False, encoding='utf-8-sig')
print(out.to_string(index=False))

ext_cols = ['s_E1', 's_E2', 's_E3', 's_E4', 's_E5']
df['ext_full'] = df[ext_cols].notna().all(axis=1)
df['s_E_ext_full'] = df[ext_cols].mean(axis=1)
df['C_ext_full'] = 0.25 * df['s_E_ext_full'] + 0.45 * df['s_S'] + 0.30 * df['s_V']
d = df[df.ext_full]
rows = []
for c in ['s_E', 's_E_ext_full', 'C_v1', 'C_ext_full', 'C_core']:
    row = {'score': c, 'n': len(d)}
    for h in [20, 60, 120]:
        m = pd.concat([d[c], d[f'fwd{h}']], axis=1).dropna()
        row[f'ic_h{h}'] = round(m.iloc[:, 0].rank().corr(m.iloc[:, 1].rank()), 3)
    rows.append(row)
ext = pd.DataFrame(rows)
ext.to_csv('out/extended_env_test.csv', index=False, encoding='utf-8-sig')
print('\nEXT')
print(ext.to_string(index=False))
print('ext sample', d.index.min().date(), d.index.max().date(), len(d))

pcr = pd.read_csv('/Users/yangguang/WorkBuddy/市场交易信号研究/feasibility_3videos_2026-12-15/cffex_opt/cffex_index_options_pcr_2026.csv', parse_dates=['date'])
parts = {}
for prod in ['IO', 'HO']:
    x = pcr[pcr['prod'] == prod].set_index('date').sort_index()['pcr_oi']
    m = x.rolling(20).mean()
    sd = x.rolling(20).std(ddof=1)
    parts[prod] = pd.DataFrame({'pcr': x, 'lo': m - 2 * sd, 'up': m + 2 * sd})
j = parts['IO'].join(parts['HO'], lsuffix='_io', rsuffix='_ho')
j['io_break'] = j['pcr_io'] < j['lo_io']
j['ho_break'] = j['pcr_ho'] < j['lo_ho']
j = j.join(df[['close', 'fwd5', 'fwd20', 'fwd60']], how='left')
j['pattern'] = np.select([j.io_break & j.ho_break, j.io_break & ~j.ho_break, ~j.io_break & j.ho_break],
                         ['double_break', 'io_only', 'ho_only'], 'none')
j.to_csv('out/pcr_events_2026.csv', encoding='utf-8-sig')
summ = j.groupby('pattern').agg(n=('pcr_io', 'size'),
                               mean_fwd5=('fwd5', lambda s: s.mean() * 100),
                               mean_fwd20=('fwd20', lambda s: s.mean() * 100),
                               mean_fwd60=('fwd60', lambda s: s.mean() * 100),
                               n_fwd60=('fwd60', 'count')).round(2)
summ.to_csv('out/pcr_event_summary.csv', encoding='utf-8-sig')
print('\nPCR')
print(summ.to_string())
