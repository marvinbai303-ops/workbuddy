import pandas as pd, numpy as np, json, os, shutil, html
OUT='structure_out'
DST='/Users/yangguang/WorkBuddy/市场交易信号研究/douyin_research/结构层_实测_2026-12-15'
os.makedirs(DST,exist_ok=True)
# ---------- B1 ----------
b1=json.load(open(os.path.join(OUT,'b1_summary.json')))
pd.DataFrame([b1]).to_csv(os.path.join(DST,'B1_总市值GDP.csv'),index=False,encoding='utf-8-sig')
# ---------- B2 ----------
# rebuild 700082 10y series
def load_pe(files):
    dfs=[]
    for f in files:
        df=pd.read_csv(os.path.join('raw3',f),encoding='utf-8-sig',dtype={'日期':str})
        col=[c for c in df.columns if 'PE' in c][0]
        df=df.rename(columns={col:'pe'})
        df['date']=pd.to_datetime(df['日期'],format='%Y%m%d',errors='coerce')
        df['pe']=pd.to_numeric(df['pe'],errors='coerce')
        dfs.append(df[['date','pe']].dropna())
    x=pd.concat(dfs).drop_duplicates('date').sort_values('date')
    return x[x.date.dt.weekday<5].set_index('date')['pe']
pe082=load_pe(['pe_700082_2016_2018.csv','pe_700082_10y.csv','pe_700082_5y.csv'])
cur=pe082.iloc[-1]
b2=pd.DataFrame({'pe':pe082})
b2['pct_5y']=b2['pe'].where(b2.index>=pd.Timestamp('2021-12-15')).rank(pct=True)*100
b2['pct_10y']=b2['pe'].where(b2.index>=pd.Timestamp('2016-12-15')).rank(pct=True)*100
b2.index.name='date'
b2.to_csv(os.path.join(DST,'B2_700082_PE_10年日序列.csv'),encoding='utf-8-sig')
b2s=json.load(open(os.path.join(OUT,'b2_b3_summary.json')))
pd.DataFrame([{'date':'2026-12-14','index':'700082.TI','pe':b2s['b2']['5y']['pe'],
 'pct_below_5y':round(b2s['b2']['5y']['pct_below'],1),'pct_below_10y':round(b2s['b2']['10y']['pct_below'],1),
 'min_5y':round(b2s['b2']['5y']['min'],2),'max_5y':round(b2s['b2']['5y']['max'],2),'median_5y':round(b2s['b2']['5y']['median'],2),
 'min_10y':round(b2s['b2']['10y']['min'],2),'max_10y':round(b2s['b2']['10y']['max'],2),'median_10y':round(b2s['b2']['10y']['median'],2)}]).to_csv(os.path.join(DST,'B2_等权PE分位汇总.csv'),index=False,encoding='utf-8-sig')
# ---------- B3 ----------
b3=pd.read_csv(os.path.join(OUT,'b3_spread_daily.csv'),index_col=0,parse_dates=True)
b3.to_csv(os.path.join(DST,'B3_股债利差_5年滚动轨道_2006_2026.csv'),encoding='utf-8-sig')
cur3=b3.iloc[-1]
pd.DataFrame([{'date':str(b3.index[-1].date()),'pe_700001':cur3['pe'],'ey_pct':round(cur3['ey'],3),'y10_pct':cur3['y10'],
 'spread_pp':round(cur3['spread'],3),'mean5y':round(cur3['mean5'],3),'std5y':round(cur3['std5'],3),
 'lo1':round(cur3['lo1'],3),'up1':round(cur3['up1'],3),'lo2':round(cur3['lo2'],3),'up2':round(cur3['up2'],3),
 'z5y':round(cur3['z5'],2),'pct_5y':round(cur3['pct5y'],1),'pct_20y':round(b2s['b3_spread_20y_pct'],1)}]).to_csv(os.path.join(DST,'B3_当前读数.csv'),index=False,encoding='utf-8-sig')
# ---------- B4 ----------
b4=pd.DataFrame([
 {'quarter':'2025Q3','total_shares_yi':None,'total_mv_yi':38144,'n_companies':None,'source':'深圳商报/读创（引用Wind）','url':'https://gu.qq.com/resources/shy/news/detail-v2/index.html?t=1#/index?_tentrees_trans=0&id=SN2026110217330897217c00','note':'同比口径，仅作参考'},
 {'quarter':'2026Q1','total_shares_yi':5746,'total_mv_yi':44100,'n_companies':1038,'source':'《财经》/Wind','url':'https://www.mycaijing.com/article/detail/568553?source_id=40','note':'金融3.84万亿占八成以上；中央汇金系持金融3.27万亿占74%'},
 {'quarter':'2026Q2','total_shares_yi':5553,'total_mv_yi':38800,'n_companies':656,'source':'《财经》/Wind','url':'http://yuanchuang.caijing.com.cn/2026/0903/5181825.shtml','note':'金融3.56万亿占九成以上'},
 {'quarter':'2026Q3','total_shares_yi':5554,'total_mv_yi':43800,'n_companies':647,'source':'《财经》/Wind','url':'https://www.21jingji.com/article/20261103/herald/890497ddb94b30a65e4a8c8e66a51a75.html','note':'金融4.09万亿占93%；中央汇金35572亿、社保5571亿、证金2172亿、证金资管368亿；深圳商报口径829家/43845亿'},
])
b4.to_csv(os.path.join(DST,'B4_国家队持仓_季度外部汇总.csv'),index=False,encoding='utf-8-sig')
# ---------- B6 ----------
sig=pd.read_csv(os.path.join(OUT,'etf_signals_full.csv'),index_col=0,parse_dates=True)
idx=pd.read_csv(os.path.join(OUT,'index_000300.csv'),parse_dates=['date']).set_index('date')
s=sig['ts250_r5']
m=s.rolling(250,min_periods=120).mean(); sd=s.rolling(250,min_periods=120).std()
out=pd.DataFrame({'signal_ts250_r5':s,'mean250':m,'std250':sd,'lo1':m-sd,'up1':m+sd,'lo2':m-2*sd,'up2':m+2*sd,'n_funds':sig['n_funds']})
out=out.join(idx[['close','ret','fwd5','fwd20','fwd60']])
out.index.name='date'
out.to_csv(os.path.join(DST,'B6_ETF份额速率信号_ts250_r5.csv'),encoding='utf-8-sig')
cur6=out.iloc[-1]
print('B6 current',cur6.to_dict())
ev=json.load(open(os.path.join(OUT,'etf_eval_full.json')))
sel=[r for r in ev if r['name'] in ['ts250_r5','ts120_r1','ts120_r5','ts120_r20','ts250_r1','ts250_r20']]
pd.DataFrame([{'name':r['name'],'n':r['n'],'corr_past20':r['corr_past20'],'corr_fwd5':r['corr_fwd5'],'corr_fwd20':r['corr_fwd20'],
 'ols_t_signal':r['ols_fwd20_sig_t'],'up2_days':r['w250_k2']['up_days'],'up2_fwd20':r['w250_k2']['up_fwd20'],'up2_hit20':r['w250_k2']['up_hit20'],
 'lo2_days':r['w250_k2']['lo_days'],'lo2_fwd20':r['w250_k2']['lo_fwd20'],'lo2_hit_down20':r['w250_k2']['lo_hit_down20'],
 'cross_up_n':r['w250_k2']['cross_up_n'],'cross_dn_n':r['w250_k2']['cross_dn_n'],'idx_pct_at_up2':r.get('idx_pct_at_up2'),'idx_pct_at_lo2':r.get('idx_pct_at_lo2')} for r in sel]).to_csv(os.path.join(DST,'B6_参数敏感性对比.csv'),index=False,encoding='utf-8-sig')
# ---------- simple SVG for B3 ----------
def svg_line(df, cols, colors, labels, path, title, w=1100, h=420, ylab=''):
    pad_l,pad_r,pad_t,pad_b=70,30,40,40
    x0,x1=df.index.min(),df.index.max()
    vals=df[cols].values.flatten(); vals=vals[~np.isnan(vals)]
    ymin,ymax=float(np.nanmin(vals)),float(np.nanmax(vals)); span=ymax-ymin or 1; ymin-=span*0.08; ymax+=span*0.08
    X=lambda d: pad_l+(d-x0).total_seconds()/(x1-x0).total_seconds()*(w-pad_l-pad_r)
    Y=lambda v: h-pad_b-(v-ymin)/(ymax-ymin)*(h-pad_t-pad_b)
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="Helvetica,Arial,sans-serif">',
           f'<rect width="100%" height="100%" fill="#ffffff"/>',f'<text x="{pad_l}" y="24" font-size="16" font-weight="bold" fill="#222">{html.escape(title)}</text>']
    # grid
    for i in range(5):
        v=ymin+(ymax-ymin)*i/4; y=Y(v)
        parts.append(f'<line x1="{pad_l}" y1="{y:.1f}" x2="{w-pad_r}" y2="{y:.1f}" stroke="#e6e6e6"/>')
        parts.append(f'<text x="{pad_l-8}" y="{y+4:.1f}" font-size="10" text-anchor="end" fill="#666">{v:.2f}</text>')
    # x labels by year
    yrs=pd.date_range(x0.normalize().replace(month=1,day=1),x1,freq='YS')
    for yr in yrs:
        x=X(yr)
        parts.append(f'<line x1="{x:.1f}" y1="{pad_t}" x2="{x:.1f}" y2="{h-pad_b}" stroke="#f0f0f0"/>')
        parts.append(f'<text x="{x:.1f}" y="{h-pad_b+16}" font-size="9" text-anchor="middle" fill="#666">{yr.year}</text>')
    for col,color in zip(cols,colors):
        pts=[]
        for d,v in df[col].items():
            if pd.notna(v): pts.append(f'{X(d):.1f},{Y(v):.1f}')
        parts.append(f'<polyline fill="none" stroke="{color}" stroke-width="1.6" points="{" ".join(pts)}"/>')
    # legend
    lx=pad_l+10
    for col,color,lab in zip(cols,colors,labels):
        parts.append(f'<line x1="{lx}" y1="{pad_t+10}" x2="{lx+18}" y2="{pad_t+10}" stroke="{color}" stroke-width="2"/><text x="{lx+22}" y="{pad_t+14}" font-size="10" fill="#444">{html.escape(lab)}</text>')
        lx+=len(lab)*11+34
    parts.append(f'<text x="{pad_l}" y="{h-6}" font-size="10" fill="#888">{html.escape(ylab)}</text></svg>')
    open(path,'w').write('\n'.join(parts))
svg_line(b3[['spread','up2','lo2','mean5']],['up2','mean5','lo2','spread'],['#c0392b','#7f8c8d','#2e86c1','#1a1a1a'],
         ['均值±2σ上轨','5年均值','均值-2σ下轨','股债利差'],os.path.join(DST,'B3_股债利差与轨道.svg'),'B3 股债利差（1/PE_TTM − 10Y国债）与5年滚动±2σ轨道，2006-12~2026-12',ylab='单位：百分点（pp）；数据：iFinD 700001.TI PE_TTM、中债10Y')
# ---------- simple SVG for B6 ----------
d=out.dropna(subset=['signal_ts250_r5'])
# downsample? 1250 points fine
q=d[['signal_ts250_r5','up2','lo2','mean250']].copy()
q['idx_norm']=d['close']/d['close'].iloc[0]*1.0  # separate scale not used
# instead two-panel? just signal + bands
svg_line(q,['up2','mean250','lo2','signal_ts250_r5'],['#c0392b','#7f8c8d','#2e86c1','#1a1a1a'],
         ['+2σ上轨','250日均值','-2σ下轨','份额速率信号'],os.path.join(DST,'B6_ETF份额速率信号.svg'),'B6 20只宽基ETF份额变化速率（各ETF按250日z标准化后等权，5日对数变化率；250日±2σ轨道）',ylab='信号为z值；样本2021-2026，要求≥8只可用ETF')
print('deliverables in',DST)
