# -*- coding: utf-8 -*-
"""Layer-level majority vote of bottom factors and horizon win-rate test.

Rules:
  - Each bottom factor yields a binary vote (1=看多, 0=看空) from its sign/threshold.
  - Layer verdict = 1 (看多) iff bullish votes STRICTLY exceed half of available factors; else 0 (看空).
    Ties count as 看空. Missing factors are excluded from the denominator; at least 2 available
    factors are required for a valid vote (environment requires 3).
  - Sample: 2022-01-04 to 2026-06-12 (1,074 trading days, T+120 available).
  - Win: 看多 and fwd>0, or 看空 and fwd<0. Flat (fwd=0) counts as non-win.
"""
import pandas as pd, numpy as np, json, os
pd.set_option('display.width', 220)
OUT = 'out'; os.makedirs(OUT, exist_ok=True)
df = pd.read_csv('data/feature_panel_bt.csv', index_col=0, parse_dates=True)
idx = df.index

def load_series(path, valname):
    x = pd.read_csv(path, encoding='utf-8-sig', dtype={'日期': str})
    x = x.rename(columns={x.columns[0]: 'date', x.columns[1]: 'value'})
    x['date'] = pd.to_datetime(x['date'], errors='coerce')
    x['value'] = pd.to_numeric(x['value'], errors='coerce')
    x = x.dropna().drop_duplicates('date').sort_values('date').set_index('date')['value']
    y = x.reindex(x.index.union(idx)).sort_index().ffill(limit=7).reindex(idx)
    y.name = valname
    return y

ncd = load_series('raw/ifind_ncd_aaa_1y_2019_2026.csv', 'ncd_1y_aaa')
us10 = load_series('raw/ifind_us10y_2019_2026.csv', 'us10y')

def flag(valid, cond):
    valid = pd.Series(valid, index=idx).fillna(False).astype(bool)
    cond = pd.Series(cond, index=idx).fillna(False).astype(bool)
    out = pd.Series(np.nan, index=idx, dtype=float)
    m = valid & cond.notna()
    out.loc[m] = cond.loc[m].astype(float).values
    return out

# ---------- environment factor flags ----------
e = {}
e['E1_PE分位'] = flag(df['E1_pct'].notna(), df['E1_pct'] < 0.5)
e['E2_10Y20日'] = flag(df['dy20'].notna(), df['dy20'] < 0)
dr_ma = df['dr007'].rolling(250, min_periods=200).mean()
e['E3_DR007'] = flag(df['dr007'].notna() & dr_ma.notna(), df['dr007'] < dr_ma)
e['E4_USDCNH20日'] = flag(df['usdcnh'].notna() & df['usdcnh'].shift(20).notna(), df['usdcnh'] < df['usdcnh'].shift(20))
hib_ma = df['hibor'].rolling(250, min_periods=200).mean()
e['E5_CNHHIBOR'] = flag(df['hibor'].notna() & hib_ma.notna(), df['hibor'] < hib_ma)
# OMO 20 trading-day cumulative net injection (2026 only); op dates mapped to next trading day
omo = pd.read_csv('/Users/yangguang/WorkBuddy/市场交易信号研究/douyin_research/环境层_PBOC_OMO/daily_omo_net_2026.csv', encoding='utf-8-sig', parse_dates=['date'])
omo['omo_net'] = pd.to_numeric(omo['omo_net'], errors='coerce')
pos = idx.searchsorted(omo['date'].values, side='left')
ok = pos < len(idx)
tmp = pd.DataFrame({'tdate': idx[pos[ok]], 'v': omo['omo_net'].values[ok]}).groupby('tdate')['v'].sum()
omo_daily = pd.Series(np.nan, index=idx, dtype=float)
start_omo = tmp.index.min()
omo_daily.loc[omo_daily.index >= start_omo] = 0.0
omo_daily.loc[tmp.index] = tmp.values
omo20 = omo_daily.rolling(20, min_periods=20).sum()
e['E6_OMO20日'] = flag(omo20.notna(), omo20 > 0)
ncd_ma = ncd.rolling(250, min_periods=200).mean()
e['E7_NCD1Y'] = flag(ncd.notna() & ncd_ma.notna(), ncd < ncd_ma)
spread_cnus = df['y10'] - us10
e['E8_中美利差'] = flag(spread_cnus.notna() & spread_cnus.shift(20).notna(), spread_cnus > spread_cnus.shift(20))

# ---------- structure factor flags ----------
s = {}
s['B2_等权PE分位'] = flag(df['B2_pct'].notna(), df['B2_pct'] < 0.5)
s['B3_股债利差'] = flag(df['z5'].notna(), df['z5'] > 0)
s['B6_ETF份额'] = flag(df['etf_sig'].notna() & (df['n_funds'] >= 8), df['etf_sig'] > 0)

# ---------- volatility factor flags ----------
v = {}
v['C1_广度p'] = flag(df['p'].notna(), df['p'] > 50)
v['C2_额价差'] = flag(df['gap'].notna(), df['gap'] > 0)
v['C3_TRIN'] = flag(df['trin'].notna(), df['trin'] < 1)
# C5 PCR: IO (300PCR) 20-day mean; low PCR relative to 20d mean = more call activity = 看多
pcr = pd.read_csv('/Users/yangguang/WorkBuddy/市场交易信号研究/feasibility_3videos_2026-12-15/cffex_opt/cffex_index_options_pcr_2026.csv', parse_dates=['date'])
io = pcr[pcr['prod'] == 'IO'].set_index('date')['pcr_oi'].sort_index()
io = io.reindex(io.index.union(idx)).sort_index().ffill(limit=7).reindex(idx)
io_ma20 = io.rolling(20, min_periods=20).mean()
v['C5_PCR'] = flag(io.notna() & io_ma20.notna(), io < io_ma20)

def vote(fdict, min_n):
    F = pd.DataFrame(fdict)
    n = F.notna().sum(axis=1)
    b = (F == 1).sum(axis=1)
    out = pd.Series(np.nan, index=F.index)
    ok = n >= min_n
    out.loc[ok] = (b.loc[ok] > n.loc[ok] / 2).astype(float)
    return out, n, b, F

env_v, env_n, env_b, ENV = vote(e, 3)
str_v, str_n, str_b, STR = vote(s, 2)
vol_v, vol_n, vol_b, VOL = vote(v, 2)
layers = pd.DataFrame({'env_vote': env_v, 'str_vote': str_v, 'vol_vote': vol_v,
                        'env_n': env_n, 'env_bull': env_b, 'str_n': str_n, 'str_bull': str_b,
                        'vol_n': vol_n, 'vol_bull': vol_b})
for c in ENV.columns: layers['env__' + c] = ENV[c]
for c in STR.columns: layers['str__' + c] = STR[c]
for c in VOL.columns: layers['vol__' + c] = VOL[c]
# three-layer majority (strict >1.5 of 3)
three_ok = layers[['env_vote', 'str_vote', 'vol_vote']].notna().all(axis=1)
three = pd.Series(np.nan, index=idx)
three.loc[three_ok] = (layers.loc[three_ok, ['env_vote', 'str_vote', 'vol_vote']].sum(axis=1) > 1.5).astype(float)
layers['three_vote'] = three
layers['three_n'] = layers[['env_vote', 'str_vote', 'vol_vote']].notna().sum(axis=1).replace(0, np.nan)
layers.to_csv(OUT + '/vote_signals_daily.csv', encoding='utf-8-sig')

START, END = '2022-01-04', '2026-06-12'
d = df.loc[START:END]
L = layers.reindex(d.index)
HORIZONS = [1, 3, 5, 10, 20, 60, 120]

def nw_t(x, lag):
    x = np.asarray(x)
    n = len(x)
    mu = x.mean(); e = x - mu
    S = (e @ e) / n
    for l in range(1, min(lag, n - 1) + 1):
        w = 1 - l / (lag + 1)
        S += 2 * w * (e[l:] @ e[:-l]) / n
    se = np.sqrt(max(S, 1e-14) / n)
    return mu / se

rows = []
def evaluate(name, verdict):
    for h in HORIZONS:
        f = d[f'fwd{h}']
        m = verdict.notna() & f.notna()
        vv = verdict[m].astype(int); ff = f[m]
        bull = vv == 1; bear = vv == 0
        up = ff > 0; down = ff < 0
        n = int(len(ff)); nb = int(bull.sum()); ns = int(bear.sum())
        wb = float(up[bull].mean()) if nb else np.nan
        ws = float(down[bear].mean()) if ns else np.nan
        wins = int(((up & bull) | (down & bear)).sum())
        w = wins / n if n else np.nan
        base_up = float(up.mean()) if n else np.nan
        base_down = float(down.mean()) if n else np.nan
        expected = (nb * base_up + ns * base_down) / n if n else np.nan
        signed = np.where(bull, ff.values, -ff.values)
        mean_signed = float(signed.mean() * 100) if n else np.nan
        t = float(nw_t(signed, h)) if n > 2 else np.nan
        rows.append(dict(layer=name, horizon=h, n=n, bull_n=nb, bear_n=ns,
                         win_overall=w * 100, win_bull=wb * 100, win_bear=ws * 100,
                         base_up=base_up * 100, base_down=base_down * 100,
                         base_expected_win=expected * 100, excess_vs_base=(w - expected) * 100,
                         mean_signed_ret_pct=mean_signed, nw_t=t))

evaluate('环境层', L['env_vote'])
evaluate('结构层', L['str_vote'])
evaluate('波动层', L['vol_vote'])
evaluate('三层多数', L['three_vote'])
res = pd.DataFrame(rows)
res.to_csv(OUT + '/vote_winrate_by_horizon.csv', index=False, encoding='utf-8-sig')
print('=== verdict counts by layer (sample days) ===')
for c in ['env_vote', 'str_vote', 'vol_vote', 'three_vote']:
    x = L[c].dropna()
    print(f'{c:10s} n={len(x)} bull={int((x==1).sum())} ({x.mean()*100:.1f}%) bear={int((x==0).sum())}')
print('\n=== factor bull share and coverage in sample ===')
for label, dd in [('ENV', ENV), ('STR', STR), ('VOL', VOL)]:
    x = dd.reindex(d.index)
    print(label, {c: f'cov={x[c].notna().mean()*100:.0f}% bull={x[c].mean()*100:.0f}%' for c in x.columns})

print('\n=== win rates by layer/horizon (all % unless stated) ===')
for lay in ['环境层', '结构层', '波动层', '三层多数']:
    x = res[res.layer == lay]
    print('\n' + lay)
    print(x[['horizon', 'n', 'bull_n', 'bear_n', 'win_overall', 'win_bull', 'win_bear', 'base_expected_win', 'excess_vs_base', 'mean_signed_ret_pct', 'nw_t']].round(2).to_string(index=False))

# summary json: best horizon by raw win rate and by excess
summary = {}
for lay in ['环境层', '结构层', '波动层', '三层多数']:
    x = res[res.layer == lay].copy()
    best_raw = x.loc[x['win_overall'].idxmax()]
    best_ex = x.loc[x['excess_vs_base'].idxmax()]
    summary[lay] = {
        'best_raw_horizon': int(best_raw['horizon']), 'best_raw_win_pct': round(float(best_raw['win_overall']), 2),
        'best_excess_horizon': int(best_ex['horizon']), 'best_excess_pct': round(float(best_ex['excess_vs_base']), 2),
        'best_excess_raw_win_pct': round(float(best_ex['win_overall']), 2),
        'bull_share_pct': round(float(L[{'环境层':'env_vote','结构层':'str_vote','波动层':'vol_vote','三层多数':'three_vote'}[lay]].dropna().mean() * 100), 1),
    }
# current reading 2026-12-14
cur = layers.loc['2026-12-14'] if pd.Timestamp('2026-12-14') in layers.index else layers.iloc[-1]
latest = {
    'date': str(layers.index[-1].date()),
    'env_vote': None if pd.isna(cur['env_vote']) else int(cur['env_vote']),
    'str_vote': None if pd.isna(cur['str_vote']) else int(cur['str_vote']),
    'vol_vote': None if pd.isna(cur['vol_vote']) else int(cur['vol_vote']),
    'three_vote': None if pd.isna(cur['three_vote']) else int(cur['three_vote']),
    'env_n': int(cur['env_n']), 'env_bull': int(cur['env_bull']),
    'str_n': int(cur['str_n']), 'str_bull': int(cur['str_bull']),
    'vol_n': int(cur['vol_n']), 'vol_bull': int(cur['vol_bull']),
    'env_flags': {c: (None if pd.isna(cur['env__' + c]) else int(cur['env__' + c])) for c in ENV.columns},
    'str_flags': {c: (None if pd.isna(cur['str__' + c]) else int(cur['str__' + c])) for c in STR.columns},
    'vol_flags': {c: (None if pd.isna(cur['vol__' + c]) else int(cur['vol__' + c])) for c in VOL.columns},
}
summary['latest'] = latest
json.dump(summary, open(OUT + '/vote_summary.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
print('\n=== summary ===')
print(json.dumps(summary, ensure_ascii=False, indent=1, default=str))
