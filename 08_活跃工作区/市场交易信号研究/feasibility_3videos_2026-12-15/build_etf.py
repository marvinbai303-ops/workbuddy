import pandas as pd, numpy as np, json, os
BASE='raw3'; OUT='structure_out'; os.makedirs(OUT,exist_ok=True)
# index
kp="/Users/yangguang/.workbuddy/projects/Users-yangguang-WorkBuddy-市场交易信号研究/e32afe91-3fb5-413e-8c7a-5cc961a84eab/tool-results/mcp-wind-finance-get_index_kline-1797326994226-cba67e.txt"
j=json.load(open(kp))
rows=j['data']['rows']; cols=[c['name'] for c in j['data']['columns']]
k=pd.DataFrame(rows,columns=cols)
k['date']=pd.to_datetime(k['TIME'].str[:10]); k['close']=k['MATCH'].astype(float)
idx=k[['date','close']].sort_values('date').reset_index(drop=True)
idx['ret']=idx['close'].pct_change()
for h in [5,20,60]:
    idx[f'fwd{h}']=idx['close'].shift(-h)/idx['close']-1
idx['past20']=idx['close']/idx['close'].shift(20)-1
print('index',len(idx),idx.date.min().date(),idx.date.max().date())

files={'588000':'etf_588000.csv','159915':'etf_159915.csv','563360':'etf_563360.csv','588080':'etf_588080.csv','159352':'etf_159352.csv','159338':'etf_159338.csv','510300':'etf_510300_2021_2026.csv','560010':'etf_560010.csv','512100':'etf_512100.csv','510500':'etf_510500.csv','159361':'etf_159361.csv','159845':'etf_159845.csv','159949':'etf_159949.csv','510050':'etf_510050.csv','159952':'etf_159952.csv','512050':'etf_512050.csv','510310':'etf_510310.csv','159633':'etf_159633.csv','159919':'etf_159919.csv','510210':'etf_510210.csv'}
shares={}
for code,f in files.items():
    df=pd.read_csv(os.path.join(BASE,f),encoding='utf-8-sig',dtype={'日期':str})
    vcol='基金份额' if '基金份额' in df.columns else '基金份额合计'
    df=df[df['证券代码'].str.startswith(code)]
    df['date']=pd.to_datetime(df['日期'],format='%Y%m%d',errors='coerce')
    df['s']=pd.to_numeric(df[vcol],errors='coerce')
    df=df.dropna(subset=['date','s']).drop_duplicates('date').sort_values('date')
    shares[code]=df.set_index('date')['s']
    print(code,len(df),df.date.min().date(),df.date.max().date(),'first',df.s.iloc[0],'last',df.s.iloc[-1])
# align to trading days
panel=pd.DataFrame(index=idx['date'])
for code,s in shares.items():
    # use value at date; if missing, ffill up to 7 days
    x=s.reindex(panel.index.union(s.index)).sort_index().ffill(limit=7)
    panel[code]=x.reindex(panel.index)
panel.to_csv(os.path.join(OUT,'etf_shares_trading.csv'))
idx.to_csv(os.path.join(OUT,'index_000300.csv'),index=False)
print('panel',panel.shape); print(panel.notna().sum().to_dict())
# identify jumps >30% daily
for code in panel:
    s=panel[code]; r=np.log(s).diff()
    big=r[abs(r)>0.3]
    if len(big): print('big jump',code,big.head(5).round(3).to_dict())
