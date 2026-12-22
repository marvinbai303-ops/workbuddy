# -*- coding: utf-8 -*-
"""Build point-in-time feature panel for the 3-layer A-share system."""
import pandas as pd, numpy as np, json, os
BASE='/Users/yangguang/WorkBuddy/市场交易信号研究'
FEAS=BASE+'/feasibility_3videos_2026-12-15'
OUT='data'; os.makedirs(OUT,exist_ok=True)

def clip01(x): return x.clip(-1,1)

# ---------- 1. Index (CSI300) ----------
idx=pd.read_csv(FEAS+'/structure_out/index_000300.csv',parse_dates=['date'])[['date','close']].dropna().sort_values('date').reset_index(drop=True)
idx=idx.drop_duplicates('date')
for h in [5,20,60,120]:
    idx[f'fwd{h}']=idx['close'].shift(-h)/idx['close']-1
idx['past20']=idx['close']/idx['close'].shift(20)-1
idx=idx.set_index('date')
print('index',len(idx),idx.index.min().date(),idx.index.max().date())

# ---------- 1b. B3 load (also trading calendar) ----------
b3=pd.read_csv(FEAS+'/structure_out/b3_spread_daily.csv',parse_dates=['date']).set_index('date')

# ---------- 2. CSI300 PE TTM (environment E1) ----------
dfs=[]
for f in ['raw/csi300_pe_ttm_2016_2018.csv','raw/csi300_pe_ttm_full.csv']:
    x=pd.read_csv(f,encoding='utf-8-sig',dtype={'日期':str})
    x=x.rename(columns={x.columns[3]:'pe'})
    x['date']=pd.to_datetime(x['日期'],format='%Y%m%d',errors='coerce')
    x['pe']=pd.to_numeric(x['pe'],errors='coerce')
    dfs.append(x[['date','pe']].dropna())
pe300=pd.concat(dfs).drop_duplicates('date').sort_values('date').set_index('date')['pe']
# actual trading calendar from b3 (2006-2026, 242/yr)
_cal=b3.index
pe300_cal=pe300.reindex(pe300.index.union(_cal)).sort_index().ffill(limit=7).reindex(_cal)
def rolling_pct_full(s,win=1250,minp=1000):
    return s.rolling(win,min_periods=minp).apply(lambda w:(w<=w[-1]).mean(),raw=True)
E1_pct_full=rolling_pct_full(pe300_cal,1250,1000).reindex(idx.index)
pe300=pe300.reindex(idx.index)
print('pe300',pe300.notna().sum(),'E1_pct first',E1_pct_full.first_valid_index().date())

# ---------- 3. 700082 equal-weight PE (B2) ----------
_d=[]
for _f in ['pe_700082_2016_2018.csv','pe_700082_10y.csv','pe_700082_5y.csv']:
    _x=pd.read_csv(FEAS+'/raw3/'+_f,encoding='utf-8-sig',dtype={'日期':str})
    _col=[c for c in _x.columns if 'PE' in c][0]
    _x['date']=pd.to_datetime(_x['日期'],format='%Y%m%d',errors='coerce'); _x['pe']=pd.to_numeric(_x[_col],errors='coerce')
    _d.append(_x[['date','pe']].dropna())
pe082=pd.concat(_d).drop_duplicates('date').sort_values('date').set_index('date')['pe']
pe082_cal=pe082.reindex(pe082.index.union(_cal)).sort_index().ffill(limit=7).reindex(_cal)
B2_pct_full=rolling_pct_full(pe082_cal,1250,1000).reindex(idx.index)
print('pe082',len(pe082),pe082.index.min().date(),pe082.index.max().date(),'B2_pct first',B2_pct_full.first_valid_index().date())
# ---------- 4. B6 ETF signal ----------
etf=pd.read_csv(FEAS+'/structure_out/etf_signals_full.csv',parse_dates=['date']).set_index('date')

# ---------- 5. Fuyao breadth daily ----------
br=pd.read_csv('raw/fy_daily_breadth_2016_2026.csv',parse_dates=['date']).sort_values('date').set_index('date')
br=br[br.index<=idx.index.max()]
br['p']=100*br['A']/(br['A']+br['D']+br['U'])
br['q']=100*br['Ea']/(br['Ea']+br['Ed'])
br['gap']=br['q']-br['p']
br['trin']=(br['A']/br['D'])/(br['Ea']/br['Ed'])
net=(br['A']-br['D']).astype(float)
e19=np.empty(len(net)); e39=np.empty(len(net))
e19[0]=net.iloc[0]; e39[0]=net.iloc[0]
for i in range(1,len(net)):
    v=net.iloc[i]; e19[i]=0.10*v+0.90*e19[i-1]; e39[i]=0.05*v+0.95*e39[i-1]
br['mcl']=e19-e39
br['vr']=br['Etot']/br['Etot'].rolling(20,min_periods=20).mean()

# ---------- 6. Macro (extended env, 2024+) ----------
mac=pd.read_csv(FEAS+'/raw2/ifind_edb_3series.csv',encoding='utf-8-sig',parse_dates=['日期'])
mac=mac.rename(columns={'日期':'date','DR007':'dr007'})
mac['y10']=pd.to_numeric(mac.iloc[:,2],errors='coerce'); mac['usdcnh']=pd.to_numeric(mac.iloc[:,3],errors='coerce')
mac=mac[['date','dr007','y10','usdcnh']].set_index('date').reindex(idx.index)
hib=pd.read_csv(FEAS+'/raw2/ifind_cnh_hibor_on_1w.csv',encoding='utf-8-sig',parse_dates=['日期']).set_index('日期')
hib=hib.reindex(hib.index.union(idx.index)).sort_index().ffill(limit=7).reindex(idx.index)
hib['hibor']=hib.iloc[:,0:2].mean(axis=1)
mac['hibor']=hib['hibor']

# ---------- 7. Assemble ----------
df=pd.DataFrame(index=idx.index)
df['close']=idx['close']; df['past20']=idx['past20']
for h in [5,20,60,120]: df[f'fwd{h}']=idx[f'fwd{h}']
df['pe300']=pe300
df['y10']=b3['y10']
df['pe700082']=pe082.reindex(idx.index)
df['spread']=b3['spread']; df['z5']=b3['z5']; df['pct5y_b3']=b3['pct5y']
df['etf_sig']=etf['ts250_r5']; df['n_funds']=etf['n_funds']
for c in ['A','D','U','p','q','gap','trin','mcl','vr','Etot']: df[c]=br[c]
for c in ['dr007','usdcnh','hibor']: df[c]=mac[c]

# rolling features
def rolling_pct(s,win=1250,minp=1000):
    return s.rolling(win,min_periods=minp).apply(lambda w:(w<=w[-1]).mean(),raw=True)
def roll_pct_short(s,win=250,minp=200):
    return s.rolling(win,min_periods=minp).apply(lambda w:(w<=w[-1]).mean(),raw=True)
def zs(s,win=250,minp=200,ddof=1):
    m=s.rolling(win,min_periods=minp).mean(); sd=s.rolling(win,min_periods=minp).std(ddof=ddof)
    return (s-m)/sd

df['E1_pct']=E1_pct_full
df['dy20']=df['y10']-df['y10'].shift(20)
df['E2_z']=zs(df['dy20'])
df['B2_pct']=B2_pct_full
# extended
df['E3_z']=zs(df['dr007']-df['dr007'].rolling(250,min_periods=200).mean())
df['dln_fx20']=np.log(df['usdcnh'])-np.log(df['usdcnh'].shift(20))
df['E4_z']=zs(df['dln_fx20'])
df['hib_spread']=df['hibor']-df['hibor'].rolling(250,min_periods=200).mean()
df['E5_z']=zs(df['hib_spread'])
# vol
df['p_pct']=roll_pct_short(df['p'],250,200)
df['mcl_pct']=roll_pct_short(df['mcl'],250,200)
df['gap_z']=zs(df['gap'],250,200)
df['trin_z']=zs(df['trin'],250,200)

# ---------- 8. scores ----------
df['s_E1']=1-2*df['E1_pct']
df['s_E2']=-clip01(df['E2_z']/1.5)
df['s_E']=df[['s_E1','s_E2']].mean(axis=1)
df['s_E_ext']=df[['s_E1','s_E2']].mean(axis=1)  # filled below
ext=pd.DataFrame({
 's_E3':-clip01(df['E3_z']/1.5),
 's_E4':-clip01(df['E4_z']/1.5),
 's_E5':-clip01(df['E5_z']/1.5),
}).reindex(df.index)
df['s_E_ext']=pd.concat([df[['s_E1','s_E2']],ext],axis=1).mean(axis=1,skipna=True)
df['s_E3']=ext['s_E3']; df['s_E4']=ext['s_E4']; df['s_E5']=ext['s_E5']

df['s_B2']=1-2*df['B2_pct']
df['s_B3']=clip01(df['z5']/1.5)
df['s_B6']=clip01(df['etf_sig']/1.5).where(df['n_funds']>=8)
df['s_S']=df[['s_B2','s_B3','s_B6']].mean(axis=1,skipna=True)

df['s_p']=1-2*df['p_pct']
df['s_gap']=clip01(df['gap_z']/1.5)
df['s_mcl']=1-2*df['mcl_pct']
df['s_V']=df[['s_p','s_gap','s_mcl']].mean(axis=1)

# composites
df['C_equal']=(df['s_E']+df['s_S']+df['s_V'])/3
df['C_tac']=0.25*df['s_E']+0.45*df['s_S']+0.30*df['s_V']
df['C_strat']=0.50*df['s_E']+0.50*df['s_S']
df['C_fast']=0.10*df['s_E']+0.30*df['s_S']+0.60*df['s_V']
df['C_ext']=0.25*df['s_E_ext']+0.45*df['s_S']+0.30*df['s_V']

df.to_csv(OUT+'/feature_panel.csv',encoding='utf-8-sig')
print('panel',df.shape)
cols=['s_E1','s_E2','s_B2','s_B3','s_B6','s_p','s_gap','s_mcl','s_E','s_S','s_V','C_equal','C_tac','C_strat','C_ext']
print('\ncoverage (non-null counts by start):')
for c in cols:
    s=df[c].dropna(); print(f'{c:8s} n={len(s):5d} first={s.index.min().date()} last={s.index.max().date()}')
print('\nlatest 2026-12-14:')
print(df.loc['2026-12-14',['pe300','E1_pct','y10','dy20','E2_z','s_E1','s_E2','s_E','pe700082','B2_pct','z5','s_B3','etf_sig','s_B6','s_S','p','p_pct','gap','gap_z','mcl','mcl_pct','s_p','s_gap','s_mcl','s_V','C_equal','C_tac','C_strat','C_fast']].round(3).to_string())
# validate mcl vs iFinD series
try:
    m=pd.read_csv(BASE+'/douyin_research/mcl_ifind_include_st_2026-11-17/mcl_daily.csv')
    m['date']=pd.to_datetime(m['date']); m=m.set_index('date')['mcl']
    common=df.index.intersection(m.index)
    diff=(df.loc[common,'mcl']-m.loc[common]).abs()
    print('\nMCL validate vs iFinD (different pool) common',len(common),'max diff %.1f mean diff %.1f'%(diff.max(),diff.mean()))
    print(pd.DataFrame({'fuyao':df.loc[common[-3:],'mcl'],'ifind':m.loc[common[-3:]]}))
except Exception as e: print('mcl validate err',e)
