#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""每日科技热点图 · 三版样稿生成器

输入：data/thermo_today.json（由 industry_thermometer 的 thermometer.csv 抽取）
输出：out/v{A,B,C}_*.html  —— 单文件、纯 SVG、无外部依赖，1080 宽竖图
"""
import json
import os
from datetime import date

BASE = os.path.dirname(os.path.abspath(__file__))
D = json.load(open(os.path.join(BASE, "data", "thermo_today.json"), encoding="utf-8"))
OUT = os.path.join(BASE, "out")
os.makedirs(OUT, exist_ok=True)

_today = date.today()
DATE_CN = f"{_today.year} 年 {_today.month} 月 {_today.day} 日"
DATE_SHORT = f"{_today.month:02d}.{_today.day:02d}"
TEMP = D["thermo"]          # 46.68
FRAC = D["frac"]            # 34.3
SEQ = D["seq"]              # 120 个交易日
MA60 = D["ma60"]
RET1Y = D["ret1y"]
ODDS = D["odds"]
UP_M = D["up_mean"]
DN_M = D["dn_mean"]
D20 = D["delta20"]
HI = D["y2026_hi"]
LO = D["y2026_lo"]
FAC = D["factors"]

# ---------------- 文案（每条 ≤150 字，一句话，含关注点 / 多方 / 空方 / 跟踪） ----------------
NEWS = [
    dict(tag="宏观", title="美联储加息 25 个基点，点阵图与市场解读出现分歧",
         body="美联储以 12 比 0 加息 25 个基点至 4.00%—4.25%，点阵图中值隐含明年仍有两次加息，同时承认金融条件已收紧、通胀预期锚定。市场关注紧缩是否接近尾声：多方认为硬着陆风险下降，空方提示核心服务通胀若维持 4% 附近，降息预期将再度后延，后续看 12 月 CPI 与官员表态。"),
    dict(tag="AI 芯片", title="英伟达补交季报，内控缺陷与出口审查风险并存",
         body="英伟达补交 10-Q 季报，披露内控存在重大缺陷但未导致已披露财务数据错报，审计机构未辞任，并重申此前撤回的内控有效性结论；同时提示台湾受管制产品交付审查可能带来重大罚款。多方认为财务数据本身未受影响，空方关注监管与国会立法风险，后续看回购重启与审查进展。"),
    dict(tag="存储", title="美光启动 350 亿美元回购授权，首日股价涨逾 10%",
         body="美光启动 350 亿美元回购授权、规模不足市值 5%，首日股价上涨 10.12%；上季自由现金流 330 亿美元，市场预期一周后可能追加 300—400 亿美元额度。多方认为现金流足以支撑持续回购，空方提示首日涨幅含空头回补成分，后续看追加授权与 HBM 定价。"),
    dict(tag="定制芯片", title="博通上调 AI 收入指引，2028 年目标采用折价假设",
         body="博通 FY26Q4 营收 354 亿美元、同比增长 97%，AI 收入指引由 1150 亿上调至 1250 亿美元，2028 年维持「2300 亿+」，目标按 40 个数据中心站点落地六成折价测算。多方认为指引偏保守、留有上修空间，空方担忧 2028 年算力供给过剩，后续看站点落地与客户资本开支。"),
    dict(tag="网络安全", title="摩根大通称网安与后量子加密预算不设上限",
         body="摩根大通 CFO 转述 CEO 表态，称网络安全与后量子加密迁移「预算实际上不设上限」；F5 称相关设备升级将早于原定 2028 年下半年，SEALSQ 当日上涨 26.79%。多方认为是合规驱动的刚性替换需求，空方认为订单尚未落地、估值先行，后续看思科、飞塔的订单增速。"),
]

# 当日文案外置：data/news.json 存在时优先（每日由流程写入并归档到 data/news_archive/）
_news_file = os.path.join(BASE, "data", "news.json")
if os.path.exists(_news_file):
    NEWS = json.load(open(_news_file, encoding="utf-8"))

for n in NEWS:
    nchar = len(n["body"])
    flag = "  <== 超过 150 字" if nchar > 150 else ""
    print(f"{nchar:3d}  {n['title'][:14]}{flag}")


def spark(w, h, pad=2, color="#0F5F3F", width=2.2, fill=None, dim_from=None):
    """把 SEQ 映射成 SVG path"""
    ts = [p["t"] for p in SEQ]
    lo, hi = min(ts), max(ts)
    rng = max(hi - lo, 1)
    n = len(ts)
    pts = []
    for i, v in enumerate(ts):
        x = pad + i * (w - 2 * pad) / (n - 1)
        y = h - pad - (v - lo) / rng * (h - 2 * pad)
        pts.append((x, y))
    d = " ".join(("M" if i == 0 else "L") + f"{x:.1f},{y:.1f}" for i, (x, y) in enumerate(pts))
    out = f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linejoin="round" stroke-linecap="round"/>'
    if fill:
        area = d + f" L{w-pad:.1f},{h-pad:.1f} L{pad:.1f},{h-pad:.1f} Z"
        out = f'<path d="{area}" fill="{fill}" stroke="none"/>' + out
    return out


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def num(v):
    return f"{v:.1f}"


# =====================================================================
# 版本 A · 纸感极简（墨绿 + 衬线标题 + 横条温度计）
# =====================================================================
def render_a():
    W = 1080
    pad = 76
    cw = W - pad * 2          # 928
    GREEN = "#0F5F3F"
    INK = "#1C1C19"
    GRAY = "#6B6B63"

    y = 64
    s = []
    s.append(f'<svg width="{W}" height="112" viewBox="0 0 {W} 112">'
             f'<rect x="{pad}" y="2" width="44" height="44" fill="{GREEN}"/>'
             f'<text x="{pad+58}" y="31" font-size="17" fill="{GRAY}" letter-spacing="3">每日科技热点</text>'
             f'<text x="{W-pad}" y="31" font-size="17" fill="{GRAY}" text-anchor="end" letter-spacing="2">{DATE_CN} · DAILY BRIEF</text>'
             f'<line x1="{pad}" y1="72" x2="{W-pad}" y2="72" stroke="#DCD9D0" stroke-width="1"/>'
             f'</svg>')

    body = []
    # 标题
    body.append(f'<div style="font-family:Georgia,\'Songti SC\',serif;font-size:66px;line-height:1.18;color:{INK};font-weight:700;letter-spacing:1px;">过去 12 小时，<br>科技圈的五件事</div>')
    body.append(f'<div style="margin-top:18px;font-size:22px;color:{GRAY};line-height:1.7;">不看复杂逻辑，只留：市场在争什么、多空各信什么、下一步看什么。</div>')
    body.append(f'<div style="height:44px"></div>')

    # 新闻
    for i, n in enumerate(NEWS, 1):
        body.append(f'''<div style="display:flex;gap:26px;padding:30px 0;border-top:1px solid #E5E2DA;">
  <div style="flex:0 0 74px;font-family:Georgia,serif;font-size:44px;color:{GREEN};line-height:1;opacity:.55;">{i:02d}</div>
  <div style="flex:1;">
    <div style="font-size:16px;color:{GREEN};letter-spacing:2px;margin-bottom:10px;">{esc(n['tag'])}</div>
    <div style="font-size:31px;font-weight:700;color:{INK};line-height:1.45;margin-bottom:12px;">{esc(n['title'])}</div>
    <div style="font-size:21px;color:#4A4A44;line-height:1.95;text-align:justify;">{esc(n['body'])}</div>
  </div>
</div>''')

    body.append('<div style="border-top:1px solid #E5E2DA"></div>')
    body.append('<div style="height:56px"></div>')

    # 温度计
    sw = 300
    bar_w = cw - sw - 48
    knob = bar_w * TEMP / 100
    body.append(f'''<div style="font-size:16px;color:{GRAY};letter-spacing:3px;margin-bottom:16px;">科技温度计 · 中证 TMT（000998.CSI） · {D['date']} 收盘</div>
<div style="display:flex;align-items:flex-start;gap:48px;">
  <div style="flex:1;">
    <div style="display:flex;align-items:baseline;gap:12px;">
      <div style="font-family:Georgia,serif;font-size:104px;line-height:.9;color:{GREEN};font-weight:700;">{num(TEMP)}</div>
      <div style="font-size:24px;color:{GRAY};">度</div>
      <div style="font-size:19px;color:{GRAY};margin-left:8px;">近三年 {num(FRAC)}% 分位</div>
    </div>
    <div style="margin-top:26px;position:relative;">
      <div style="width:{bar_w}px;height:10px;background:linear-gradient(90deg,#2F5D0C,#7BAE3C 30%,#185FA5 50%,#E24B4A 80%,#8F1F1F);border-radius:5px;"></div>
      <div style="position:absolute;left:{knob:.1f}px;top:-8px;width:4px;height:26px;background:{INK};"></div>
    </div>
    <div style="display:flex;justify-content:space-between;width:{bar_w}px;margin-top:10px;font-size:15px;color:{GRAY};letter-spacing:1px;">
      <span>0 冰点</span><span>50</span><span>100 过热</span>
    </div>
  </div>
  <div style="flex:0 0 {sw}px;">
    <div style="font-size:14px;color:{GRAY};letter-spacing:2px;margin-bottom:8px;">近 120 个交易日</div>
    <svg width="{sw}" height="112" viewBox="0 0 {sw} 112">{spark(sw,112,4,GREEN,2.6,'rgba(15,95,63,.08)')}</svg>
    <div style="display:flex;justify-content:space-between;font-size:13px;color:{GRAY};margin-top:4px;">
      <span>{SEQ[0]['d'][5:]}</span><span>{SEQ[-1]['d'][5:]}</span>
    </div>
    <div style="margin-top:14px;font-size:14px;color:{GRAY};line-height:1.9;">
      2026 区间 {num(LO[1])} 度（{LO[0][5:]}）<br>至 {num(HI[1])} 度（{HI[0][5:]}）
    </div>
  </div>
</div>
<div style="display:flex;margin-top:34px;border-top:1px solid #E5E2DA;border-bottom:1px solid #E5E2DA;">
  <div style="flex:1;padding:16px 0;">
    <div style="font-size:13px;color:{GRAY};letter-spacing:1px;">当前温度</div>
    <div style="font-size:27px;color:{GREEN};margin-top:6px;">{num(TEMP)} <span style="font-size:14px;color:{GRAY};">度</span></div>
  </div>
  <div style="flex:1;padding:16px 0;padding-left:22px;border-left:1px solid #E5E2DA;">
    <div style="font-size:13px;color:{GRAY};letter-spacing:1px;">近三年分位</div>
    <div style="font-size:27px;color:{INK};margin-top:6px;">{num(FRAC)}<span style="font-size:14px;color:{GRAY};">%</span></div>
  </div>
  <div style="flex:1;padding:16px 0;padding-left:22px;border-left:1px solid #E5E2DA;">
    <div style="font-size:13px;color:{GRAY};letter-spacing:1px;">指数近一年</div>
    <div style="font-size:27px;color:#C22B2B;margin-top:6px;">+{RET1Y:.2f}<span style="font-size:14px;color:{GRAY};">%</span></div>
  </div>
  <div style="flex:1;padding:16px 0;padding-left:22px;border-left:1px solid #E5E2DA;">
    <div style="font-size:13px;color:{GRAY};letter-spacing:1px;">隐含赔率 · 60 日</div>
    <div style="font-size:27px;color:{INK};margin-top:6px;">{ODDS:.2f}</div>
  </div>
</div>
<div style="margin-top:22px;font-size:19px;color:#4A4A44;line-height:1.95;">
  20 个交易日前是 {num(TEMP-D20)} 度，现在回到 {num(TEMP)} 度；仍低于近三年中位，属「从冰点回暖、还没到热闹」。分项里涨跌停家数差（{FAC['f_limit']*100:.0f}%）与成交额同比（{FAC['f_amtyoy']*100:.0f}%）偏热，均线偏离（{FAC['f_dev']*100:.0f}%）与估值（{FAC['f_pe']*100:.0f}%）仍偏冷。赔率 = 后 60 日涨组均值 +{UP_M:.1f}% / 跌组均值 {DN_M:.1f}%，属历史频率，不含预测。
</div>''')

    body.append(f'<div style="height:46px"></div><div style="border-top:1px solid #E5E2DA;padding-top:18px;font-size:13px;color:#8F8C82;line-height:1.9;">温度计为中证 TMT（000998.CSI）9 项因子等权：涨跌幅、成交额同比、换手率、涨跌家数、均线偏离、涨跌停家数差、成交额、PE、拥挤度；越高代表交易越活跃，不含预测。数据 iFinD、Wind。仅供研究，不构成投资建议。</div>')

    html = f'''<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body{{margin:0;padding:0;background:#FDFCF8;}}
.page{{width:{W}px;padding:0 {pad}px 76px;box-sizing:border-box;background:#FDFCF8;
  font-family:-apple-system,"PingFang SC","Helvetica Neue",sans-serif;-webkit-font-smoothing:antialiased;}}
</style></head><body><div class="page">
{s[0]}
{''.join(body)}
</div></body></html>'''
    return html


# =====================================================================
# 版本 B · 深色终端（等宽 + 荧光绿 + LED 段条）
# =====================================================================
def render_b():
    W = 1080
    pad = 72
    cw = W - pad * 2
    BG = "#0B0F0D"
    LIME = "#43E39B"
    DIM = "#7C8A82"
    TXT = "#DCE6E0"

    body = []
    body.append(f'''<div style="display:flex;justify-content:space-between;align-items:center;font-family:Menlo,monospace;font-size:15px;color:{DIM};letter-spacing:1.6px;">
  <span><span style="color:{LIME}">■</span> TECH PULSE / DAILY</span><span>2026.12.10 &nbsp;｜&nbsp; NO.001</span></div>''')
    body.append(f'<div style="height:1px;background:#1E2A24;margin:22px 0 40px;"></div>')
    body.append(f'<div style="font-family:-apple-system,PingFang SC,sans-serif;font-size:64px;line-height:1.22;color:#FFFFFF;font-weight:800;letter-spacing:1px;">科技圈，今天<br>有五件事</div>')
    body.append(f'<div style="margin:18px 0 8px;font-family:Menlo,monospace;font-size:17px;color:{LIME};letter-spacing:1px;">// 过去 12 小时 · 只讲人话</div>')
    body.append('<div style="height:46px"></div>')

    for i, n in enumerate(NEWS, 1):
        body.append(f'''<div style="display:flex;gap:24px;padding:28px 0;border-bottom:1px solid #17211C;">
  <div style="flex:0 0 92px;">
    <div style="font-family:Menlo,monospace;font-size:30px;color:{LIME};line-height:1;">{i:02d}</div>
    <div style="font-family:Menlo,monospace;font-size:13px;color:#8FA096;margin-top:12px;letter-spacing:2px;writing-mode:vertical-rl;">{esc(n['tag'])}</div>
  </div>
  <div style="flex:1;">
    <div style="font-size:29px;font-weight:700;color:#fff;line-height:1.5;margin-bottom:12px;">{esc(n['title'])}</div>
    <div style="font-size:20px;color:#A9B6AE;line-height:1.95;text-align:justify;">{esc(n['body'])}</div>
  </div>
</div>''')

    body.append('<div style="height:52px"></div>')

    # 温度：LED 段条
    segs = []
    NSEG = 50
    for k in range(NSEG):
        on = (k + 1) <= TEMP / 100 * NSEG
        col = LIME if on else "#1B2721"
        segs.append(f'<rect x="{k*(cw/NSEG)+1:.1f}" y="0" width="{cw/NSEG-3:.1f}" height="26" fill="{col}"/>')
    body.append(f'''<div style="font-family:Menlo,monospace;font-size:15px;color:{DIM};letter-spacing:2px;">THERMO · 中证 TMT 9 因子 · 12.09 收盘</div>
<div style="display:flex;align-items:baseline;gap:16px;margin:16px 0 22px;">
  <div style="font-family:Menlo,monospace;font-size:96px;color:{LIME};line-height:1;">{num(TEMP)}</div>
  <div style="font-family:Menlo,monospace;font-size:24px;color:{DIM};">/ 100 度</div>
  <div style="font-family:Menlo,monospace;font-size:18px;color:#fff;margin-left:auto;">3Y 分位 {num(FRAC)}%</div>
</div>
<svg width="{cw}" height="26" viewBox="0 0 {cw} 26">{''.join(segs)}</svg>
<div style="display:flex;justify-content:space-between;font-family:Menlo,monospace;font-size:13px;color:{DIM};margin-top:8px;">
  <span>0 冰点</span><span>50</span><span>100 过热</span></div>
<div style="display:flex;margin-top:22px;border-top:1px solid #1E2A24;border-bottom:1px solid #1E2A24;">
  <div style="flex:1;padding:14px 0;"><div style="font-family:Menlo,monospace;font-size:11px;color:{DIM};letter-spacing:1px;">3Y 分位</div><div style="font-family:Menlo,monospace;font-size:26px;color:#fff;margin-top:6px;">{num(FRAC)}<span style="font-size:14px;color:{DIM};">%</span></div></div>
  <div style="flex:1;padding:14px 0;border-left:1px solid #1E2A24;padding-left:18px;"><div style="font-family:Menlo,monospace;font-size:11px;color:{DIM};letter-spacing:1px;">指数 1Y</div><div style="font-family:Menlo,monospace;font-size:26px;color:{LIME};margin-top:6px;">+{RET1Y:.2f}<span style="font-size:14px;color:{DIM};">%</span></div></div>
  <div style="flex:1;padding:14px 0;border-left:1px solid #1E2A24;padding-left:18px;"><div style="font-family:Menlo,monospace;font-size:11px;color:{DIM};letter-spacing:1px;">隐含赔率</div><div style="font-family:Menlo,monospace;font-size:26px;color:#fff;margin-top:6px;">{ODDS:.2f}</div></div>
  <div style="flex:1;padding:14px 0;border-left:1px solid #1E2A24;padding-left:18px;"><div style="font-family:Menlo,monospace;font-size:11px;color:{DIM};letter-spacing:1px;">60D 均</div><div style="font-family:Menlo,monospace;font-size:26px;color:#fff;margin-top:6px;">{num(MA60)}</div></div>
</div>''')

    body.append(f'''<div style="display:flex;gap:36px;margin-top:34px;align-items:flex-end;">
  <div style="flex:1;">
    <svg width="100%" height="130" viewBox="0 0 560 130" preserveAspectRatio="none">{spark(560,130,6,LIME,2.4,'rgba(67,227,155,.10)')}</svg>
    <div style="display:flex;justify-content:space-between;font-family:Menlo,monospace;font-size:13px;color:{DIM};margin-top:4px;">
      <span>{SEQ[0]['d'][5:]}</span><span>{SEQ[-1]['d'][5:]}</span></div>
  </div>
  <div style="flex:0 0 250px;font-family:Menlo,monospace;font-size:15px;color:#A9B6AE;line-height:2.1;">
    20D 前 &nbsp;{num(TEMP-D20)}<br>60D 均 &nbsp;{num(MA60)}<br>26 高 &nbsp;&nbsp;{num(HI[1])}<br>26 低 &nbsp;&nbsp;{num(LO[1])}
  </div>
</div>''')

    body.append(f'<div style="margin-top:30px;font-size:19px;color:#A9B6AE;line-height:1.95;">温度从 10 月底 {num(LO[1])} 度的冰点回到 {num(TEMP)} 度，仍在近三年中位下方——<span style="color:{LIME}">回暖，但谈不上热闹</span>。涨跌停与成交额同比偏热，估值与均线偏离仍偏冷，说明是资金在局部试仓，不是全面进攻。</div>')

    body.append(f'<div style="height:40px"></div><div style="height:1px;background:#1E2A24;margin-bottom:16px;"></div><div style="font-family:Menlo,monospace;font-size:12px;color:#6C7B73;line-height:1.9;">中证 TMT（000998.CSI）9 因子等权；温度=历史分位，不含预测。数据 iFinD / Wind。仅供研究，不构成投资建议。</div>')

    html = f'''<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body{{margin:0;background:{BG};}}
.page{{width:{W}px;padding:56px {pad}px 80px;box-sizing:border-box;background:{BG};
  font-family:-apple-system,"PingFang SC",sans-serif;-webkit-font-smoothing:antialiased;}}
</style></head><body><div class="page">{''.join(body)}</div></body></html>'''
    return html


# =====================================================================
# 版本 C · 卡片仪表盘（浅灰底 + 双色观点高亮 + 半圆仪表）
# =====================================================================
def render_c():
    W = 1080
    pad = 56
    cw = W - pad * 2       # 968
    BLUE = "#1D4ED8"
    DEEP = "#16305C"
    RED = "#C0392B"
    GRN = "#1E8449"
    INK = "#16181D"
    GRAY = "#71757E"

    R1_SIGN = "+" if RET1Y >= 0 else ""
    R1_COL = RED if RET1Y >= 0 else GRN

    def hl(text):
        """把 多方/空方/后续 关键词上色"""
        t = esc(text)
        for kw, col in (("多方认为", RED), ("空方提醒", GRN), ("空方认为", GRN), ("空方提示", GRN),
                        ("空方担忧", GRN), ("多方算过", RED), ("后续看", BLUE),
                        ("后续盯", BLUE), ("后续跟踪", BLUE)):
            t = t.replace(kw, f'<b style="color:{col};font-weight:600;">{kw}</b>')
        return t

    body = []
    # 头部
    body.append(f'''<div style="background:linear-gradient(135deg,#0F2C6B 0%,#1D4ED8 55%,#3B82F6 100%);margin:0 -{pad}px 0;padding:32px {pad}px 34px;color:#fff;">
  <div style="display:flex;justify-content:space-between;font-size:15px;opacity:.88;letter-spacing:1.5px;">
    <span>产业趋势研究小组</span><span>{DATE_CN}</span></div>
  <div style="font-size:54px;font-weight:800;line-height:1.24;margin-top:16px;letter-spacing:.5px;">科技近期要闻 &amp; 科技温度计</div>
</div>''')
    body.append('<div style="height:26px"></div>')

    for i, n in enumerate(NEWS, 1):
        body.append(f'''<div style="background:#fff;border-radius:14px;padding:26px 28px 24px;margin-bottom:16px;box-shadow:0 1px 2px rgba(16,24,40,.05),0 8px 24px -16px rgba(16,24,40,.18);border-left:5px solid {BLUE};">
  <div style="display:flex;align-items:center;gap:12px;margin-bottom:10px;">
    <span style="font-family:Menlo,monospace;font-size:15px;color:{BLUE};font-weight:700;">{i:02d}</span>
    <span style="background:#EEF3FF;color:{BLUE};font-size:13px;padding:3px 10px;border-radius:20px;font-weight:600;">{esc(n['tag'])}</span>
  </div>
  <div style="font-size:27px;font-weight:700;color:{INK};line-height:1.45;margin-bottom:10px;">{esc(n['title'])}</div>
  <div style="font-size:19.5px;color:#41454D;line-height:1.95;text-align:justify;">{hl(n['body'])}</div>
</div>''')

    body.append('<div style="height:10px"></div>')

    # ---------- 温度计卡片（A 版版式，去指数、去因子表述） ----------
    sw = 286
    bar_w = cw - 2 * 28 - sw - 44      # 卡片内左右 padding 28
    knob = bar_w * TEMP / 100
    body.append(f'''<div style="background:#fff;border-radius:14px;padding:26px 28px 24px;box-shadow:0 1px 2px rgba(16,24,40,.05),0 8px 24px -16px rgba(16,24,40,.18);">
  <div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:14px;">
    <div style="font-size:15px;color:{GRAY};letter-spacing:2px;font-weight:600;">科技温度计</div>
    <div style="font-size:13px;color:{GRAY};">{D['date']} 收盘</div>
  </div>
  <div style="display:flex;align-items:flex-start;gap:44px;">
    <div style="flex:1;">
      <div style="display:flex;align-items:baseline;gap:10px;">
        <div style="font-family:Georgia,serif;font-size:98px;line-height:.9;color:{DEEP};font-weight:700;">{num(TEMP)}</div>
        <div style="font-size:22px;color:{GRAY};">度</div>
      </div>
      <div style="margin-top:24px;position:relative;">
        <div style="width:{bar_w}px;height:10px;background:linear-gradient(90deg,#2F5D0C,#7BAE3C 30%,#185FA5 50%,#E24B4A 80%,#8F1F1F);border-radius:5px;"></div>
        <div style="position:absolute;left:{knob:.1f}px;top:-8px;width:4px;height:26px;background:{INK};"></div>
      </div>
      <div style="display:flex;justify-content:space-between;width:{bar_w}px;margin-top:9px;font-size:14px;color:{GRAY};">
        <span>0 冰点</span><span>50</span><span>100 过热</span>
      </div>
    </div>
    <div style="flex:0 0 {sw}px;">
      <div style="font-size:13px;color:{GRAY};letter-spacing:1.5px;margin-bottom:6px;">近 120 个交易日</div>
      <svg width="{sw}" height="104" viewBox="0 0 {sw} 104">{spark(sw,104,4,BLUE,2.6,'rgba(29,78,216,.07)')}</svg>
      <div style="display:flex;justify-content:space-between;font-size:12px;color:{GRAY};margin-top:2px;">
        <span>{SEQ[0]['d'][5:]}</span><span>{SEQ[-1]['d'][5:]}</span>
      </div>
      <div style="margin-top:12px;font-size:13px;color:{GRAY};line-height:1.85;">
        区间 {num(LO[1])} 度（{LO[0][5:]}）<br>至 {num(HI[1])} 度（{HI[0][5:]}）
      </div>
    </div>
  </div>
  <div style="display:flex;margin-top:24px;border-top:1px solid #E7E9EF;border-bottom:1px solid #E7E9EF;">
    <div style="flex:1;padding:13px 0;">
      <div style="font-size:12.5px;color:{GRAY};">当前温度</div>
      <div style="font-size:25px;color:{DEEP};margin-top:5px;">{num(TEMP)} <span style="font-size:13px;color:{GRAY};">度</span></div>
    </div>
    <div style="flex:1;padding:13px 0 13px 20px;border-left:1px solid #E7E9EF;">
      <div style="font-size:12px;color:{GRAY};">中证TMT 近一年涨跌幅</div>
      <div style="font-size:25px;color:{R1_COL};margin-top:5px;">{R1_SIGN}{RET1Y:.2f}<span style="font-size:13px;color:{GRAY};">%</span></div>
    </div>
    <div style="flex:1;padding:13px 0 13px 20px;border-left:1px solid #E7E9EF;">
      <div style="font-size:12.5px;color:{GRAY};">隐含赔率 · 60 日</div>
      <div style="font-size:25px;color:{INK};margin-top:5px;">{ODDS:.2f}</div>
    </div>
  </div>
  <div style="margin-top:18px;font-size:18.5px;color:#41454D;line-height:1.95;">
    20 个交易日前是 {num(TEMP-D20)} 度，现在回到 {num(TEMP)} 度，较前期明显回暖。隐含赔率指温度处于相近水平的历史时段，其后 60 个交易日上涨组平均 +{UP_M:.1f}%、下跌组平均 {DN_M:.1f}%。数据来源 iFinD、Wind。基于历史数据进行测算，不构成投资建议。
  </div>
</div>''')


    html = f'''<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body{{margin:0;background:#EFF1F5;}}
.page{{width:{W}px;padding:0 {pad}px 68px;box-sizing:border-box;background:#EFF1F5;
  font-family:-apple-system,PingFang SC,sans-serif;-webkit-font-smoothing:antialiased;}}
</style></head><body><div class="page">{''.join(body)}</div></body></html>'''
    return html


if __name__ == "__main__":
    for tag, fn in (("A", render_a), ("B", render_b), ("C", render_c)):
        p = os.path.join(OUT, f"v{tag}_科技热点.html")
        open(p, "w", encoding="utf-8").write(fn())
        print("wrote", p)
