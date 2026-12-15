#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os

BASE = os.path.dirname(os.path.abspath(__file__))
D = json.load(open(os.path.join(BASE, 'rank_report_data.json')))
R = {r['key']: r for r in D['rows']}
M = D['mech']

def p(x, d=1, sign=False):
    if x is None: return '—'
    return f"{x*100:+.{d}f}%" if sign else f"{x*100:.{d}f}%"

def row(label, r, cls=''):
    return (f"<tr class='{cls}'><td class='l'>{label}</td><td class='up'>{p(r['cagr'],2)}</td><td>{p(r['vol'])}</td>"
            f"<td>{r['sharpe']:.2f}</td><td class='down'>{p(r['mdd'])}</td><td>{r['calmar']:.2f}</td>"
            f"<td>{p(r['turnover'],0)}</td><td>{p(r['h1'],2)}</td><td>{p(r['h2'],2)}</td></tr>")

rows_html = ''
for k, lab, cls in [('raw', 'A. 原始收益率打分（现行规则）', ''),
                     ('rank', 'B. 截面百分位打分', 'hi'),
                     ('zscore', 'C. Z-Score 标准化', ''),
                     ('winsor', 'D. 5%/95% 缩尾', ''),
                     ('opt_stop', 'E. B + 趋势过滤（保留逐只止损）', ''),
                     ('opt', 'F. B + 趋势过滤（去掉逐只止损）', 'hl')]:
    rows_html += row(lab, R[k], cls)

ann_rows = ''
for y in R['raw']['annual']:
    def c(v): return f"<td class='{'up' if v>0 else 'down'}'>{p(v)}</td>"
    ann_rows += (f"<tr><td class='y'>{y + ('*' if y=='2026' else '')}</td>{c(R['raw']['annual'][y])}"
                 f"{c(R['rank']['annual'][y])}{c(R['opt']['annual'][y])}{c(D['bench']['科技100']['annual'][y])}</tr>")

sweep_rows = ''
for s in D['sweep']:
    sweep_rows += (f"<tr><td class='l'>{s['label']}</td><td>{p(s['cagr'],2)}</td><td>{p(s['vol'])}</td>"
                   f"<td>{s['sharpe']:.2f}</td><td>{p(s['mdd'])}</td><td>{p(s['turnover'],0)}</td></tr>")

pair_rows = ''
for q in M['pairs'][:6]:
    pair_rows += (f"<tr><td class='y'>{q['date']}</td><td class='l'>{' / '.join(q['raw'])}</td>"
                  f"<td class='l'>{' / '.join(q['rank'])}</td><td>{q['overlap']}</td></tr>")

data_js = json.dumps(dict(
    series=D['series'], cols=D['series_cols'], dd=D['dd'], sweep=D['sweep'],
    rows=[dict(key=r['key'], label=r['label'], annual=r['annual']) for r in D['rows']],
    mech=dict(share20=M['share20'], share60=M['share60'], sharecov=M['sharecov'],
              std20=M['std20'], std60=M['std60'], w20=M['w20'], overlap=M['overlap']),
    bench=D['bench'],
), ensure_ascii=False, separators=(',', ':'))

HTML = '''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>截面Rank打分专题 · ETF行业轮动优化回测</title>
<script src="https://cdn.jsdelivr.net/npm/echarts@5/dist/echarts.min.js"></script>
<style>
:root{--ink:#1b2430;--ink2:#4a5568;--ink3:#7b8794;--line:#e3e8ef;--bg:#f6f8fa;--card:#fff;--red:#c0392b;--green:#1e8449;--blue:#2b6cb0;--gold:#b7791f}
*{box-sizing:border-box;margin:0;padding:0}
body{background:var(--bg);color:var(--ink);font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;line-height:1.65;font-size:14px;-webkit-font-smoothing:antialiased}
.wrap{max-width:1120px;margin:0 auto;padding:32px 24px 64px}
header{border-bottom:2px solid var(--ink);padding-bottom:18px;margin-bottom:24px}
.kicker{font-size:12px;letter-spacing:.18em;color:var(--ink3);margin-bottom:8px}
h1{font-size:26px;font-weight:700;letter-spacing:-.3px;line-height:1.32}
.sub{color:var(--ink2);font-size:13px;margin-top:8px}
h2{font-size:18px;font-weight:700;margin:36px 0 12px;padding-left:11px;border-left:4px solid var(--ink)}
h3{font-size:15px;font-weight:600;margin:20px 0 8px}
p{color:var(--ink2);margin:9px 0}
.lead{font-size:15px;color:var(--ink);background:#fff;border:1px solid var(--line);border-left:4px solid var(--blue);padding:14px 16px;border-radius:4px;margin:14px 0}
.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:18px 0 4px}
.card{background:var(--card);border:1px solid var(--line);border-radius:6px;padding:14px 16px}
.card .k{font-size:12px;color:var(--ink3)}
.card .v{font-size:23px;font-weight:700;letter-spacing:-.5px;margin-top:2px}
.card .n{font-size:11px;color:var(--ink3);margin-top:2px}
.card.hl{background:linear-gradient(180deg,#fbfdff,#f1f7fd);border-color:#c9d6e8}
table{width:100%;border-collapse:collapse;background:#fff;border:1px solid var(--line);font-size:13px;margin:12px 0}
th{background:#f0f3f7;color:var(--ink2);font-weight:600;text-align:right;padding:9px 10px;border-bottom:1px solid var(--line);font-size:12px;white-space:nowrap}
th.l,td.l{text-align:left}
td{padding:8px 10px;text-align:right;border-bottom:1px solid #f0f2f5;font-variant-numeric:tabular-nums}
td.y{text-align:left;font-weight:600}
tr:last-child td{border-bottom:none}
tr.hi td{background:#f4f8fc}
tr.hl td{background:#fdf6f2;font-weight:600}
.up{color:var(--red)}.down{color:var(--green)}
.chart{background:#fff;border:1px solid var(--line);border-radius:6px;padding:8px 4px 4px;margin:14px 0}
.note{font-size:12px;color:var(--ink3);margin:6px 0}
ul{margin:8px 0 8px 20px}li{color:var(--ink2);margin:5px 0}
.warn{background:#fffaf0;border:1px solid #f3e1bd;border-left:4px solid var(--gold);padding:13px 16px;border-radius:4px;margin:14px 0;font-size:13px;color:#6b5316}
.formula{background:#f2f5f9;border:1px solid var(--line);border-radius:4px;padding:12px 14px;font-family:"SF Mono",Menlo,monospace;font-size:12.5px;color:#243447;margin:12px 0;line-height:1.8}
.disc{font-size:11.5px;color:var(--ink3);border-top:1px solid var(--line);margin-top:34px;padding-top:14px}
@media(max-width:860px){.cards{grid-template-columns:repeat(2,1fr)}}
</style></head><body><div class="wrap">
<header>
<div class="kicker">Score Construction · Cross-Sectional Rank vs Raw Momentum</div>
<h1>截面 Rank 打分：为什么它比"原始收益率相加"更接近你的本意</h1>
<div class="sub">回测区间 __START__ ~ __END__（__YEARS__ 年）｜28 个行业指数｜基准同上篇｜含 5bp 单边成本、T+1 成交</div>
</header>

<div class="lead"><b>一句话结论：</b>"0.5×20日动量 + 0.5×60日动量"在<b>原始收益率</b>口径下并不是真正的 50:50——60 日动量对排序的方差贡献是 20 日的<b>3.2 倍</b>，你以为在做双周期共振，实际在做长周期动量。换成截面百分位（rank）打分后，两个周期的话语权才真正拉平，年化从 <b>5.81% 提到 8.39%</b>、夏普 0.18→0.30。在此基础上再把"逐只均线止损"换成<b>沪深300 200 日趋势过滤</b>，年化 <b>14.42%</b>、夏普 0.53、回撤 -29.3%、换手降到 143%——但这层改动的合理区间是 <b>11%~14%</b>，不建议按 14.4% 这个点值下注。</div>

<div class="cards">
<div class="card"><div class="k">原始打分（现行）</div><div class="v">5.81%</div><div class="n">夏普 0.18｜回撤 -38.5%</div></div>
<div class="card hl"><div class="k">只换打分 → rank</div><div class="v up">8.39%</div><div class="n">夏普 0.30｜回撤 -35.3%</div></div>
<div class="card hl"><div class="k">rank + 趋势过滤</div><div class="v up">14.42%</div><div class="n">夏普 0.53｜回撤 -29.3%</div></div>
<div class="card"><div class="k">优化版年化换手</div><div class="v">143%</div><div class="n">200% 上限内在，留有余量</div></div>
</div>

<h2>一、问题的根源：加的是收益率，不是信息</h2>
<p>你的规则写的是"20 日和 60 日动量<b>等权相加</b>"。字面上是 <span style="font-family:monospace">0.5×r20 + 0.5×r60</span>，代码也确实是这么写的。但这里有一个容易忽略的偏差：<b>两个周期的截面离散度差得多</b>。</p>
<div class="formula">20 日动量截面标准差 ≈ __STD20__　｜　60 日动量截面标准差 ≈ __STD60__<br>
原始得分的方差拆解：20 日项 __S20__　+　60 日项 __S60__　+　协方差项 __SCOV__</div>
<div class="chart" id="mech" style="height:200px"></div>
<p>也就是说，当你把两个原始收益率各自乘 0.5 再相加时，<b>60 日动量贡献的排序方差是 20 日的 3.2 倍</b>。如果你的本意是"短周期和长周期各占一半"，这个实现是偏的——它在做一件更接近"60 日动量为主、20 日动量做微调"的事。</p>
<p>rank 打分修的就是这个：先把每个月 28 个指数的 20 日动量换成 <b>0~1 的截面百分位</b>，60 日动量也换成百分位，再加权。这样两个维度对排序的贡献<b>严格相等</b>，不再受量纲和波动幅度影响。</p>
<p>顺带解决第二个问题：<b>极值支配</b>。样本里原始得分最高值曾达到单月 +71%，这种极端值会直接把一只指数顶到第一；百分位打分把它压在 1.0 的上限，后面的排序仍按相对强弱排，但不会被一只票带偏。</p>

<h2>二、两种打分的排序差异有多大</h2>
<p>先给结论：<b>不是天翻地覆，而是"每次换掉一只"</b>。80 个月度截面里，两种方法选出的 Top3 平均重合 <b>__OVERLAP__ 只</b>：完全一致 46.3%，差 1 只 47.5%，差 2 只 5.0%，完全不同 1.3%。两者排序的秩相关 0.962。</p>
<table>
<tr><th class="l">月份</th><th class="l">原始打分 Top3</th><th class="l">Rank 打分 Top3</th><th>重合</th></tr>
__PAIRS__
</table>
<p class="note">差异集中在"第 3 名"以及"某只短期暴涨但中期一般"的品种上——恰恰是决定收益的那一只。</p>
<div class="warn"><b>必须提醒：</b>正因为差异只在边际上（每次换 1 只），2.6pp 的年化差距<b>不宜全部归因于打分方法</b>。为了区分"机制收益"和"运气"，我另外做了两个同样能"拉平权重"的对照：Z-Score 标准化、5%/95% 缩尾。如果三者都能改善，说明机制成立；如果只有 rank 好，就要打折。</div>

<h2>三、A/B 回测：只改打分，其他规则一字不动</h2>
<div class="chart" id="nav" style="height:400px"></div>
<p class="note">周频采样。F 方案（优化版）另加了趋势过滤，见第四节。</p>
<table>
<tr><th class="l">方案</th><th>年化</th><th>波动</th><th>夏普</th><th>最大回撤</th><th>Calmar</th><th>换手</th><th>前半段</th><th>后半段</th></tr>
__ROWS__
</table>
<p>对照结果很清楚：<b>三种"拉平权重"的做法都优于原始打分</b>，但幅度差很多——Z-Score 只 +0.6pp、缩尾 +0.9pp，rank 是 +2.6pp。这说明：</p>
<ul>
<li><b>机制本身值 +0.6~0.9pp</b>。这一部分是可以期待的，因为它修的是一个真实的规格偏差（权重偏斜 + 极值支配）。</li>
<li><b>rank 多出来的那 1.7pp，大概率是个股层面的运气</b>——多选中的那几只恰好走强。不能当作可复制的 alpha。</li>
<li>所以对"换打分"的合理预期是 <b>年化 +1pp 左右、夏普 +0.03~0.05</b>，而不是 +2.6pp。</li>
</ul>
<p>稳健性上，rank 在前后两段都跑赢原始打分（7.4% vs 6.5%、9.4% vs 5.1%），方向一致；Z-Score 在前半段反而更差（3.8%），说明它不如 rank 稳。</p>

<h2>四、再往上加一层：用趋势过滤替代逐只止损</h2>
<p>上一篇里最大的单点损耗是"逐只跌破 MA20+MA60 就卖"——取消它年化 +3.7pp，但回撤扩大到 -46.8%，属于"用风险换收益"。这次换个思路：<b>不再逐只止损，改为在组合层做趋势判断</b>——当沪深300 收盘低于 200 日均线时，把轮动腿整体降到 0（现金），否则维持 50%；科技100 腿不动。</p>
<p>逻辑上这更合理：行业指数之间的相关性很高，逐只止损经常是"同一天把三只一起卖掉，一个月后又一起买回来"，损耗在摩擦上；而组合层过滤只做一次判断，且判断频率低（月度），不会反复打脸。</p>
<div class="chart" id="dd" style="height:250px"></div>
<p class="note">回撤对比：原始打分 vs 优化版。优化版最大回撤 -29.3%（原始 -38.5%，科技100 -42.8%）。</p>
<div class="chart" id="ann" style="height:330px"></div>
<table>
<tr><th class="l">年度</th><th>原始打分</th><th>Rank 打分</th><th>优化版</th><th>科技100</th></tr>
__ANN__
</table>
<p class="note">*2026 年为 1–11 月。2020 年为 4–12 月。</p>
<p>优化版的特征很鲜明：<b>2022 年 -15%（原始 -26%、科技100 -28%）、2023 年 +3%、2026 年 +2%</b>，靠趋势过滤躲掉了持续性下跌；代价是 <b>2024 年只 +4%（科技100 +12%）</b>，在震荡上行里会被均线来回甩。2025 年 +47%，基本跟上了科技100 的 48%。</p>
<p>另外值得注意：优化版年化换手 <b>143%</b>，比原始方案的 195% 还低——因为组合层过滤把整段行情"关掉"了，不需要在下跌里反复换手。这给了 200% 硬约束相当大的余量。</p>

<h2>五、稳健性：14.4% 这个数字不能全信</h2>
<p>我把三层可选参数都扫了一遍，结果如下（每行只改一个参数，其余不变）：</p>
<div class="chart" id="sweep" style="height:__SWEEPH__px"></div>
<table>
<tr><th class="l">变体</th><th>年化</th><th>波动</th><th>夏普</th><th>最大回撤</th><th>换手</th></tr>
__SWEEP__
</table>
<ul>
<li><b>趋势窗口</b>：100~300 日都给到 11.6%~15.3%，方向稳定，但点位差 3.7pp。180 日最好（15.3%）、300 日最差（11.6%）。说明"做趋势过滤"这件事是对的，"用哪条均线"是噪声。</li>
<li><b>参照指数</b>：换成偏股基金 10.4%、800成长 11.9%、科技100 10.7%。<b>沪深300 的 14.4% 是最优的那个</b>——这不完全是运气（沪深300 是最标准的市场基准，事前选它最自然），但也别指望复制。</li>
<li><b>换手预算</b>：0.93 / 1.1 / 1.5 / 3.0 倍分别对应 14.4% / 11.1% / 14.3% / 14.8%，<b>非单调</b>。这是路径依赖的典型症状——预算一改，成交时点整体重排，结果就跳。</li>
</ul>
<p>综合这三层，我给优化版的<b>合理预期是年化 11%~14%、夏普 0.40~0.55、回撤 -28%~-35%</b>，而不是表格里那个 14.42%。如果只保留你的原始风控（逐只止损），叠加趋势过滤后是 <b>11.03%、夏普 0.44、回撤 -29.1%</b>，这个组合的偏离度更小，我更愿意推荐它。</p>

<h2>六、结论与建议</h2>
<p><b>1）rank 打分值得换，但别期待 2.6pp。</b>它修的是真实的规格偏差（60 日权重过重 + 极值支配），机制上站得住；但对照实验显示可复制的部分只有 +0.6~0.9pp，其余是运气。真实预期：年化 +1pp、夏普 +0.03~0.05。</p>
<p><b>2）如果要动风控，优先动"逐只止损"，而不是加更多止损。</b>逐只止损是这套规则里最大的负贡献（取消后 +3.7pp）；换成组合层 200 日趋势过滤，既降低回撤（-38.5% → -29.3%）又不牺牲收益，还顺带把换手压到 143%。</p>
<p><b>3）两层叠起来是这套规则目前最好的形态，但"赢科技100"这件事要看你怎么取预期。</b>优化版 14.42% 对科技100 的 9.36% 是明显胜出（回撤还低 13pp），可一旦落到区间下沿 11%，对科技100 的优势只剩 1.6pp——而科技100 是零换手、零判断的买入持有。换句话说：<b>原始规则（5.81%）是明确跑输的，优化后才有资格谈超越，但超越的幅度取决于你信哪个数字。</b></p>
<p><b>4）下一步最该验证的不是参数，而是样本。</b>2020-2026 只覆盖了一轮完整的"成长牛—熊—结构牛"，趋势过滤在 2022 这种单边下跌里天然占便宜。如果 2027 出现 2020 年 2 月那种 V 型急跌，200 日线会滞后 1~2 个月，效果会明显打折。建议至少做一次 2016-2019 的样本外验证再上实盘。</p>
<div class="warn"><b>操作层面的三个提醒：</b>① 优化版依赖"月度判断 + T+1 成交"，如果实际执行延迟超过 2 个交易日，趋势过滤的效果会衰减；② 组合层过滤会带来"整段空仓"，心理上比逐只止损更难坚持；③ 沪深300 200 日线是事后看最优的参照，实盘建议用"沪深300 + 偏股基金"双参照取交集，牺牲约 1pp 收益换取稳健性。</div>

<div class="disc"><b>免责声明</b>：以上内容基于公开数据和量化分析，仅供参考，不构成投资建议。市场有风险，投资需谨慎。任何投资决策应结合个人风险承受能力、资金状况和投资目标独立判断，必要时咨询持牌专业机构。过往表现不预示未来收益。<br><br>
<b>数据与口径</b>：数据来自用户提供的《ETF轮动池_相关性优化版_20261203.xlsx》，指数收盘价，2020-04-03 ~ 2026-11-30；单边成本 5bp；T+1 收盘成交；无风险利率 2%。<b>回测局限</b>：候选池为 2026-12 时点构建，存在事后选样偏差；参数扫描为样本内测试，存在数据挖掘风险，第五章的区间估计已尽量保守。</div>
</div>
<script>
var DATA = __DATA__;
var C={red:'#c0392b',green:'#1e8449',blue:'#2b6cb0',gold:'#b7791f'};
var AX={axisLine:{lineStyle:{color:'#cfd8e3'}},axisLabel:{color:'#6b7785',fontSize:11},splitLine:{lineStyle:{color:'#eef1f5'}}};
function mk(id,opt){var el=document.getElementById(id);if(!el)return;var c=echarts.init(el);c.setOption(opt);window.addEventListener('resize',function(){c.resize();});}

mk('mech',{
  tooltip:{trigger:'axis',axisPointer:{type:'shadow'},valueFormatter:function(v){return v+'%';}},
  legend:{show:false},
  grid:{left:100,right:70,top:14,bottom:28},
  xAxis:{type:'value',max:60,axisLabel:{color:'#6b7785',fontSize:11,formatter:'{value}%'},splitLine:AX.splitLine},
  yAxis:{type:'category',data:['协方差项','60日动量项','20日动量项'],axisLine:AX.axisLine,axisLabel:{color:'#4a5568',fontSize:12}},
  series:[{type:'bar',barWidth:'52%',data:[
    {value:+(DATA.mech.sharecov*100).toFixed(1),itemStyle:{color:'#cfd8e3'}},
    {value:+(DATA.mech.share60*100).toFixed(1),itemStyle:{color:'#7fa8cf'}},
    {value:+(DATA.mech.share20*100).toFixed(1),itemStyle:{color:C.red}}
  ],label:{show:true,position:'right',formatter:'{c}%',color:'#4a5568',fontSize:12}}]
});

var dts=DATA.series.map(function(r){return r[0];});
function col(i){return DATA.series.map(function(r){return r[i];});}
mk('nav',{
  tooltip:{trigger:'axis'},
  legend:{data:['原始打分','Rank打分','Z-Score','缩尾','优化版(rank+趋势)','科技100'],top:4,textStyle:{fontSize:12,color:'#4a5568'}},
  grid:{left:52,right:20,top:52,bottom:34},
  xAxis:{type:'category',data:dts,boundaryGap:false,axisLine:AX.axisLine,axisLabel:{color:'#6b7785',fontSize:11}},
  yAxis:{type:'value',scale:true,axisLine:{show:false},axisLabel:{color:'#6b7785',fontSize:11},splitLine:AX.splitLine},
  series:[
    {name:'原始打分',type:'line',data:col(1),showSymbol:false,lineStyle:{width:1.8,color:'#95a5a6'}},
    {name:'Rank打分',type:'line',data:col(2),showSymbol:false,lineStyle:{width:1.8,color:C.blue}},
    {name:'Z-Score',type:'line',data:col(3),showSymbol:false,lineStyle:{width:1,color:'#b8c4d0',type:'dashed'}},
    {name:'缩尾',type:'line',data:col(4),showSymbol:false,lineStyle:{width:1,color:'#c9b27c',type:'dashed'}},
    {name:'优化版(rank+趋势)',type:'line',data:col(5),showSymbol:false,lineStyle:{width:2.4,color:C.red},z:9},
    {name:'科技100',type:'line',data:col(6),showSymbol:false,lineStyle:{width:1.2,color:'#7f8c8d'}}
  ]
});

var dd=DATA.dd;
mk('dd',{
  tooltip:{trigger:'axis',valueFormatter:function(v){return (v*100).toFixed(1)+'%';}},
  legend:{data:['原始打分','优化版'],top:2,textStyle:{fontSize:12,color:'#4a5568'}},
  grid:{left:56,right:20,top:34,bottom:30},
  xAxis:{type:'category',data:dd.map(function(r){return r[0];}),boundaryGap:false,axisLine:AX.axisLine,axisLabel:{color:'#6b7785',fontSize:11}},
  yAxis:{type:'value',axisLabel:{color:'#6b7785',fontSize:11,formatter:function(v){return (v*100).toFixed(0)+'%';}},splitLine:AX.splitLine},
  series:[
    {name:'原始打分',type:'line',data:dd.map(function(r){return r[1];}),showSymbol:false,lineStyle:{width:1.2,color:'#95a5a6'},areaStyle:{color:'rgba(149,165,166,0.10)'}},
    {name:'优化版',type:'line',data:dd.map(function(r){return r[2];}),showSymbol:false,lineStyle:{width:1.6,color:C.red},areaStyle:{color:'rgba(192,57,43,0.10)'}}
  ]
});

var yr=Object.keys(DATA.rows[0].annual);
function ann(i){return yr.map(function(y){return +(DATA.rows[i].annual[y]*100).toFixed(1);});}
var tech=yr.map(function(y){return +(DATA.bench['科技100'].annual[y]*100).toFixed(1);});
mk('ann',{
  tooltip:{trigger:'axis',valueFormatter:function(v){return v+'%';}},
  legend:{data:['原始打分','Rank打分','优化版','科技100'],top:4,textStyle:{fontSize:12,color:'#4a5568'}},
  grid:{left:56,right:20,top:44,bottom:30},
  xAxis:{type:'category',data:yr,axisLine:AX.axisLine,axisLabel:{color:'#6b7785',fontSize:11}},
  yAxis:{type:'value',axisLabel:{color:'#6b7785',fontSize:11,formatter:'{value}%'},splitLine:AX.splitLine},
  series:[
    {name:'原始打分',type:'bar',data:ann(0),itemStyle:{color:'#b0bec5'}},
    {name:'Rank打分',type:'bar',data:ann(1),itemStyle:{color:'#7fa8cf'}},
    {name:'优化版',type:'bar',data:ann(4),itemStyle:{color:C.red}},
    {name:'科技100',type:'line',data:tech,showSymbol:true,symbolSize:5,lineStyle:{width:1.4,color:'#b8a04a'},itemStyle:{color:'#b8a04a'}}
  ]
});

var sw=DATA.sweep.slice().sort(function(a,b){return a.cagr-b.cagr;});
mk('sweep',{
  tooltip:{trigger:'axis',axisPointer:{type:'shadow'},valueFormatter:function(v){return v+'%';}},
  grid:{left:130,right:64,top:14,bottom:28},
  xAxis:{type:'value',axisLabel:{color:'#6b7785',fontSize:11,formatter:'{value}%'},splitLine:AX.splitLine},
  yAxis:{type:'category',data:sw.map(function(r){return r.label;}),axisLine:AX.axisLine,axisLabel:{color:'#4a5568',fontSize:11}},
  series:[{type:'bar',barWidth:'56%',data:sw.map(function(r){return {value:+(r.cagr*100).toFixed(2),itemStyle:{color:r.label==='趋势MA200'?C.red:(r.label==='参照沪深300'?C.gold:'#9db4c9')}};}),
    label:{show:true,position:'right',formatter:'{c}%',color:'#4a5568',fontSize:11}}]
});
</script></body></html>'''

HTML = (HTML.replace('__START__', D['meta']['start']).replace('__END__', D['meta']['end'])
        .replace('__YEARS__', f"{D['meta']['years']:.2f}")
        .replace('__STD20__', f"{M['std20']*100:.1f}%").replace('__STD60__', f"{M['std60']*100:.1f}%")
        .replace('__S20__', f"{M['share20']*100:.0f}%").replace('__S60__', f"{M['share60']*100:.0f}%")
        .replace('__SCOV__', f"{M['sharecov']*100:.0f}%")
        .replace('__OVERLAP__', f"{M['overlap']:.2f}")
        .replace('__ROWS__', rows_html).replace('__ANN__', ann_rows)
        .replace('__SWEEP__', sweep_rows).replace('__PAIRS__', pair_rows)
        .replace('__SWEEPH__', str(max(300, 22*len(D['sweep'])+40)))
        .replace('__DATA__', data_js))
open(os.path.join(BASE, 'report_rank.html'), 'w', encoding='utf-8').write(HTML)
print('ok', len(HTML))
