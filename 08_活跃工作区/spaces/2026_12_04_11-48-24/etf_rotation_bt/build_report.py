#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os

BASE = os.path.dirname(os.path.abspath(__file__))
D = json.load(open(os.path.join(BASE, 'report_data.json')))
S = json.load(open(os.path.join(BASE, 'sensitivity.json')))
G = json.load(open(os.path.join(BASE, 'diagnostics.json')))

m = D['main']; meta = D['meta']; bm = D['bench']
bl = D['baseline_tech_cash']; at = D['attrib']

def pct(x, d=1, sign=False):
    if x is None: return '—'
    s = f"{x*100:+.{d}f}%" if sign else f"{x*100:.{d}f}%"
    return s

# 表格行
ann_rows = ''
for y, v in D['annual_table'].items():
    yl = y if y != '2026' else '2026*'
    def cell(x):
        cls = 'up' if (x or 0) > 0 else 'down'
        return f'<td class="{cls}">{pct(x)}</td>'
    ann_rows += f"<tr><td class='y'>{yl}</td>{cell(v['strategy'])}{cell(v['沪深300'])}{cell(v['科技100'])}{cell(v['800成长'])}{cell(v['偏股基金'])}</tr>"

sens_rows = ''
for r in S:
    hi = 'hi' if r['label'].startswith('主方案') else ''
    sens_rows += (f"<tr class='{hi}'><td class='l'>{r['label']}</td><td>{pct(r['cagr'],2)}</td>"
                  f"<td>{pct(r['vol'],1)}</td><td>{r['sharpe']:.2f}</td><td>{pct(r['mdd'],1)}</td>"
                  f"<td>{pct(r['turnover'],0)}</td></tr>")

bench_rows = ''
for name in ['沪深300', '科技100', '800成长', '偏股基金']:
    b = bm[name]
    bench_rows += (f"<tr><td class='l'>{name}</td><td>{pct(b['cagr'],2)}</td><td>{pct(b['vol'],1)}</td>"
                   f"<td>{b['sharpe']:.2f}</td><td>{pct(b['mdd'],1)}</td><td>{pct(b['calmar'],2)}</td>"
                   f"<td>{pct(b['excess'],2,True)}</td><td>{b['ir']:.2f}</td><td>{b['beta']:.2f}</td></tr>")

hold_rows = ''
for k, cd, v in D['hold_freq'][:10]:
    hold_rows += f"<tr><td class='l'>{k}</td><td class='l' style='color:#6b7785'>{cd}</td><td>{v}</td></tr>"

data_js = json.dumps(dict(
    series=D['series'], dd=D['dd'], roll=D['rolling12'], annual=D['annual_table'],
    sens=[[r['label'], round(r['cagr']*100, 2), round(r['vol']*100, 2), round(r['sharpe'], 2), round(r['mdd']*100, 2), round(r['turnover']*100, 1)] for r in S],
    diag=G['curve'], main=dict(cagr=m['cagr'], vol=m['vol'], sharpe=m['sharpe'], mdd=m['mdd'],
                               turnover=m['turnover'], nav=m['nav'], calmar=m['calmar'],
                               sortino=m['sortino'], month_win=m['month_win']),
    attrib=at, baseline=bl, bench={k: dict(cagr=v['cagr'], vol=v['vol'], sharpe=v['sharpe'], mdd=v['mdd']) for k, v in bm.items()},
), ensure_ascii=False, separators=(',', ':'))

HTML = '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ETF行业轮动策略回测 — 半仓轮动 + 半仓科技100</title>
<script src="https://cdn.jsdelivr.net/npm/echarts@5/dist/echarts.min.js"></script>
<style>
:root{--ink:#1b2430;--ink2:#4a5568;--ink3:#7b8794;--line:#e3e8ef;--bg:#f6f8fa;--card:#ffffff;
--red:#c0392b;--green:#1e8449;--blue:#2b6cb0;--gold:#b7791f;}
*{box-sizing:border-box;margin:0;padding:0}
body{background:var(--bg);color:var(--ink);font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;
line-height:1.65;font-size:14px;-webkit-font-smoothing:antialiased}
.wrap{max-width:1120px;margin:0 auto;padding:32px 24px 64px}
header{border-bottom:2px solid var(--ink);padding-bottom:18px;margin-bottom:26px}
.kicker{font-size:12px;letter-spacing:.18em;color:var(--ink3);text-transform:uppercase;margin-bottom:8px}
h1{font-size:27px;font-weight:700;letter-spacing:-.3px;line-height:1.3}
.sub{color:var(--ink2);font-size:13px;margin-top:8px}
h2{font-size:18px;font-weight:700;margin:38px 0 14px;padding-left:11px;border-left:4px solid var(--ink)}
h3{font-size:15px;font-weight:600;margin:22px 0 10px;color:var(--ink)}
p{color:var(--ink2);margin:9px 0}
.lead{font-size:15px;color:var(--ink);background:#fff;border:1px solid var(--line);border-left:4px solid var(--blue);padding:14px 16px;border-radius:4px;margin:14px 0}
.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:18px 0 6px}
.card{background:var(--card);border:1px solid var(--line);border-radius:6px;padding:14px 16px}
.card .k{font-size:12px;color:var(--ink3);margin-bottom:4px}
.card .v{font-size:24px;font-weight:700;letter-spacing:-.5px}
.card .n{font-size:11px;color:var(--ink3);margin-top:2px}
.card.hl{border-color:#c9d6e8;background:linear-gradient(180deg,#fbfdff,#f2f7fd)}
table{width:100%;border-collapse:collapse;background:#fff;border:1px solid var(--line);font-size:13px;margin:12px 0}
th{background:#f0f3f7;color:var(--ink2);font-weight:600;text-align:right;padding:9px 10px;border-bottom:1px solid var(--line);font-size:12px;white-space:nowrap}
th.l,td.l{text-align:left}
td{padding:8px 10px;text-align:right;border-bottom:1px solid #f0f2f5;font-variant-numeric:tabular-nums}
td.y{text-align:left;font-weight:600;color:var(--ink)}
tr:last-child td{border-bottom:none}
tr.hi td{background:#f2f7fd;font-weight:600}
.up{color:var(--red)}.down{color:var(--green)}
.chart{background:#fff;border:1px solid var(--line);border-radius:6px;padding:8px 4px 4px;margin:14px 0}
.note{font-size:12px;color:var(--ink3);margin:6px 0 0}
ul{margin:8px 0 8px 20px}li{color:var(--ink2);margin:5px 0}
.two{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.tag{display:inline-block;font-size:11px;padding:1px 7px;border-radius:10px;background:#eef2f7;color:var(--ink2);margin-left:6px;vertical-align:middle}
.warn{background:#fffaf0;border:1px solid #f3e1bd;border-left:4px solid var(--gold);padding:13px 16px;border-radius:4px;margin:14px 0;font-size:13px;color:#6b5316}
.disc{font-size:11.5px;color:var(--ink3);border-top:1px solid var(--line);margin-top:36px;padding-top:14px}
.src{font-size:11.5px;color:var(--ink3)}
@media(max-width:860px){.cards{grid-template-columns:repeat(2,1fr)}.two{grid-template-columns:1fr}}
</style>
</head>
<body><div class="wrap">
<header>
<div class="kicker">Quantitative Backtest · A-Share Sector Rotation</div>
<h1>ETF 行业轮动策略回测：半仓行业动量轮动 + 半仓科技100</h1>
<div class="sub">回测区间 __START__ ~ __END__（__YEARS__ 年，__DAYS__ 个交易日）｜候选池：28 个申万行业/主题指数｜基准：沪深300、科技100、800成长、偏股基金指数</div>
<div class="src" style="margin-top:6px">数据来源：用户提供的《ETF轮动池_相关性优化版_20261203.xlsx》"行业指数行情""宽基指数行情"页签（指数收盘价，2020-01-02 至 2026-11-30）。回测计算：本地引擎，含 5bp 单边交易成本。</div>
</header>

<div class="lead"><b>结论先行：</b>按你给的规则跑下来，这套策略<b>跑不赢"纯科技100"</b>（年化 5.81% vs 9.36%），但<b>能跑赢沪深300（1.62%）、偏股基金指数（4.26%）和800成长（2.08%）</b>。更关键的是——<b>轮动腿几乎没有创造价值</b>：它每年只贡献 <b>+1.35 个百分点</b>，却把组合波动从 12.6% 推到 21.2%，风险调整后<b>还不如"半仓科技100 + 半仓现金"躺平</b>（夏普 0.18 vs 0.27）。更意外的是——<b>"半仓轮动"从没真正跑满半仓</b>：日频平均只有 24% 在行业指数上，27% 停在现金里（单指数 25% 上限 + 均线剔除 + 弱市无标的可配）。核心矛盾在于 <b>200% 换手硬约束</b>：这条动量规则自然状态下需要约 445% 的年换手才跑得动，压到 200% 后轮动腿基本被"掐住"。</div>

<div class="cards">
<div class="card hl"><div class="k">年化收益</div><div class="v up">__CAGR__</div><div class="n">科技100 为 9.36%</div></div>
<div class="card"><div class="k">最大回撤</div><div class="v down">__MDD__</div><div class="n">沪深300 -45.6%｜科技100 -42.8%</div></div>
<div class="card"><div class="k">夏普比率</div><div class="v">__SR__</div><div class="n">无风险利率 2%</div></div>
<div class="card"><div class="k">年化单边换手</div><div class="v">__TO__</div><div class="n">硬约束上限 200%</div></div>
</div>

<h2>一、规则是怎么落地的</h2>
<p>你给的规则里有几处需要落地口径，我先按最贴近字面的方式实现，并在第五章做了敏感性测试。所有偏离都会影响结论，清单如下：</p>
<table>
<tr><th class="l" style="width:26%">规则</th><th class="l">本回测的实现</th></tr>
<tr><td class="l">半仓轮动 + 半仓科技100</td><td class="l">轮动腿目标 50%，科技100 目标 50%；科技100 仅在偏离目标 ±5pp 时再平衡（避免无谓交易）</td></tr>
<tr><td class="l">20日+60日动量等权</td><td class="l">得分 = 0.5×20日涨幅 + 0.5×60日涨幅（原始收益率，不加权、不标准化）</td></tr>
<tr><td class="l">取 1–3 个指数</td><td class="l">最多 3 个；不足 3 个的情况来自"均线风控"剔除（跌破 MA20 且 MA60 的指数不入选）</td></tr>
<tr><td class="l">单指数 25% 上限</td><td class="l">按<b>总仓位</b>计：3 只时各 16.7%；2 只时各 25%；1 只时 25%，其余 25% 留现金</td></tr>
<tr><td class="l">跌破20日+60日均线卖出</td><td class="l">日频检查，收盘同时跌破两条均线即清仓该只，资金转现金，下个调仓日再补</td></tr>
<tr><td class="l">年化单边换手 ≤200%</td><td class="l">月度换手预算制：每月计提 200%/12 的额度（可结转 2 个月），额度不足则优先补仓、其次换仓；实测 <b>194.8%</b></td></tr>
<tr><td class="l">调仓频率（未指定）</td><td class="l">月末最后交易日生成信号，<b>次日收盘成交</b>（T+1，规避同日收盘价的轻微前视）</td></tr>
<tr><td class="l">交易成本（未指定）</td><td class="l">单边 5bp（佣金+价差+冲击），按换手额扣减净值</td></tr>
</table>
<p class="note">样本起点为 2020-04-03：60 日动量与 60 日均线需要 60 个交易日预热，故 2020 年 1–3 月不计入。2026 年为 1–11 月。</p>

<h2>二、总业绩：跑赢三个宽基，跑输科技100</h2>
<table>
<tr><th class="l">组合 / 基准</th><th>年化收益</th><th>年化波动</th><th>夏普</th><th>最大回撤</th><th>Calmar</th><th>年化超额</th><th>信息比率</th><th>Beta</th></tr>
<tr class="hi"><td class="l">本策略（半仓轮动+半仓科技100）</td><td class="up">__CAGR__</td><td>__VOL__</td><td>__SR__</td><td class="down">__MDD__</td><td>__CALMAR__</td><td>—</td><td>—</td><td>1.00</td></tr>
__BENCH__
<tr><td class="l">参照：半仓科技100+半仓现金（躺平）</td><td>__BLCAGR__</td><td>__BLVOL__</td><td>__BLSR__</td><td>__BLMDD__</td><td>__BLCALMAR__</td><td>—</td><td>—</td><td>0.50</td></tr>
</table>
<p>超额与信息比率均以各基准为对照、按日收益计算。策略对沪深300 的 Beta 为 __BETA300__、对科技100 为 __BETATECH__，本质是"半个科技贝塔 + 半个行业轮动"。<b>注意最后一行</b>：如果不做轮动、只是半仓科技100+半仓现金，年化 5.40%、波动 12.6%、夏普 0.27、回撤 -23.3%——除了收益少 0.4pp，其余全面优于本策略。</p>

<h2>三、净值与回撤</h2>
<div class="chart" id="nav" style="height:400px"></div>
<p class="note">净值已扣除交易成本，起点归一为 1。周频采样绘制。</p>
<div class="chart" id="dd" style="height:250px"></div>
<p class="note">回撤曲线：策略 vs 沪深300。策略最大回撤 -38.5%（2024-09-23 见底），同期沪深300 -45.6%。</p>

<h2>四、分年表现：防守年赢、科技大年输</h2>
<div class="chart" id="annual" style="height:340px"></div>
<table>
<tr><th class="l">年度</th><th>策略</th><th>沪深300</th><th>科技100</th><th>800成长</th><th>偏股基金</th></tr>
__ANNUAL__
</table>
<p class="note">*2026 年为 1–11 月。2020 年为 4–12 月（预热期后）。</p>
<p>7 个年度里策略有 5 年跑赢沪深300，特征很清晰：<b>2023（+3.8% vs -11.4%）、2026 至今（+1.4% vs -11.1%）这类弱市防守有效</b>；但 <b>2024（+3.3% vs +14.7%）、2025（+21.5% vs +48.3%）这类科技大年严重跑输</b>——因为一半仓位锁在科技100、另一半在行业间"慢速"切换，涨的时候跟不上。2022 年跌 25.5%，是全部年份里最差的一年，均线止损没能挡住成长股的连续下跌。</p>

<h2>五、收益归因：轮动腿只贡献 1.35pp，且从未跑满半仓</h2>
<div class="chart" id="attrib" style="height:220px"></div>
<p>把日收益按真实权重拆开看：科技100 半仓贡献 <b>5.42pp</b>、轮动腿贡献 <b>1.35pp</b>，算术合计 6.77pp；扣掉复利与再平衡效应 1.12pp 后，几何年化 <b>5.65%</b>（对应净值年化 5.81%）。轮动腿用掉 <b>194.8%</b> 的年换手换来 1.35pp——每 1% 换手换 0.007pp 收益。</p>
<div class="warn"><b>为什么轮动腿这么弱？四个原因叠加：</b><br>
① <b>实际暴露只有 24%</b>：日频统计，<b>34.5% 的交易日轮动腿是空仓</b>、30.7% 只持 1 只、13.9% 持 2 只、仅 20.9% 持满 3 只。单指数 25% 上限 + "跌破双均线不入选"的规则，在弱市里会自动把轮动腿缩到 0–1 只，于是"半仓轮动"变成了"半仓科技 + 四分之一行业 + 四分之一现金"；<br>
② <b>信号本身很薄</b>：20/60 动量对下月收益的 rank IC 只有 0.034（20日 0.038、60日 0.016），79 个月里仅 53% 的月份为正；<br>
③ <b>多空不对称</b>：纯信号测试里 Top3 年化 12.7%、等权全行业 11.6%、Bottom3 年化 -0.8%——信号的区分力主要在"避开最差的"，而 ETF 只能做多，赚不到这一半；<br>
④ <b>换手约束与规则冲突</b>：月度满仓轮动的自然换手是 444.8%，被 200% 约束压掉一半以上，轮动被迫"慢半拍"。</div>

<h2>六、硬约束 200% 换手到底伤了多少</h2>
<div class="chart" id="sens" style="height:__SENSH__px"></div>
<table>
<tr><th class="l">方案</th><th>年化</th><th>波动</th><th>夏普</th><th>最大回撤</th><th>年化换手</th></tr>
__SENS__
</table>
<p>同一套规则、只改实现细节，年化收益从 <b>2.57% 到 9.49%</b> 全覆盖。<b>离散度（约 7pp）大于策略相对基准的超额（约 4pp）</b>——这说明样本内的业绩更多由路径与实现细节决定，而非稳定的因子收益。三条最敏感的杠杆：</p>
<ul>
<li><b>均线止损是最大负贡献</b>：取消止损后年化 9.49%（+3.7pp），代价是波动 27.1%、回撤 -46.8%。它在这个池子里是"跌完才卖、涨回来才买"的典型反复打脸。</li>
<li><b>换手额度改变会整体重排交易时点</b>：放宽到 300% 年化反而降到 4.27%、周频 5.39%、季度 2.98%——不是"越紧越好"或"越松越好"，而是每改一次约束，成交时点全变一遍，结果跟着跳。这恰恰说明策略缺乏稳定边际。</li>
<li><b>科技100 腿千万不能加止损</b>：给它也套上均线止损，年化直接砸到 -1.95%（回撤确实降到 -26%）。宽基指数的均线择时在这段样本里是纯损耗。</li>
</ul>

<h2>七、信号诊断：动量到底有没有用</h2>
<div class="two">
<div>
<table>
<tr><th class="l">指标</th><th>Rank IC 均值</th><th>IC&gt;0 月份占比</th></tr>
<tr><td class="l">20 日动量</td><td>0.038</td><td>55.7%</td></tr>
<tr><td class="l">60 日动量</td><td>0.016</td><td>50.6%</td></tr>
<tr><td class="l">等权合成（本策略）</td><td><b>0.034</b></td><td>53.2%</td></tr>
</table>
<p class="note">79 个月度截面，28 个行业指数，Spearman 秩相关。</p>
</div>
<div>
<table>
<tr><th class="l">纯信号组合（无成本、满仓）</th><th>年化</th></tr>
<tr><td class="l">Top3 动量组合</td><td class="up">12.66%</td></tr>
<tr><td class="l">28 行业等权</td><td>11.62%</td></tr>
<tr><td class="l">Bottom3 动量组合</td><td class="down">-0.77%</td></tr>
</table>
<p class="note">月度调仓、等权、不含交易成本与风控。</p>
</div>
</div>
<div class="chart" id="diag" style="height:320px"></div>
<p>IC 0.034 属于"很弱但非零"。但看图会更清楚：<b>Top3 与等权几乎贴在一起（12.7% vs 11.6%）</b>，而 Bottom3 是 -0.8%。也就是说，动量得分最能干的事是"告诉你哪些别碰"，而不是"告诉你买哪些能赢"。在只能做多的 ETF 轮动里，这个信息有一半是用不上的——再叠加 200% 换手约束，剩下的那点边际就被摩擦吃干净了。</p>

<h2>八、持仓画像</h2>
<p>回测期内共执行 <b>__NREBAL__ 次月度调仓</b>、<b>__NRISK__ 次均线止损</b>。出现频率最高的轮动标的：</p>
<table>
<tr><th class="l">行业/主题指数</th><th class="l">指数代码</th><th>进入组合次数</th></tr>
__HOLD__
</table>
<p>持仓集中在煤炭、芯片、光伏、消费、储能、有色、黄金股——都是波动大、趋势性强的品种，与"动量选强"的设定一致。但真正值得注意的是仓位结构：</p>
<table>
<tr><th class="l">平均权重（日频）</th><th>科技100</th><th>行业轮动</th><th>现金</th></tr>
<tr><td class="l">全样本</td><td>49.0%</td><td><b>23.7%</b></td><td><b>27.3%</b></td></tr>
<tr><td class="l">2020（4–12月）</td><td>49.5%</td><td>43.9%</td><td>6.0%</td></tr>
<tr><td class="l">2022</td><td>51.0%</td><td>14.7%</td><td>34.3%</td></tr>
<tr><td class="l">2024</td><td>46.0%</td><td>17.7%</td><td>36.3%</td></tr>
<tr><td class="l">2026（1–11月）</td><td>50.4%</td><td>22.7%</td><td>26.9%</td></tr>
</table>
<p>也就是说，这套规则在实操中<b>长期处于"半仓科技 + 四分之一行业 + 四分之一现金"的状态</b>，而不是设计意图里的"半仓轮动"。原因有三：① 25% 单指数上限意味着 1 只持仓时必然留 25% 现金；② 跌破双均线的指数不入选，弱市里可配标的少于 3 只；③ 200% 换手预算下，补仓与换仓互相挤占额度，部分月份干脆补不满。</p>

<h2>九、结论与建议</h2>
<p><b>1）能不能 beat 宽基？能，但不是全部。</b>年化 5.81% 对沪深300 1.62%、偏股基金 4.26%、800成长 2.08% 都有明显超额（信息比率 0.32 / 0.13 / 0.17），最大回撤 -38.5% 也优于沪深300 的 -45.6%。但对科技100（9.36%）跑输 3.5pp，信息比率 -0.35，风险调整后同样落后（夏普 0.18 vs 0.29）。</p>
<p><b>2）这套规则的真实收益来源是"半个科技100"，不是轮动。</b>相对"半仓科技100+半仓现金"（年化 5.40%、波动 12.6%、夏普 0.27），加进轮动腿只多赚 <b>0.41pp</b>，却多担了约 <b>17pp</b> 的波动增量，<b>边际夏普 ≈ 0.02</b>，基本是零补偿。若不考核绝对收益、只看风险调整，<b>直接把轮动腿砍掉、半仓科技100+半仓现金/短债，是更优的基准线</b>。</p>
<p><b>3）200% 换手约束与"3 只满仓月度动量"天然不兼容，但放宽约束也救不了它。</b>月度全换的自然换手 445%，压到 200% 后一年只能换约 4 轮；可作对照的是，把额度放宽到 300% 年化反而是 4.27%（<b>更差</b>）、季度调仓（自然换手 194%）是 2.98%。这说明约束只是放大器，<b>根因还是信号太薄</b>——每调一次额度，成交时点就整体重排一遍，结果跟着跳。真正值得调的是打分方式和风控形式，不是换手数字。</p>
<p><b>4）均线止损在这段样本里是负贡献。</b>取消后年化从 5.81% 升到 9.49%，代价是回撤从 -38.5% 扩大到 -46.8%。若你的目标是控制回撤而非提高收益，可以保留；但要对"它会持续磨损收益"有预期。</p>
<h3>如果还想继续优化，我会按这个顺序试</h3>
<ul>
<li><b>换打分方式</b>：把原始收益率改成截面排名分（rank 打分），年化 8.39%、夏普 0.30、回撤 -35.3%，比原始动量更稳——因为排名分对极端值不敏感，行业间可比性更好。</li>
<li><b>加一层"趋势过滤"而非"止损"</b>：用指数是否在 200 日均线上方决定轮动腿的整体暴露（0/50%），替代逐只止损，避免反复打脸。</li>
<li><b>把科技100 换成"科技100 或 现金"二选一</b>：既然半仓科技100 决定了大部分收益与回撤，不如给它也做长周期趋势判断（如 200 日线），而不是无脑常驻。</li>
<li><b>降低换手目标</b>：既然信号只在"避雷"上有效，可考虑 2 只持仓 + 季度调仓 + 更强趋势过滤，把换手压到 100% 以内，看风险调整后是否更优。</li>
</ul>

<div class="disc"><b>免责声明</b>：以上内容基于公开数据和量化分析，仅供参考，不构成投资建议。市场有风险，投资需谨慎。任何投资决策应结合个人风险承受能力、资金状况和投资目标独立判断，必要时咨询持牌专业机构。过往表现不预示未来收益。<br><br>
<b>回测局限</b>：① 候选池为 2026-12 时点构建的"相关性优化版"，存在事后选样偏差（部分指数/ETF 早期规模小、流动性不足）；② 指数收盘价回测未计入 ETF 跟踪误差、申赎折溢价与停牌；③ 交易成本按 5bp 单边估算，实际大额交易的冲击成本可能更高；④ 结果对调仓频率、成交时点、换手约束实现方式高度敏感，详见第六章。</div>
</div>

<script>
var DATA = __DATA__;
var C = {red:'#c0392b',green:'#1e8449',blue:'#2b6cb0',gold:'#b7791f',grey:'#95a5a6',ink:'#1b2430',line:'#e3e8ef'};
var AX = {axisLine:{lineStyle:{color:'#cfd8e3'}},axisLabel:{color:'#6b7785',fontSize:11},splitLine:{lineStyle:{color:'#eef1f5'}}};

function lineChart(id, opt){ var el=document.getElementById(id); if(!el) return; var c=echarts.init(el); c.setOption(opt); window.addEventListener('resize',function(){c.resize();}); }

// 1 净值
var dts = DATA.series.map(function(r){return r[0];});
function col(i){ return DATA.series.map(function(r){return r[i];}); }
lineChart('nav', {
  tooltip:{trigger:'axis'},
  legend:{data:['策略','沪深300','科技100','800成长','偏股基金'],top:4,textStyle:{fontSize:12,color:'#4a5568'}},
  grid:{left:52,right:20,top:44,bottom:34},
  xAxis:{type:'category',data:dts,boundaryGap:false,axisLine:AX.axisLine,axisLabel:{color:'#6b7785',fontSize:11}},
  yAxis:{type:'value',scale:true,axisLine:{show:false},axisLabel:{color:'#6b7785',fontSize:11,formatter:'{value}'},splitLine:AX.splitLine},
  series:[
    {name:'策略',type:'line',data:col(1),showSymbol:false,lineStyle:{width:2.4,color:C.red},itemStyle:{color:C.red},z:9},
    {name:'沪深300',type:'line',data:col(2),showSymbol:false,lineStyle:{width:1.3,color:C.grey}},
    {name:'科技100',type:'line',data:col(3),showSymbol:false,lineStyle:{width:1.3,color:C.blue}},
    {name:'800成长',type:'line',data:col(4),showSymbol:false,lineStyle:{width:1.1,color:'#b8a04a'}},
    {name:'偏股基金',type:'line',data:col(5),showSymbol:false,lineStyle:{width:1.1,color:'#7f8c8d',type:'dashed'}}
  ]
});

// 2 回撤
var ddS = DATA.dd;
lineChart('dd', {
  tooltip:{trigger:'axis',valueFormatter:function(v){return (v*100).toFixed(1)+'%';}},
  legend:{data:['策略回撤'],top:2,textStyle:{fontSize:12,color:'#4a5568'}},
  grid:{left:56,right:20,top:34,bottom:30},
  xAxis:{type:'category',data:ddS.map(function(r){return r[0];}),boundaryGap:false,axisLine:AX.axisLine,axisLabel:{color:'#6b7785',fontSize:11}},
  yAxis:{type:'value',axisLabel:{color:'#6b7785',fontSize:11,formatter:function(v){return (v*100).toFixed(0)+'%';}},splitLine:AX.splitLine},
  series:[{name:'策略回撤',type:'line',data:ddS.map(function(r){return r[1];}),showSymbol:false,
    lineStyle:{width:1.2,color:C.green},areaStyle:{color:'rgba(30,132,73,0.14)'}}]
});

// 3 分年
var yrs = Object.keys(DATA.annual);
function ann(k){ return yrs.map(function(y){ return +(DATA.annual[y][k]*100).toFixed(1); }); }
lineChart('annual', {
  tooltip:{trigger:'axis',valueFormatter:function(v){return v+'%';}},
  legend:{data:['策略','沪深300','科技100','偏股基金'],top:4,textStyle:{fontSize:12,color:'#4a5568'}},
  grid:{left:56,right:20,top:44,bottom:30},
  xAxis:{type:'category',data:yrs,axisLine:AX.axisLine,axisLabel:{color:'#6b7785',fontSize:11}},
  yAxis:{type:'value',axisLabel:{color:'#6b7785',fontSize:11,formatter:'{value}%'},splitLine:AX.splitLine},
  series:[
    {name:'策略',type:'bar',data:ann('strategy'),itemStyle:{color:C.red},barGap:'10%'},
    {name:'沪深300',type:'bar',data:ann('沪深300'),itemStyle:{color:'#b0bec5'}},
    {name:'科技100',type:'bar',data:ann('科技100'),itemStyle:{color:'#7fa8cf'}},
    {name:'偏股基金',type:'bar',data:ann('偏股基金'),itemStyle:{color:'#c9b27c'}}
  ]
});

// 4 归因
lineChart('attrib', {
  tooltip:{trigger:'axis',valueFormatter:function(v){return v+'pp';}},
  legend:{show:false},
  grid:{left:96,right:60,top:20,bottom:28},
  xAxis:{type:'value',axisLabel:{color:'#6b7785',fontSize:11,formatter:'{value}pp'},splitLine:AX.splitLine},
  yAxis:{type:'category',data:['科技100半仓','轮动腿(含现金)','复利/再平衡效应','合计(几何)'],axisLine:AX.axisLine,axisLabel:{color:'#4a5568',fontSize:12}},
  series:[{type:'bar',data:[
      {value:+(DATA.attrib.tech_half*100).toFixed(2),itemStyle:{color:'#7fa8cf'}},
      {value:+(DATA.attrib.rotation*100).toFixed(2),itemStyle:{color:C.red}},
      {value:+((DATA.attrib.total-DATA.attrib.sum)*100).toFixed(2),itemStyle:{color:'#b0bec5'}},
      {value:+(DATA.attrib.total*100).toFixed(2),itemStyle:{color:'#4a5568'}}
    ],barWidth:'46%',label:{show:true,position:'right',formatter:'{c}pp',color:'#4a5568',fontSize:12}}]
});

// 5 敏感性
var sens = DATA.sens.slice().sort(function(a,b){return a[1]-b[1];});
lineChart('sens', {
  tooltip:{trigger:'axis',axisPointer:{type:'shadow'},valueFormatter:function(v){return v+'%';}},
  grid:{left:210,right:64,top:14,bottom:28},
  xAxis:{type:'value',axisLabel:{color:'#6b7785',fontSize:11,formatter:'{value}%'},splitLine:AX.splitLine},
  yAxis:{type:'category',data:sens.map(function(r){return r[0];}),axisLine:AX.axisLine,axisLabel:{color:'#4a5568',fontSize:11}},
  series:[{type:'bar',data:sens.map(function(r){return {value:r[1],itemStyle:{color:r[0].indexOf('主方案')>=0?C.red:'#9db4c9'}};}),
    barWidth:'58%',label:{show:true,position:'right',formatter:'{c}%',color:'#4a5568',fontSize:11}}]
});

// 6 信号诊断
var dg = DATA.diag;
lineChart('diag', {
  tooltip:{trigger:'axis'},
  legend:{data:['Top3动量','28行业等权','Bottom3动量'],top:4,textStyle:{fontSize:12,color:'#4a5568'}},
  grid:{left:52,right:20,top:44,bottom:34},
  xAxis:{type:'category',data:dg.map(function(r){return r[0];}),boundaryGap:false,axisLine:AX.axisLine,axisLabel:{color:'#6b7785',fontSize:11}},
  yAxis:{type:'value',scale:true,axisLabel:{color:'#6b7785',fontSize:11},splitLine:AX.splitLine},
  series:[
    {name:'Top3动量',type:'line',data:dg.map(function(r){return r[1];}),showSymbol:false,lineStyle:{width:2,color:C.red}},
    {name:'28行业等权',type:'line',data:dg.map(function(r){return r[2];}),showSymbol:false,lineStyle:{width:1.4,color:C.grey}},
    {name:'Bottom3动量',type:'line',data:dg.map(function(r){return r[3];}),showSymbol:false,lineStyle:{width:1.4,color:C.green}}
  ]
});
</script>
</body></html>'''

def r(v, n=2):
    return f"{v*100:.{n}f}%"

HTML = HTML.replace('__START__', meta['start']).replace('__END__', meta['end'])
HTML = HTML.replace('__YEARS__', f"{meta['years']:.2f}").replace('__DAYS__', str(meta['days']))
HTML = HTML.replace('__CAGR__', r(m['cagr'])).replace('__VOL__', r(m['vol']))
HTML = HTML.replace('__SR__', f"{m['sharpe']:.2f}").replace('__MDD__', r(m['mdd']))
HTML = HTML.replace('__TO__', r(m['turnover'], 1)).replace('__CALMAR__', f"{m['calmar']:.2f}")
HTML = HTML.replace('__BENCH__', bench_rows).replace('__ANNUAL__', ann_rows)
HTML = HTML.replace('__SENS__', sens_rows).replace('__HOLD__', hold_rows)
HTML = HTML.replace('__BLCAGR__', r(bl['cagr'])).replace('__BLVOL__', r(bl['vol']))
HTML = HTML.replace('__BLSR__', f"{bl['sharpe']:.2f}").replace('__BLMDD__', r(bl['mdd']))
HTML = HTML.replace('__BLCALMAR__', f"{bl['calmar'] if 'calmar' in bl else 0:.2f}")
HTML = HTML.replace('__BETA300__', f"{bm['沪深300']['beta']:.2f}").replace('__BETATECH__', f"{bm['科技100']['beta']:.2f}")
HTML = HTML.replace('__NREBAL__', str(D['n_rebal'])).replace('__NRISK__', str(D['n_risk']))
HTML = HTML.replace('__SENSH__', str(max(300, 26 * len(S) + 40)))
HTML = HTML.replace('__DATA__', data_js)

open(os.path.join(BASE, 'report.html'), 'w', encoding='utf-8').write(HTML)
print('written', len(HTML))
