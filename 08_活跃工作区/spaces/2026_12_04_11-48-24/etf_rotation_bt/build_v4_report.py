#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os

BASE = os.path.dirname(os.path.abspath(__file__))
D = json.load(open(os.path.join(BASE, 'v4_data.json')))
T = D['tbl']; M = D['meta']

def p(x, d=1, sign=False):
    if x is None: return '—'
    return f"{x*100:+.{d}f}%" if sign else f"{x*100:.{d}f}%"

rows_html = ''
for k, cls in [('main', 'hl'), ('buf2', ''), ('buf3', ''), ('thr', ''), ('notech', ''), ('static50', 'hi'), ('static40', '')]:
    r = T[k]
    rows_html += (f"<tr class='{cls}'><td class='l'>{r['label']}</td><td class='up'>{p(r['cagr'],2)}</td><td>{p(r['vol'])}</td>"
                  f"<td>{r['sharpe']:.2f}</td><td class='down'>{p(r['mdd'])}</td><td>{r['calmar']:.2f}</td>"
                  f"<td>{p(r['turnover'],0)}</td></tr>")

bench_html = ''
for k in ['科技100', '红利低波', '中证全指', '沪深300', '偏股基金']:
    r = T[k]
    bench_html += (f"<tr><td class='l'>{r['label']}</td><td class='up'>{p(r['cagr'],2)}</td><td>{p(r['vol'])}</td>"
                   f"<td>{r['sharpe']:.2f}</td><td class='down'>{p(r['mdd'])}</td><td>{r['calmar']:.2f}</td><td>—</td></tr>")

ann_rows = ''
for y in T['main']['annual']:
    def c(v): return f"<td class='{'up' if v>0 else 'down'}'>{p(v)}</td>"
    ann_rows += (f"<tr><td class='y'>{y + ('*' if y=='2026' else '')}</td>{c(T['main']['annual'][y])}"
                 f"{c(T['static50']['annual'][y])}{c(T['科技100']['annual'][y])}{c(T['红利低波']['annual'][y])}</tr>")

sw_rows = ''
for s in D['sweep']:
    cls = 'hl' if s['label'] == '0.0%' else ''
    sw_rows += (f"<tr class='{cls}'><td class='l'>缓冲 {s['label']}</td><td>{p(s['cagr'],2)}</td><td>{p(s['vol'])}</td>"
                f"<td>{s['sharpe']:.2f}</td><td>{p(s['mdd'])}</td><td>{p(s['turnover'],0)}</td></tr>")
for s in D['confirm']:
    sw_rows += (f"<tr><td class='l'>{s['label']}</td><td>{p(s['cagr'],2)}</td><td>{p(s['vol'])}</td>"
                f"<td>{s['sharpe']:.2f}</td><td>{p(s['mdd'])}</td><td>{p(s['turnover'],0)}</td></tr>")

mon_rows = ''
_mm = D['monthly']
for i in range(1, len(_mm)):
    m, r, on = _mm[i][0], _mm[i][1], _mm[i-1][2]
    if m[:4] != '2022': continue
    mon_rows += (f"<tr><td class='y'>{m}</td><td>{'多头' if on else '空头'}</td>"
                 f"<td class='{'up' if r>0 else 'down'}'>{p(r)}</td></tr>")

data_js = json.dumps(dict(
    series=D['series'], cols=D['cols'], dd=D['dd'], sweep=D['sweep'], confirm=D['confirm'],
    annual={k: T[k]['annual'] for k in ['main', 'static50', '科技100', '红利低波']},
), ensure_ascii=False, separators=(',', ':'))

HTML = '''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>80%仓位下限 + 中证全指MA120择时 + 红利低波填仓</title>
<script src="https://cdn.jsdelivr.net/npm/echarts@5/dist/echarts.min.js"></script>
<style>
:root{--ink:#1b2430;--ink2:#4a5568;--ink3:#7b8794;--line:#e3e8ef;--bg:#f6f8fa;--card:#fff;--red:#c0392b;--green:#1e8449;--blue:#2b6cb0;--gold:#b7791f}
*{box-sizing:border-box;margin:0;padding:0}
body{background:var(--bg);color:var(--ink);font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;line-height:1.65;font-size:14px;-webkit-font-smoothing:antialiased}
.wrap{max-width:1120px;margin:0 auto;padding:32px 24px 64px}
header{border-bottom:2px solid var(--ink);padding-bottom:18px;margin-bottom:24px}
.kicker{font-size:12px;letter-spacing:.18em;color:var(--ink3);margin-bottom:8px}
h1{font-size:25px;font-weight:700;letter-spacing:-.3px;line-height:1.34}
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
.formula{background:#f2f5f9;border:1px solid var(--line);border-radius:4px;padding:12px 14px;font-family:"SF Mono",Menlo,monospace;font-size:12.5px;color:#243447;margin:12px 0;line-height:1.9}
.disc{font-size:11.5px;color:var(--ink3);border-top:1px solid var(--line);margin-top:34px;padding-top:14px}
@media(max-width:860px){.cards{grid-template-columns:repeat(2,1fr)}}
</style></head><body><div class="wrap">
<header>
<div class="kicker">Regime Switch · 80% Equity Floor · Dividend Low-Vol as Risk-Off Sleeve</div>
<h1>中证全指 MA120 择时 + 红利低波填仓：能跑，但跑不出稳定优势</h1>
<div class="sub">回测区间 __START__ ~ __END__（__YEARS__ 年）｜28 个行业指数 + 红利低波 + 科技100｜单边成本 5bp｜T+1 成交</div>
</header>

<div class="lead"><b>结论先行：</b>按你说的规则（中证全指跌破 MA120 时把轮动腿换成红利低波，站上则做强势行业）跑出来是 <b>年化 7.06%、夏普 0.20、最大回撤 -39.5%</b>，比上一版（5.81%）好，方向上是对的——<b>同一窗口下旧版（半仓轮动+半仓科技100）只有 1.80%，新设计 7.06%</b>，主要靠红利低波在空头期提供了正收益。但风险调整后<b>仍不如"科技100 50% + 红利低波 50%"的静态配置</b>（6.35%、夏普 0.26、回撤 -21.7%）——它多赚 0.7pp，却多担 8.3pp 波动、深 18pp 回撤。更关键的是：<b>结果完全取决于你没指定的那个参数</b>——给 MA120 加 0%~4% 的缓冲带，年化在 <b>5.2%~14.7%</b> 之间无规律跳动，没有稳定解。</div>

<div class="cards">
<div class="card hl"><div class="k">主方案（MA120 / 无缓冲）</div><div class="v">7.06%</div><div class="n">夏普 0.20｜回撤 -39.5%</div></div>
<div class="card"><div class="k">静态 科技100/红利低波 50/50</div><div class="v">6.35%</div><div class="n">夏普 0.26｜回撤 -21.7%</div></div>
<div class="card"><div class="k">年化单边换手</div><div class="v">345%</div><div class="n">200% 硬约束 ≈ 1.7 倍</div></div>
<div class="card"><div class="k">缓冲带 0~4% 的极差</div><div class="v">9.5pp</div><div class="n">5.17% ~ 14.65%</div></div>
</div>

<h2>一、数据与口径（两处需要你知道）</h2>
<div class="warn"><b>① 中证全指不在你给的 Excel 里。</b>新文件的"宽基指数行情"只加了红利低波（H30269.CSI），没有中证全指。我用同花顺 iFinD 补了 000985.CSI 的日频收盘（2020-01-02 ~ 2026-11-30），与你的交易日历逐日对齐，<b>1674 个交易日零缺失</b>；区间涨幅 +11.4%、年化波动 20.6%，与沪深300（-0.9%）的背离符合全指含中小盘的特征，量级可信。<br>
<b>② 回测起点变成 2020-07-06。</b>中证全指需要 120 日均线预热，比前两轮的 2020-04-03 晚 3 个月，正好错过 2020 年二季度那波急涨——所以本报告里所有基准的收益都会比前两份低（科技100 从 9.36% 降到 5.34%），<b>不能和前两份报告的数字直接对比</b>。</div>
<p class="note">另：所有指数均为<b>价格指数</b>（不含分红）。红利低波股息率约 4%~5%，行业指数约 1%~2%，因此实盘（含分红再投）时红利低波的真实收益应比这里高约 3pp/年，本回测对它是偏保守的。</p>

<h2>二、规则落地：我做了三个判断</h2>
<table>
<tr><th class="l" style="width:24%">你的要求</th><th class="l">本回测的实现</th></tr>
<tr><td class="l">股票仓位 ≥80%</td><td class="l">作为硬下限检查：任意时点权益低于 80% 就用红利低波补足。实际运行中这条<b>几乎不触发</b>——多头时 3×16.7% + 科技50% = 100%，空头时 红利50% + 科技50% = 100%</td></tr>
<tr><td class="l">中证全指 &lt; MA120 → 红利低波填仓</td><td class="l">月末收盘判断信号，次日成交；轮动腿的 50% 整段换成红利低波（<b>不保留行业暴露</b>），科技100 腿不动</td></tr>
<tr><td class="l">MA120 上方 → 趋势动量做多强势行业</td><td class="l">20/60 日动量等权打分（截面百分位），取前 3，等权 16.7%，单只不超总仓位 25%</td></tr>
<tr><td class="l">科技100 的处理（你未说明）</td><td class="l">沿用上一轮：<b>固定 50% 核心仓</b>，不参与择时。另跑了"科技30%/70%/0%"三档做敏感性</td></tr>
<tr><td class="l">换手约束（你未重申）</td><td class="l">仍按 <b>年化单边 200%</b> 设预算，但择时切换作为强制交易不受节流——这直接导致实际换手 345%（见第五节）</td></tr>
</table>

<h2>三、主结果</h2>
<table>
<tr><th class="l">方案</th><th>年化</th><th>波动</th><th>夏普</th><th>最大回撤</th><th>Calmar</th><th>年化换手</th></tr>
__ROWS__
</table>
<table>
<tr><th class="l">对照基准</th><th>年化</th><th>波动</th><th>夏普</th><th>最大回撤</th><th>Calmar</th><th>换手</th></tr>
__BENCH__
</table>
<div class="chart" id="nav" style="height:410px"></div>
<p class="note">周频采样。A=主方案，B=加2%缓冲，E=无科技100，F=静态50/50。</p>
<div class="chart" id="dd" style="height:240px"></div>
<p>回撤结构差异比收益更值得看：主方案最大回撤 <b>-39.5%</b>，静态 50/50 只有 <b>-21.7%</b>。原因很直接——<b>科技100 的 50% 从不择时</b>，它一个人就贡献了组合绝大部分的下行；而择时只调另外 50%，且红利低波（波动 16.4%）并不比行业指数（约 30%）低那么多，切换带来的波动压缩有限。</p>

<h2>四、分年表现</h2>
<div class="chart" id="ann" style="height:330px"></div>
<table>
<tr><th class="l">年度</th><th>主方案</th><th>静态50/50</th><th>科技100</th><th>红利低波</th></tr>
__ANN__
</table>
<p class="note">*2026 年为 1–11 月；2020 年为 7–12 月。</p>
<p>两个特征：<b>2022 年主方案 -26.5%</b>，比静态 50/50 的 -15.3% 还差 11pp——这是择时失败最集中的一年；<b>2025 年 +45.1%</b>，接近科技100 的 +48.3%，因为全年大部分时间处于多头状态。也就是说，<b>它的收益分布更像"科技100 的放大器"，而不是"科技100 的减震器"</b>。</p>

<h2>五、2022 年：MA120 是怎么被打脸的</h2>
<p>2022 年是检验择时的关键年份。中证全指从年初一路下行，但中间有两段像样的反弹，MA120 信号跟着翻来翻去：</p>
<table>
<tr><th class="l">月份</th><th>上月信号</th><th>当月组合收益</th></tr>
__MONTH__
</table>
<p class="note">信号在月末生成、次日生效，所以"当月收益"对应的是上月末的信号。</p>
<p><b>6 月末翻多 → 7 月买入光伏、储能、粮食（当月 -1.4%）→ 8 月继续挨打（-5.9%）→ 8 月末才翻空。</b>这一进一出，两次都踩在拐点上，多亏约 <b>7pp</b>；随后 9 月在空头状态下又被 50% 的科技100 拖累 -6.4%。全年 -26.5%，而"科技100 50% + 红利低波 50%"静态组合是 -15.3%。这也解释了为什么加 2%~3% 缓冲带能显著改善——它恰好躲掉了 2022 年这两次假信号。</p>
<div class="warn"><b>但"恰好"是关键词。</b>缓冲带不是先验给定的参数，它是事后调出来的。下一节说明为什么不能把 3% 缓冲的 14.65% 当作预期收益。</div>

<h2>六、参数悬崖：同一个规则，5% 到 15%</h2>
<div class="chart" id="sweep" style="height:300px"></div>
<table>
<tr><th class="l">变体</th><th>年化</th><th>波动</th><th>夏普</th><th>最大回撤</th><th>换手</th></tr>
__SWEEP__
</table>
<ul>
<li><b>缓冲带 0→3%</b>：7.06% → 14.65%，一路向上，看起来"加缓冲就好"；</li>
<li><b>缓冲带 3%→4%</b>：14.65% → <b>5.17%</b>，一步跌回原点以下；</li>
<li><b>连续确认 1→3 月</b>：7.06% → 5.50% → <b>4.54%</b>，方向相反——越确认越差，因为确认会延迟离场。</li>
</ul>
<p>两个改进方向（加缓冲 vs 加确认）结论相反，且都存在悬崖，说明<b>这不是一个有稳定边际的信号</b>，而是"这条线画在哪恰好躲过了哪几次假突破"。真实的可持续收益，应该按<b>无缓冲的 7.06%</b> 来预期，向上不超过 10%。</p>

<h2>七、换手：200% 硬约束和这个设计不兼容</h2>
<div class="formula">择时切换：19 次 × 50%（整段轮动腿换手）= 950%　÷ 6.17 年 ≈ <b>153%/年</b><br>
行业轮动：≈ <b>190%/年</b><br>
合计 ≈ <b>345%/年</b>　＞　硬约束 200%</div>
<p>即使把动量腿完全停掉，光靠择时切换就已经吃掉 153%，留给动量调仓的额度只剩 47%/年——相当于<b>一年只能完整换一次行业</b>。这不是参数问题，是结构问题：<b>"50% 整段切换"这个动作本身就太贵了</b>。</p>
<p>把换手压到 209%（D 方案，加节流）的代价是年化从 10.15% 降到 8.82%。如果这条 200% 约束是刚性的，那这套设计只能在"择时准"和"动量活"之间二选一。</p>

<h2>八、结论与三个可选方向</h2>
<p><b>1）这套设计是能跑的，而且相比旧版是实质改善。</b>同一窗口（2020-07 起）旧版只有 <b>1.80%</b>（原始打分）/ <b>5.39%</b>（rank 打分），新设计 <b>7.06%</b>。改善主要来自红利低波在空头期提供了正收益（2022 年 -2%、2023 年 +6%、2024 年 +18%），比留现金强得多——<b>把"空头期留现金"换成"空头期持有红利低波"，这个思路本身是对的</b>。</p>
<p><b>2）但它没有跑出"择时溢价"。</b>相对静态 50/50，多赚 0.7pp、多担 8.3pp 波动、回撤深 18pp，边际夏普约 0.04——基本是零补偿。原因有三个：科技100 的 50% 不择时，风险敞口没降下来；红利低波本身波动 16.4%，不是低风险资产；MA120 在 77 个月里切换 19 次，假信号太多。</p>
<p><b>3）200% 换手与"整段切换"结构性冲突。</b>要同时保留择时和动量，换手必须放到 300%~350%；要守住 200%，就得放弃其中一条腿。</p>
<h3>三个方向，按我的偏好排序</h3>
<ul>
<li><b>方向一（推荐）：把红利低波从"条件性填仓"改成"常设配置"。</b>科技100 50% + 红利低波 50% 静态，年化 6.35%、夏普 0.26、回撤 -21.7%，零换手、零判断。如果还想保留择时，就用它做<b>±10%~20% 的小幅偏离</b>（多头 60/40、空头 40/60），而不是整段换掉 50%——这样单次换手只有 10~20pp，200% 约束轻松满足。</li>
<li><b>方向二：保留你的设计，但把换手上限放到 300%~350%，并接受 7%~10% 的收益预期。</b>这是"规则不变、只松约束"的版本，代价是实际交易成本与跟踪误差会明显上升。</li>
<li><b>方向三：如果一定要用 MA120 择时，改用"月度缓冲带 2%~3% + 只调 20% 仓位"的组合。</b>但请注意第六节的悬崖——这个参数没有稳定解，我会把它当"风格选择"而不是"优化结果"。</li>
</ul>
<div class="warn"><b>一句话总结：</b>你原来的"半仓科技100"是个很强的贝塔，红利低波又是个很强的防御资产，两者静态混合已经能拿到 6.35%/夏普 0.26/回撤 -21.7%。<b>在 80% 仓位下限的约束下，任何择时都只能在这两个资产之间搬仓位，搬得越猛，摩擦和错判越多。</b>真要提升，方向不在择时，而在"科技100 之外那 50% 里能不能找到比红利低波更好的常设资产"。</div>

<div class="disc"><b>免责声明</b>：以上内容基于公开数据和量化分析，仅供参考，不构成投资建议。市场有风险，投资需谨慎。任何投资决策应结合个人风险承受能力、资金状况和投资目标独立判断，必要时咨询持牌专业机构。过往表现不预示未来收益。<br><br>
<b>数据与口径</b>：行业指数与红利低波来自用户提供的《ETF轮动池_相关性优化版_20261203(1).xlsx》；中证全指（000985.CSI）由同花顺 iFinD 补齐，日频收盘，与交易日历逐日对齐。回测区间 2020-07-06 ~ 2026-11-30，单边成本 5bp，T+1 收盘成交，无风险利率 2%。<b>局限</b>：① 候选池为 2026-12 时点构建，存在事后选样；② 全部为价格指数，未计分红（对红利低波偏保守约 3pp/年）；③ 择时与动量的参数扫描为样本内测试，第六节已说明其不稳定性；④ 80% 仓位下限在多头/空头两种状态下均自动满足，未对结果产生实质约束。</div>
</div>
<script>
var DATA = __DATA__;
var C={red:'#c0392b',green:'#1e8449',blue:'#2b6cb0',gold:'#b7791f'};
var AX={axisLine:{lineStyle:{color:'#cfd8e3'}},axisLabel:{color:'#6b7785',fontSize:11},splitLine:{lineStyle:{color:'#eef1f5'}}};
function mk(id,opt){var el=document.getElementById(id);if(!el)return;var c=echarts.init(el);c.setOption(opt);window.addEventListener('resize',function(){c.resize();});}

var dts=DATA.series.map(function(r){return r[0];});
function col(i){return DATA.series.map(function(r){return r[i];});}
mk('nav',{
  tooltip:{trigger:'axis'},
  legend:{data:['A 主方案','B +2%缓冲','E 无科技100','F 静态50/50','科技100','红利低波'],top:4,textStyle:{fontSize:12,color:'#4a5568'}},
  grid:{left:52,right:20,top:52,bottom:34},
  xAxis:{type:'category',data:dts,boundaryGap:false,axisLine:AX.axisLine,axisLabel:{color:'#6b7785',fontSize:11}},
  yAxis:{type:'value',scale:true,axisLine:{show:false},axisLabel:{color:'#6b7785',fontSize:11},splitLine:AX.splitLine},
  series:[
    {name:'A 主方案',type:'line',data:col(1),showSymbol:false,lineStyle:{width:2.4,color:C.red},z:9},
    {name:'B +2%缓冲',type:'line',data:col(2),showSymbol:false,lineStyle:{width:1.5,color:C.gold}},
    {name:'E 无科技100',type:'line',data:col(3),showSymbol:false,lineStyle:{width:1.2,color:'#b8a04a',type:'dashed'}},
    {name:'F 静态50/50',type:'line',data:col(4),showSymbol:false,lineStyle:{width:2,color:C.blue},z:8},
    {name:'科技100',type:'line',data:col(5),showSymbol:false,lineStyle:{width:1,color:'#95a5a6'}},
    {name:'红利低波',type:'line',data:col(6),showSymbol:false,lineStyle:{width:1,color:'#7fa8cf'}}
  ]
});

var dd=DATA.dd;
mk('dd',{
  tooltip:{trigger:'axis',valueFormatter:function(v){return (v*100).toFixed(1)+'%';}},
  legend:{data:['主方案','静态50/50'],top:2,textStyle:{fontSize:12,color:'#4a5568'}},
  grid:{left:56,right:20,top:34,bottom:30},
  xAxis:{type:'category',data:dd.map(function(r){return r[0];}),boundaryGap:false,axisLine:AX.axisLine,axisLabel:{color:'#6b7785',fontSize:11}},
  yAxis:{type:'value',axisLabel:{color:'#6b7785',fontSize:11,formatter:function(v){return (v*100).toFixed(0)+'%';}},splitLine:AX.splitLine},
  series:[
    {name:'主方案',type:'line',data:dd.map(function(r){return r[1];}),showSymbol:false,lineStyle:{width:1.4,color:C.red},areaStyle:{color:'rgba(192,57,43,0.10)'}},
    {name:'静态50/50',type:'line',data:dd.map(function(r){return r[2];}),showSymbol:false,lineStyle:{width:1.4,color:C.blue},areaStyle:{color:'rgba(43,108,176,0.08)'}}
  ]
});

var yr=Object.keys(DATA.annual.main);
function ann(k){return yr.map(function(y){return +(DATA.annual[k][y]*100).toFixed(1);});}
mk('ann',{
  tooltip:{trigger:'axis',valueFormatter:function(v){return v+'%';}},
  legend:{data:['主方案','静态50/50','科技100','红利低波'],top:4,textStyle:{fontSize:12,color:'#4a5568'}},
  grid:{left:58,right:20,top:44,bottom:30},
  xAxis:{type:'category',data:yr,axisLine:AX.axisLine,axisLabel:{color:'#6b7785',fontSize:11}},
  yAxis:{type:'value',axisLabel:{color:'#6b7785',fontSize:11,formatter:'{value}%'},splitLine:AX.splitLine},
  series:[
    {name:'主方案',type:'bar',data:ann('main'),itemStyle:{color:C.red}},
    {name:'静态50/50',type:'bar',data:ann('static50'),itemStyle:{color:C.blue}},
    {name:'科技100',type:'line',data:ann('科技100'),showSymbol:true,symbolSize:5,lineStyle:{width:1.3,color:'#95a5a6'},itemStyle:{color:'#95a5a6'}},
    {name:'红利低波',type:'line',data:ann('红利低波'),showSymbol:true,symbolSize:5,lineStyle:{width:1.3,color:'#b7791f'},itemStyle:{color:'#b7791f'}}
  ]
});

var sw=DATA.sweep.map(function(s){return [s.label,+(s.cagr*100).toFixed(2)];});
var cf=DATA.confirm.map(function(s){return [s.label,+(s.cagr*100).toFixed(2)];});
var CAT=sw.map(function(r){return '缓冲'+r[0];}).concat(cf.map(function(r){return r[0];}));
var SWD=sw.map(function(r){return r[1];}).concat([null,null,null]);
var CFD=[null,null,null,null,null,null,null,null,null].concat(cf.map(function(r){return r[1];}));
mk('sweep',{
  tooltip:{trigger:'axis',valueFormatter:function(v){return v+'%';}},
  legend:{data:['缓冲带','连续确认'],top:2,textStyle:{fontSize:12,color:'#4a5568'}},
  grid:{left:60,right:24,top:36,bottom:30},
  xAxis:{type:'category',data:CAT,axisLine:AX.axisLine,axisLabel:{color:'#6b7785',fontSize:10,rotate:24,interval:0}},
  yAxis:{type:'value',axisLabel:{color:'#6b7785',fontSize:11,formatter:'{value}%'},splitLine:AX.splitLine},
  series:[
    {name:'缓冲带',type:'line',data:SWD,lineStyle:{width:2.2,color:C.red},itemStyle:{color:C.red},symbolSize:7,connectNulls:false,
      markLine:{silent:true,symbol:'none',data:[{yAxis:7.06,label:{formatter:'主方案 7.06%',fontSize:10,color:'#7b8794'},lineStyle:{color:'#b0bec5',type:'dashed'}}]}},
    {name:'连续确认',type:'line',data:CFD,lineStyle:{width:1.6,color:C.blue,type:'dashed'},itemStyle:{color:C.blue},symbolSize:6,connectNulls:false}
  ]
});
</script></body></html>'''

HTML = (HTML.replace('__START__', M['start']).replace('__END__', M['end']).replace('__YEARS__', f"{M['years']:.2f}")
        .replace('__ROWS__', rows_html).replace('__BENCH__', bench_html).replace('__ANN__', ann_rows)
        .replace('__SWEEP__', sw_rows).replace('__MONTH__', mon_rows).replace('__DATA__', data_js))
open(os.path.join(BASE, 'report_regime80.html'), 'w', encoding='utf-8').write(HTML)
print('ok', len(HTML))
