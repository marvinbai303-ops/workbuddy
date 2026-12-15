#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""科技温度计近三年走势（单文件 HTML，纯 SVG，无外部依赖）

左轴：科技温度计（0–100 度）。走势线按温度分档着色：
      ≥80 度 → 渐变红（100 度最深），≤30 度 → 渐变绿（0 度最深），中间蓝色
右轴：中证TMT 近一年涨幅（250 交易日滚动）
右轴外侧：高温区 / 低温区各自对应的近一年涨幅区间标尺
"""
import csv
import math
import os
import statistics
from datetime import date

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, "data", "thermometer.csv")
OUT_DIR = os.path.join(BASE, "out")
OUT = os.path.join(OUT_DIR, "科技温度计_近三年走势.html")

YEARS = 3
W, H = 1310, 672
ML, MR, MT, MB = 78, 86, 126, 66
PW, PH = W - ML - MR, H - MT - MB

C_TEMP = "#185FA5"     # 30–80 度
C_IDX = "#2F2F2B"   # 中性炭色，与红/蓝/绿三色均拉开
C_HOT_D = "#8F1F1F"    # 100 度
C_HOT_L = "#E24B4A"    # 80 度
C_COLD_L = "#7BAE3C"   # 30 度
C_COLD_D = "#2F5D0C"   # 0 度
C_HOT = C_HOT_L
C_COLD = C_COLD_L
C_GRID = "#E8E6E0"
C_TXT = "#3D3D3A"
C_TXT2 = "#8A8880"
UP_RED = "#C22B2B"     # 涨
DOWN_GREEN = "#1E8449"  # 跌


def pct_color(v):
    """红涨绿跌：正红、负绿、零中性"""
    if v is None:
        return C_TXT
    if v > 0:
        return UP_RED
    if v < 0:
        return DOWN_GREEN
    return C_TXT

HOT_TH, COLD_TH = 80.0, 30.0
HORIZON = 60                      # 卡片展示的持有期
HORIZONS = (20, 60, 120, 250)     # 对比用
ODDS_BAND = 0.05


def load():
    rows = []
    with open(SRC, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["thermo"] and r["close"]:
                rows.append((r["date"], float(r["thermo"]), float(r["close"])))
    rows.sort()
    return rows


def ticks_within(lo, hi, target=6):
    span = hi - lo
    if span <= 0:
        return [lo]
    mag = 10 ** math.floor(math.log10(span / target))
    step = mag * 10
    for m in (1, 2, 2.5, 5, 10):
        if 3 <= span / (m * mag) <= 8:
            step = m * mag
            break
    v = math.ceil(lo / step) * step
    out = []
    while v <= hi + step * 1e-6:
        out.append(round(v, 6))
        v += step
    return out


def odds(rows, cur, horizon=HORIZON, band=ODDS_BAND):
    n = len(rows)
    sel = []
    for i in range(n):
        if abs(rows[i][1] - cur) <= band and i + horizon < n:
            sel.append((rows[i + horizon][2] / rows[i][2] - 1) * 100)
    if not sel:
        return None
    up = [x for x in sel if x > 0]
    dn = [x for x in sel if x < 0]
    return {
        "n": len(sel),
        "win": len(up) / len(sel),
        "up": statistics.mean(up) if up else 0.0,
        "dn": statistics.mean(dn) if dn else 0.0,
        "odds": (statistics.mean(up) / abs(statistics.mean(dn))) if (up and dn) else float("nan"),
        "med": statistics.median(sel),
    }


def main():
    all_rows = load()
    end = all_rows[-1]
    y_0, m0, d0 = map(int, end[0].split("-"))
    start_iso = date(y_0 - YEARS, m0, d0).isoformat()

    r1 = {}
    for i in range(250, len(all_rows)):
        r1[all_rows[i][0]] = (all_rows[i][2] / all_rows[i - 250][2] - 1) * 100

    rows = [r for r in all_rows if r[0] >= start_iso and r[0] in r1]
    n = len(rows)
    temps = [r[1] * 100 for r in rows]
    rets = [r1[r[0]] for r in rows]
    cur = temps[-1]

    def X(i):
        return ML + (PW * i / (n - 1) if n > 1 else 0)

    def YT(v):
        return MT + PH * (1 - v / 100.0)

    lo, hi = min(rets), max(rets)
    pad = (hi - lo) * 0.04 or 1
    rlo, rhi = lo - pad, hi + pad
    ticks_r = ticks_within(rlo, rhi, 6)

    def YR(v):
        return MT + PH * (1 - (v - rlo) / (rhi - rlo))

    # ---- 走势线按温区分段着色 ----
    def zone(v):
        if v >= HOT_TH:
            return "hot"
        if v <= COLD_TH:
            return "cold"
        return "mid"

    STROKE = {"hot": "url(#hotLine)", "cold": "url(#coldLine)", "mid": C_TEMP}
    runs = []
    cz, st = zone(temps[0]), 0
    for i in range(1, n):
        z = zone(temps[i])
        if z != cz:
            runs.append((cz, st, i))
            cz, st = z, i
    runs.append((cz, st, n - 1))

    seg_paths = []
    for z, a, b in runs:
        if b <= a:
            continue
        d = " ".join(("M" if k == a else "L") + "%.1f,%.1f" % (X(k), YT(temps[k])) for k in range(a, b + 1))
        seg_paths.append('<path d="%s" fill="none" stroke="%s" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>' % (d, STROKE[z]))
    path_t = "".join(seg_paths)

    path_r = " ".join(("M" if i == 0 else "L") + "%.1f,%.1f" % (X(i), YR(v)) for i, v in enumerate(rets))

    y80, y100 = YT(HOT_TH), YT(100)
    y30, y0 = YT(COLD_TH), YT(0)
    thresh = (
        '<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="%s" stroke-width="0.5" stroke-dasharray="3 5" stroke-opacity="0.28"/>' % (ML, y80, W - MR, y80, C_HOT) +
        '<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="%s" stroke-width="0.5" stroke-dasharray="3 5" stroke-opacity="0.28"/>' % (ML, y30, W - MR, y30, C_COLD)
    )

    grid, lab_l = [], []
    for t in (0, 20, 40, 60, 80, 100):
        y = YT(t)
        grid.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="%s" stroke-width="0.5"/>' % (ML, y, W - MR, y, C_GRID))
        lab_l.append('<text x="%d" y="%.1f" text-anchor="end" dominant-baseline="central" font-size="12" fill="%s">%d</text>' % (ML - 12, y, C_TXT2, t))

    lab_r = []
    for t in ticks_r:
        lab_r.append('<text x="%d" y="%.1f" text-anchor="start" dominant-baseline="central" font-size="12" fill="%s">%+.0f%%</text>'
                     % (W - MR + 10, YR(t), C_TXT2, t))

    seen, lab_x, last_x = set(), [], -1e9
    for i, r in enumerate(rows):
        q = r[0][:4] + "Q" + str((int(r[0][5:7]) - 1) // 3 + 1)
        if q not in seen and X(i) - last_x >= 62:
            seen.add(q)
            last_x = X(i)
            lab_x.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="%s" stroke-width="0.5"/>' % (X(i), MT, X(i), MT + PH, C_GRID))
            lab_x.append('<text x="%.1f" y="%d" text-anchor="middle" font-size="11" fill="%s">%s</text>' % (X(i), MT + PH + 22, C_TXT2, r[0][:7]))

    yt, yr = YT(cur), YR(rets[-1])
    ann = (
        '<circle cx="%.1f" cy="%.1f" r="4" fill="%s"/>' % (X(n - 1), yt, C_TEMP) +
        '<circle cx="%.1f" cy="%.1f" r="4" fill="%s"/>' % (X(n - 1), yr, C_IDX) +
        '<text x="%.1f" y="%.1f" text-anchor="end" font-size="13.5" font-weight="700" fill="%s" paint-order="stroke" stroke="#FFFFFF" stroke-width="3" stroke-linejoin="round">%.2f 度</text>' % (X(n - 1) - 9, yt - 12, C_TEMP, cur) +
        '<text x="%.1f" y="%.1f" text-anchor="end" font-size="13.5" font-weight="700" fill="%s" paint-order="stroke" stroke="#FFFFFF" stroke-width="3" stroke-linejoin="round">%+.2f%%</text>' % (X(n - 1) - 9, yr + 20, pct_color(rets[-1]), rets[-1])
    )

    o = odds(all_rows, end[1])
    pct3 = sum(1 for v in temps if v <= cur) / n * 100

    legend = (
        '<line x1="%d" y1="74" x2="%d" y2="74" stroke="%s" stroke-width="2"/>' % (ML, ML + 26, C_TEMP) +
        '<text x="%d" y="78" font-size="12" fill="%s">科技温度计（度）</text>' % (ML + 34, C_TXT) +
        '<line x1="%d" y1="74" x2="%d" y2="74" stroke="%s" stroke-width="1.5"/>' % (ML + 190, ML + 216, C_IDX) +
        '<text x="%d" y="78" font-size="12" fill="%s">中证TMT 近一年涨幅（右轴）</text>' % (ML + 224, C_TXT)
    )

    svg = f'''<svg viewBox="0 0 {W} {H}" width="100%" xmlns="http://www.w3.org/2000/svg" font-family="-apple-system,'PingFang SC','Helvetica Neue',sans-serif">
<defs>
<linearGradient id="hotLine" gradientUnits="userSpaceOnUse" x1="0" y1="{y100:.1f}" x2="0" y2="{y80:.1f}">
<stop offset="0" stop-color="{C_HOT_D}"/>
<stop offset="1" stop-color="{C_HOT_L}"/>
</linearGradient>
<linearGradient id="coldLine" gradientUnits="userSpaceOnUse" x1="0" y1="{y30:.1f}" x2="0" y2="{y0:.1f}">
<stop offset="0" stop-color="{C_COLD_L}"/>
<stop offset="1" stop-color="{C_COLD_D}"/>
</linearGradient>
<linearGradient id="hotLg" x1="0" y1="0" x2="1" y2="0">
<stop offset="0" stop-color="{C_HOT_D}"/>
<stop offset="1" stop-color="{C_HOT_L}"/>
</linearGradient>
<linearGradient id="coldLg" x1="0" y1="0" x2="1" y2="0">
<stop offset="0" stop-color="{C_COLD_L}"/>
<stop offset="1" stop-color="{C_COLD_D}"/>
</linearGradient>
</defs>
<rect width="{W}" height="{H}" fill="#FFFFFF"/>
<text x="{ML}" y="42" font-size="19" font-weight="500" fill="{C_TXT}">科技温度计近三年走势</text>
{legend}
{thresh}
{''.join(grid)}
{''.join(lab_x)}
<path d="{path_r}" fill="none" stroke="{C_IDX}" stroke-width="1.5" stroke-opacity="0.9"/>
{path_t}
{''.join(lab_l)}
{''.join(lab_r)}
<line x1="{ML}" y1="{MT}" x2="{ML}" y2="{MT+PH}" stroke="#C9C7BF" stroke-width="0.5"/>
<line x1="{W-MR}" y1="{MT}" x2="{W-MR}" y2="{MT+PH}" stroke="#C9C7BF" stroke-width="0.5"/>
<line x1="{ML}" y1="{MT+PH}" x2="{W-MR}" y2="{MT+PH}" stroke="#C9C7BF" stroke-width="0.5"/>
{ann}
</svg>'''

    cards = [
        ("科技温度计 · " + rows[-1][0], "%.2f 度" % cur, None, C_TEMP),
        ("近三年分位", "%.1f%%" % pct3, "在 %d 个交易日中的位置" % n, C_TXT),
        ("指数近一年涨幅", "%+.2f%%" % rets[-1], "中证TMT %.2f 点" % rows[-1][2], pct_color(rets[-1])),
        ("当前温度隐含赔率 · %d日" % HORIZON, "%.2f" % o["odds"],
         "后 %d 日 均涨 %+.2f%% / 均跌 %.2f%%" % (HORIZON, o["up"], o["dn"]), C_TXT),
    ]
    card_html = "".join(
        f'<div class="c{" hero" if i == 0 else ""}"><div class="k">{k}</div><div class="v" style="color:{c}">{v}</div>'
        + (f'<div class="s">{s}</div>' if s else '') + '</div>'
        for i, (k, v, s, c) in enumerate(cards))

    note_html = (
        "1. 科技温度计是基于量价、交易拥挤度和估值等维度数据编制。量价指标包括涨跌幅、换手率、均线的偏离幅度、涨停跌停家数差；"
        "交易拥挤度为指数占全市场成交比。温度计计算方法为各子指标等权，温度越高，表示当前指数相较于历史交易活跃度越高<br>"
        "2. 隐含赔率=后%d个交易日上涨组平均涨幅/下跌组平均幅度，该指标属于历史频率描述，不含预测意义。<br>"
        "3. 数据：iFinD、Wind"
    ) % HORIZON

    html = f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>科技温度计近三年走势</title>
<style>
*{{box-sizing:border-box}}
body{{margin:0;padding:28px;background:#FAFAF7;color:{C_TXT};font-family:-apple-system,'PingFang SC','Helvetica Neue',sans-serif}}
.wrap{{max-width:1330px;margin:0 auto;background:#fff;border:1px solid #E8E6E0;border-radius:12px;padding:20px 22px 14px}}
.cards{{display:flex;gap:12px;margin:0 0 8px;flex-wrap:wrap}}
.c{{flex:1;min-width:158px;background:#FAFAF7;border:1px solid #EDEBE5;border-radius:8px;padding:11px 13px}}
.c.hero{{background:#F2F7FD;border-color:#C7DBF0}}
.k{{font-size:12px;color:{C_TXT2};margin-bottom:5px}}
.v{{font-size:20px;font-weight:500;font-variant-numeric:tabular-nums}}
.c.hero .v{{font-size:36px;font-weight:700;letter-spacing:-0.5px;line-height:1.15}}
.s{{font-size:11px;color:{C_TXT2};margin-top:4px}}
.note{{margin:8px 0 0;padding-top:10px;border-top:1px solid #EDEBE5;font-size:11.5px;line-height:1.75;color:{C_TXT2}}}
</style></head>
<body><div class="wrap">
<div class="cards">{card_html}</div>
{svg}
<div class="note">{note_html}</div>
</div></body></html>'''

    os.makedirs(OUT_DIR, exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(html)
    note_txt = "\n".join(line.strip() for line in note_html.replace("<br>", "\n").split("\n") if line.strip())
    with open(os.path.join(OUT_DIR, "图表脚注_文案.md"), "w", encoding="utf-8") as f:
        f.write("# 科技温度计近三年走势 · 脚注文案\n\n> 与图表底部小字一致，改脚本后自动同步。\n\n" + note_txt + "\n")
    print("已生成:", OUT)
    print("区间 %s ~ %s, %d 日, 温区分段 %d 段" % (rows[0][0], rows[-1][0], n, len(runs)))
    print("高温 %d 日 / 低温 %d 日" % (sum(1 for t in temps if t >= HOT_TH), sum(1 for t in temps if t <= COLD_TH)))
    print("温度 %.2f 度 | 近三年分位 %.1f%% | 近一年涨幅 %+.2f%% | 赔率 %.2f" % (cur, pct3, rets[-1], o["odds"]))


if __name__ == "__main__":
    main()
