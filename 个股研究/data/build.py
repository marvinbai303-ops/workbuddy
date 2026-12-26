#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, csv, datetime as dt, os

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(BASE)
D = json.load(open(os.path.join(BASE, 'daily_flow.json'), encoding='utf-8'))

# 原始名称 -> 元数据
META = {
    '黄金股ETF永赢': dict(key='517520', code='517520.SH', short='永赢', name='黄金股ETF永赢', full='永赢中证沪深港黄金产业股票ETF', color='#B8892E'),
    '华夏中证沪深港黄金产业股票ETF': dict(key='159562', code='159562.SZ', short='华夏', name='黄金股ETF华夏', full='华夏中证沪深港黄金产业股票ETF', color='#4E79A7'),
    '黄金股ETF国泰': dict(key='517400', code='517400.SH', short='国泰', name='黄金股ETF国泰', full='国泰中证沪深港黄金产业股票ETF', color='#7E5CA6'),
    '黄金股ETF华安': dict(key='159321', code='159321.SZ', short='华安', name='黄金股ETF华安', full='华安中证沪深港黄金产业股票ETF', color='#E09A3E'),
    '黄金股ETF工银': dict(key='159315', code='159315.SZ', short='工银', name='黄金股ETF工银', full='工银中证沪深港黄金产业股票ETF', color='#8C8F96'),
    '黄金股ETF平安': dict(key='159322', code='159322.SZ', short='平安', name='黄金股ETF平安', full='平安中证沪深港黄金产业股票ETF', color='#4FA3A5'),
}
ORDER = ['517520', '159562', '517400', '159321', '159315', '159322']  # 按期末份额降序
key2name = {v['key']: k for k, v in META.items()}

WD = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']

def f3(v):
    if abs(v) < 0.0005:
        return '0.000'
    return ('+' if v > 0 else '−') + f'{abs(v):.3f}'

def f2(v):
    if abs(v) < 0.005:
        return '0.00'
    return ('+' if v > 0 else '−') + f'{abs(v):.2f}'

# ---------------- 序列 ----------------
funds = []
for k in ORDER:
    m = META[key2name[k]]
    funds.append(dict(key=m['key'], code=m['code'], short=m['short'], name=m['name'], full=m['full'], color=m['color']))

# ---------------- 二级市场成交量（iFinD 日频成交量，原始单位：份） ----------------
code2key = {META[key2name[k]]['code']: k for k in ORDER}
vol_raw = {}  # key -> {date: 亿份}
for fn in ['vol_a.csv', 'vol_b.csv']:
    with open(os.path.join(BASE, fn), encoding='utf-8-sig') as fp:
        for x in csv.DictReader(fp):
            if not x['成交量'].strip():
                continue
            k = code2key[x['证券代码']]
            d = dt.datetime.strptime(x['日期'], '%Y%m%d').date().isoformat()
            vol_raw.setdefault(k, {})[d] = float(x['成交量']) / 1e8

daily = []
cum = 0.0
for r in D['daily']:
    d = dt.date.fromisoformat(r['date'])
    flows = [round(r[key2name[k]], 4) for k in ORDER]
    shares = [round(r['_share_' + key2name[k]], 4) for k in ORDER]
    vols = [round(vol_raw[k][r['date']], 4) for k in ORDER]
    ts = round(sum(shares), 4)
    cum += r['total']
    daily.append(dict(d=r['date'], wd=WD[d.weekday()], f=flows, s=shares, v=vols,
                      vt=round(sum(vols), 4), total=round(r['total'], 4), cum=round(cum, 4), ts=ts))

# 成交量核对
_vt = sum(r['vt'] for r in daily)
_vmax = max(daily, key=lambda r: r['vt'])
_vmin = min(daily, key=lambda r: r['vt'])
_v23 = next(r for r in daily if r['d'] == '2026-12-23')
print('vol total', round(_vt, 2), 'avg', round(_vt / len(daily), 3), 'max', _vmax['d'], _vmax['vt'], 'min', _vmin['d'], _vmin['vt'], '12-23', _v23['vt'], _v23['v'])

n = len(daily)
# 期初/期末
start_sh = {k: round(daily[0]['ts'] - sum(daily[0]['f']), 4) for k in ORDER}  # placeholder
start_by = [round(daily[0]['ts'], 4)]  # will recompute per fund below
# per-fund start share = first day's share - first day's flow
start_fund = [round(daily[0]['ts'] - 0, 4)]  # not used
# recompute properly from D
start_fund = {}
for k in ORDER:
    nm = key2name[k]
    start_fund[k] = round(D['daily'][0]['_share_' + nm] - D['daily'][0][nm], 4)
end_fund = {k: D['daily'][-1]['_share_' + key2name[k]] for k in ORDER}
start_total = round(sum(start_fund.values()), 4)
end_total = round(sum(end_fund.values()), 4)
period_flow = round(sum(r['total'] for r in daily), 4)

# ---------------- 统计 ----------------
pos_days = sum(1 for r in daily if r['total'] > 0.0005)
neg_days = sum(1 for r in daily if r['total'] < -0.0005)
zero_days = n - pos_days - neg_days
i_max = max(range(n), key=lambda i: daily[i]['total'])
i_min = min(range(n), key=lambda i: daily[i]['total'])
i_peak_cum = max(range(n), key=lambda i: daily[i]['cum'])
peak_cum = daily[i_peak_cum]['cum']
peak_ts = max(r['ts'] for r in daily)
i_peak_ts = max(range(n), key=lambda i: daily[i]['ts'])
low_after = min(range(i_peak_cum, n), key=lambda i: daily[i]['cum'])
low_after_val = daily[low_after]['cum']
ts_fall = (peak_ts - end_total) / peak_ts * 100
monthly = []
for m, label in [('2026-09', '9月'), ('2026-10', '10月'), ('2026-11', '11月'), ('2026-12', '12月')]:
    rows = [r for r in daily if r['d'].startswith(m)]
    monthly.append((label, len(rows), sum(r['total'] for r in rows)))
max_abs_month = max(abs(v) for _, _, v in monthly)

# ---------------- KPI ----------------
kpi = []
kpi.append(f'''<div class="kpi">
  <div class="k-label">区间累计净申赎</div>
  <div class="k-val {'up' if period_flow > 0 else 'dn'}">{f3(period_flow)}<small>亿份</small></div>
  <div class="k-note">占期初总份额 {('+' if period_flow > 0 else '−')}{abs(period_flow) / start_total * 100:.2f}%，区间总量几乎打平</div>
</div>''')
kpi.append(f'''<div class="kpi">
  <div class="k-label">期末总份额（6 只合计）</div>
  <div class="k-val">{end_total:.2f}<small>亿份</small></div>
  <div class="k-note">期初 {start_total:.2f} 亿份 ｜ 最高 {peak_ts:.2f} 亿份（{daily[i_peak_ts]['d'][5:]}）</div>
</div>''')
kpi.append(f'''<div class="kpi">
  <div class="k-label">净申购 / 净赎回天数</div>
  <div class="k-val"><span class="up">{pos_days}</span> / <span class="dn">{neg_days}</span><small>天</small></div>
  <div class="k-note">另有 {zero_days} 个交易日全部产品份额零变动</div>
</div>''')
ymax_share = daily[i_max]['f'][0] / daily[i_max]['total'] * 100
ymin_share = daily[i_min]['f'][0] / daily[i_min]['total'] * 100
kpi.append(f'''<div class="kpi">
  <div class="k-label">单日最大净申购</div>
  <div class="k-val up">{f3(daily[i_max]['total'])}<small>亿份</small></div>
  <div class="k-note">{daily[i_max]['d'][5:]}，永赢贡献 {f3(daily[i_max]['f'][0])}（占 {ymax_share:.0f}%）</div>
</div>''')
kpi.append(f'''<div class="kpi">
  <div class="k-label">单日最大净赎回</div>
  <div class="k-val dn">{f3(daily[i_min]['total'])}<small>亿份</small></div>
  <div class="k-note">{daily[i_min]['d'][5:]}，永赢贡献 {f3(daily[i_min]['f'][0])}（占 {ymin_share:.0f}%）</div>
</div>''')
kpi.append(f'''<div class="kpi">
  <div class="k-label">累计净流入峰值</div>
  <div class="k-val up">{f2(peak_cum)}<small>亿份</small></div>
  <div class="k-note">{daily[i_peak_cum]['d'][5:]} 见顶；期末回落至 {f3(period_flow)}，总份额自峰值回落 {ts_fall:.1f}%</div>
</div>''')

# ---------------- 表1 分产品 ----------------
rows = []
for k in ORDER:
    m = META[key2name[k]]
    chg = round(end_fund[k] - start_fund[k], 4)
    p = sum(1 for r in daily if r['f'][ORDER.index(k)] > 0.0005)
    q = sum(1 for r in daily if r['f'][ORDER.index(k)] < -0.0005)
    mx = max(daily, key=lambda r: r['f'][ORDER.index(k)])
    mn = min(daily, key=lambda r: r['f'][ORDER.index(k)])
    rows.append(f'''<tr>
      <td><div class="fund-cell"><i style="background:{m['color']}"></i>{m['name']}<small>{m['code']}</small></div></td>
      <td>{start_fund[k]:.2f}</td>
      <td>{end_fund[k]:.2f}</td>
      <td class="{'up' if chg > 0 else ('dn' if chg < 0 else '')}" style="font-weight:650">{f3(chg)}</td>
      <td>{end_fund[k] / end_total * 100:.1f}%</td>
      <td>{p} / {q}</td>
      <td class="up">{f3(mx['f'][ORDER.index(k)])}<span style="color:#98A2B3;font-weight:400"> {mx['d'][5:]}</span></td>
      <td class="dn">{f3(mn['f'][ORDER.index(k)])}<span style="color:#98A2B3;font-weight:400"> {mn['d'][5:]}</span></td>
    </tr>''')
rows.append(f'''<tr class="total-row">
  <td>合计（6 只）</td>
  <td>{start_total:.2f}</td>
  <td>{end_total:.2f}</td>
  <td class="{'up' if period_flow > 0 else 'dn'}">{f3(period_flow)}</td>
  <td>100.0%</td>
  <td>{pos_days} / {neg_days}</td>
  <td class="up">{f3(daily[i_max]['total'])}<span style="color:#98A2B3;font-weight:400"> {daily[i_max]['d'][5:]}</span></td>
  <td class="dn">{f3(daily[i_min]['total'])}<span style="color:#98A2B3;font-weight:400"> {daily[i_min]['d'][5:]}</span></td>
</tr>''')
table_funds = '''<table>
<thead><tr><th>基金</th><th>期初<br>份额</th><th>期末<br>份额</th><th>区间<br>净申赎</th><th>期末<br>占比</th><th>净申购 /<br>净赎回（天）</th><th>最大单日<br>流入</th><th>最大单日<br>流出</th></tr></thead>
<tbody>''' + ''.join(rows) + '</tbody></table>'

# ---------------- 图3 月度 ----------------
mrows = []
for label, cnt, v in monthly:
    w = abs(v) / max_abs_month * 50
    w = max(w, 1.2)
    cls = 'up' if v > 0 else 'dn'
    mrows.append(f'''<div class="mrow">
      <div class="mlabel">{label}<small>{cnt} 个交易日</small></div>
      <div class="mtrack"><div class="mbar {cls}" style="width:{w:.2f}%"></div></div>
      <div class="mval {cls}">{f3(v)}</div>
    </div>''')
monthly_html = ''.join(mrows)

# ---------------- 表2/表3 Top5 ----------------
def top_table(rows_list):
    out = ['<table><thead><tr><th>日期</th><th>合计净申赎</th><th style="text-align:left;padding-left:10px">主要贡献（亿份）</th></tr></thead><tbody>']
    for i, r in enumerate(rows_list):
        contrib = sorted([(FUNDS_IDX[k], r['f'][k]) for k in range(6)], key=lambda x: -abs(x[1]))[:2]
        cs = ' ｜ '.join(f'<span class="{"up" if v > 0 else "dn"}">{FUNDS_META[k]["short"]} {f3(v)}</span>' for k, v in contrib if abs(v) >= 0.0005)
        cls = 'up' if r['total'] > 0 else 'dn'
        out.append(f'<tr><td>{r["d"]} <span style="color:#98A2B3;font-size:11px">{r["wd"]}</span></td><td class="{cls}" style="font-weight:650">{f3(r["total"])}</td><td class="contrib">{cs or "—"}</td></tr>')
    out.append('</tbody></table>')
    return ''.join(out)

FUNDS_META = {k: META[key2name[k]] for k in ORDER}
FUNDS_IDX = ORDER
top_in = sorted(daily, key=lambda r: -r['total'])[:5]
top_out = sorted(daily, key=lambda r: r['total'])[:5]
top_inflow = top_table(top_in)
top_outflow = top_table(top_out)

# ---------------- 关键观察 ----------------
keypoints = f'''
<li><span class="n">1</span><b>总量几乎打平，但月度节奏剧烈。</b>区间累计净申赎 {f3(period_flow)} 亿份，6 只 ETF 总份额由 {start_total:.2f} 亿份微增至 {end_total:.2f} 亿份（+{period_flow / start_total * 100:.2f}%）。分月看：9 月末 3 日 +0.23 亿份、10 月 +2.53 亿份、11 月 −2.82 亿份、12 月至今 +0.09 亿份，净申购天数 {pos_days} 天、净赎回 {neg_days} 天，资金进出频繁但未形成趋势性净流入。</li>
<li><span class="n">2</span><b>累计净流入 11-12 见顶 +12.70 亿份后基本回吐。</b>10 月至 11 月上旬资金持续流入，累计净申购于 {daily[i_peak_cum]['d'][5:]} 达到峰值 {f2(peak_cum)} 亿份（总份额同步见顶 {peak_ts:.2f} 亿份）；此后 11-16 当周净赎回 10.42 亿份、11-23 当周净赎回 0.82 亿份，累计净申赎一度降至 {f3(low_after_val)} 亿份（{daily[low_after]['d'][5:]}），期末仅余 {f3(period_flow)} 亿份，总份额较峰值回落 {ts_fall:.1f}%。</li>
<li><span class="n">3</span><b>产品分化：永赢一家独大，12 月独自吸金。</b>永赢（517520）期末份额 69.26 亿份、占 6 只合计的 {end_fund['517520'] / end_total * 100:.1f}%，区间净申购 {f3(end_fund['517520'] - start_fund['517520'])} 亿份，且 12 月净申购 +2.04 亿份，为同期唯一显著吸金产品；华夏（{f3(end_fund['159562'] - start_fund['159562'])} 亿份）、国泰（{f3(end_fund['517400'] - start_fund['517400'])} 亿份）为净流出主力，12 月分别净赎回 0.72 亿份、0.95 亿份；华安、平安、工银区间小幅净流入。</li>
<li><span class="n">4</span><b>单日极值高度集中于 11 月上旬，且由永赢主导。</b>单日净申购最大为 {daily[i_max]['d'][5:]} 的 {f3(daily[i_max]['total'])} 亿份（永赢 {f3(daily[i_max]['f'][0])}，占 {ymax_share:.0f}%），单日净赎回最大为 {daily[i_min]['d'][5:]} 的 {f3(daily[i_min]['total'])} 亿份（永赢 {f3(daily[i_min]['f'][0])}，占 {ymin_share:.0f}%）；11-02 至 11-12 的 9 个交易日中有 3 次单日净申赎超过 ±4 亿份。</li>
<li><span class="n">5</span><b>二级市场交投远大于一级申赎，但两者口径不同。</b>区间二级市场日均成交 {_vt / len(daily):.2f} 亿份（60 日合计 {_vt:.2f} 亿份，单日最高 {_vmax['d'][5:]} 的 {_vmax['vt']:.2f} 亿份），而日均净申赎接近于零；{_v23['d'][5:]} 华安、工银净申赎均为 0，但二级市场分别成交 2,268.60 万份、985.68 万份（换手率 4.26%、4.78%）。二级市场成交只在场内持有人之间换手，不改变基金总份额，故“净申赎为 0”不代表二级市场没有成交。</li>
'''
# 校验“11-02至11-12 9个交易日中3次超过4亿”
seg = [r for r in daily if '2026-11-02' <= r['d'] <= '2026-11-12']
cnt4 = sum(1 for r in seg if abs(r['total']) > 4)
print('seg days', len(seg), 'abs>4 count', cnt4)

# ---------------- 说明 ----------------
notes = f'''
<ul>
<li><b>统计范围：</b>跟踪中证沪深港黄金产业股票指数（931238）的全部 6 只场内 ETF —— 517520（黄金股ETF永赢）、159562（黄金股ETF华夏）、517400（黄金股ETF国泰）、159321（黄金股ETF华安）、159315（黄金股ETF工银）、159322（黄金股ETF平安）；不含场外联接基金。经 iFinD 按跟踪指数筛选，全市场名称含“黄金”的股票型 ETF 中仅上述 6 只挂钩该指数。</li>
<li><b>净申赎口径：</b>净申赎（亿份）= 当日基金份额合计 − 前一交易日基金份额合计，正值记净申购、负值记净赎回；区间累计为各交易日净申赎之和（{daily[0]['d']} 的净申赎以 2026-09-25 份额为基准，9/25 为中秋假期、份额与 9/24 一致）。统计区间 {daily[0]['d']} 至 {daily[-1]['d']} 共 {n} 个交易日，已剔除国庆等非交易日。</li>
<li><b>数据来源：</b>同花顺 iFinD「基金份额合计」日频序列；{daily[-1]['d']} 的 6 只产品份额与 Wind「流通份额」逐只核对一致。份额数据一般于次一交易日披露，最新交易日数据以数据源实际更新为准。</li>
<li><b>特殊情形：</b>区间内全部产品份额零变动的交易日共 {zero_days} 个（{'、'.join(r['d'][5:] for r in daily if abs(r['total']) < 0.0005)}），在图中以 0 柱呈现。净申赎以份额变动近似，未单独调整份额拆分/合并等非申赎因素（区间内份额序列未见异常跳变）。</li>
<li><b>二级市场成交量：</b>iFinD 日频成交量（份），为场内买卖撮合成交的份额（图 3），仅反映二级市场交易活跃度；买入卖出的份额只在投资者账户之间转移，不改变基金总份额，与图 1、图 2 的份额净申赎（一级市场申赎带来的总份额变动）为两套独立口径。区间内 6 只产品每个交易日均无零成交。</li>
<li><b>单位：</b>1 亿份 = 100,000,000 份；表中“净申购 / 净赎回（天）”为区间内单只产品出现净申购、净赎回的交易日数量。</li>
</ul>
'''

# ---------------- 写出 CSV ----------------
csv_path = os.path.join(ROOT, 'gold_etf_net_flow_daily.csv')
with open(csv_path, 'w', newline='', encoding='utf-8-sig') as fp:
    w = csv.writer(fp)
    head = ['交易日', '星期', '合计净申赎(亿份)'] + [f'{META[key2name[k]]["name"]}_{META[key2name[k]]["code"]}(亿份)' for k in ORDER] + ['期末总份额(亿份)', '累计净申赎(亿份)', '合计二级市场成交量(亿份)'] + [f'{META[key2name[k]]["name"]}_二级市场成交量(亿份)' for k in ORDER]
    w.writerow(head)
    for r in daily:
        w.writerow([r['d'], r['wd'], f'{r["total"]:.4f}'] + [f'{v:.4f}' for v in r['f']] + [f'{r["ts"]:.4f}', f'{r["cum"]:.4f}', f'{r["vt"]:.4f}'] + [f'{v:.4f}' for v in r['v']])

# ---------------- 写出 HTML ----------------
data_json = json.dumps(dict(funds=funds, daily=daily), ensure_ascii=False, separators=(',', ':'))
tpl = open(os.path.join(BASE, 'template.html'), encoding='utf-8').read()
repl = {
    '__GEN_TIME__': dt.datetime.now().strftime('%Y-%m-%d %H:%M'),
    '__KPI__': ''.join(kpi),
    '__TABLE_FUNDS__': table_funds,
    '__MONTHLY__': monthly_html,
    '__KEYPOINTS__': keypoints,
    '__TOP_INFLOW__': top_inflow,
    '__TOP_OUTFLOW__': top_outflow,
    '__NOTES__': notes,
    '/*__DATA__*/null': data_json,
}
for k, v in repl.items():
    assert k in tpl, k
    tpl = tpl.replace(k, v)
out = os.path.join(ROOT, '黄金股ETF份额净申赎监测_20260928-20261225.html')
open(out, 'w', encoding='utf-8').write(tpl)
print('written', out, len(tpl))
print('KPI flow', period_flow, 'start', start_total, 'end', end_total, 'peak_cum', peak_cum, daily[i_peak_cum]['d'], 'peak_ts', peak_ts, daily[i_peak_ts]['d'], 'low after', low_after_val, daily[low_after]['d'])
print('zero days', [r['d'] for r in daily if abs(r['total']) < 0.0005])
print('first flows', daily[0]['f'], 'ts', daily[0]['ts'], 'start_sum', start_total)
