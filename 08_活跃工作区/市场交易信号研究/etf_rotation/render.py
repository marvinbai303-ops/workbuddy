#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成研究报告 HTML（单文件、纯 SVG、无外部依赖）。"""
import json
import os

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "out")

BG, INK, MUT, LINE = "#FAFAF7", "#3D3D3A", "#8A8880", "#E8E6E0"
BLUE, RED, GRAY, LGRAY, PURPLE, TEAL = "#185FA5", "#D85A30", "#8A8880", "#C3C1B8", "#6F5C93", "#2F7E6E"


def fmt_pct(x, d=1):
    return ("%." + str(d) + "f%%") % (x * 100)


def series_path(vals, x0, x1, y0, y1, vmin, vmax):
    n = len(vals)
    if n < 2:
        return ""
    dx = (x1 - x0) / (n - 1)
    pts = []
    for i, v in enumerate(vals):
        yy = y1 - (v - vmin) / (vmax - vmin) * (y1 - y0)
        pts.append("%.1f,%.1f" % (x0 + i * dx, yy))
    return "M" + " L".join(pts)


def line_chart(d, W=1200, H=520):
    s = d["curves"]["series"]
    dates = d["curves"]["dates"]
    m = {"left": 72, "right": 1118, "top": 122, "bottom": 470}
    order = [("最热5只（月度）", "hot_M_k5", RED, 2.2, ""),
             ("最冷5只（月度）", "cold_M_k5", BLUE, 2.2, ""),
             ("等权持有 28 只", "ew28", GRAY, 1.6, ""),
             ("20 日动量 top5（对照）", "mom20_M_k5", PURPLE, 1.4, "5,4"),
             ("沪深300", "沪深300", LGRAY, 1.4, "4,3")]
    allv = []
    for _, k, _, _, _ in order:
        if k in s:
            allv += s[k]
    vmin, vmax = min(allv) * 0.96, max(allv) * 1.04
    out = ['<svg viewBox="0 0 %d %d" width="100%%" xmlns="http://www.w3.org/2000/svg" '
           'font-family="-apple-system,\'PingFang SC\',\'Helvetica Neue\',sans-serif">' % (W, H),
           '<rect width="%d" height="%d" fill="#FFFFFF"/>' % (W, H),
           '<text x="72" y="38" font-size="19" font-weight="500" fill="%s">'
           '温度计轮动 vs 基准：净值曲线（起点 = 1）</text>' % INK,
           '<text x="72" y="62" font-size="13" fill="%s">%s ~ %s　·　%d 个交易日　·　单边成本 5bp　·　t 日收盘出信号、t+1 收盘成交</text>'
           % (MUT, dates[0], dates[-1], len(dates))]
    # 图例
    lx = 72
    for lab, k, col, wd, dash in order:
        if k not in s:
            continue
        out.append('<line x1="%d" y1="86" x2="%d" y2="86" stroke="%s" stroke-width="%.1f"%s/>'
                   % (lx, lx + 26, col, wd, ' stroke-dasharray="%s"' % dash if dash else ""))
        out.append('<text x="%d" y="90" font-size="13" fill="%s">%s</text>' % (lx + 32, INK, lab))
        lx += 32 + len(lab) * 13 + 24
    # 网格
    for i in range(6):
        v = vmin + (vmax - vmin) * i / 5
        y = m["bottom"] - (m["bottom"] - m["top"]) * i / 5
        out.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="%s" stroke-width="0.5"/>'
                   % (m["left"], y, m["right"], y, LINE))
        out.append('<text x="%d" y="%.1f" text-anchor="end" dominant-baseline="central" '
                   'font-size="12" fill="%s">%.2f</text>' % (m["left"] - 8, y, MUT, v))
    # 年份刻度
    seen = set()
    for i, dt in enumerate(dates):
        y = int(dt[:4])
        if y not in seen and dt[5:7] == "01":
            seen.add(y)
            x = m["left"] + i / (len(dates) - 1) * (m["right"] - m["left"])
            out.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="%s" stroke-width="0.5"/>'
                       % (x, m["top"], x, m["bottom"], LINE))
            out.append('<text x="%.1f" y="%d" text-anchor="middle" font-size="11" fill="%s">%d</text>'
                       % (x, m["bottom"] + 22, MUT, y))
    for lab, k, col, wd, dash in order:
        if k not in s:
            continue
        p = series_path(s[k], m["left"], m["right"], m["top"], m["bottom"], vmin, vmax)
        out.append('<path d="%s" fill="none" stroke="%s" stroke-width="%.1f"%s/>'
                   % (p, col, wd, ' stroke-dasharray="%s"' % dash if dash else ""))
    # 末值标注（按 y 排序后做最小间距去重叠）
    ends = sorted([(s[k][-1], lab, col) for lab, k, col, _, _ in order if k in s])
    ys = []
    for v, lab, col in ends:
        ys.append(m["bottom"] - (v - vmin) / (vmax - vmin) * (m["bottom"] - m["top"]))
    for i in range(1, len(ys)):
        if ys[i] - ys[i - 1] < 15:
            ys[i] = ys[i - 1] + 15
    for (v, lab, col), y in zip(ends, ys):
        out.append('<text x="%d" y="%.1f" font-size="12" font-weight="500" fill="%s">%.2f</text>'
                   % (m["right"] + 6, y, col, v))
    out.append("</svg>")
    return "".join(out)


def yearly_chart(d, W=1200, H=360):
    yrs = sorted(d["yearly"]["ew28"])
    keys = [("等权 28 只", "ew28", GRAY), ("最冷 5 只", "cold_M_k5", BLUE),
            ("最热 5 只", "hot_M_k5", RED)]
    vals = [[d["yearly"][k].get(y, 0) for y in yrs] for _, k, _ in keys]
    vmin = min(min(v) for v in vals)
    vmax = max(max(v) for v in vals)
    pad = (vmax - vmin) * 0.12
    vmin, vmax = vmin - pad, vmax + pad
    left, right, top, bottom = 76, 1118, 96, 300
    out = ['<svg viewBox="0 0 %d %d" width="100%%" xmlns="http://www.w3.org/2000/svg" '
           'font-family="-apple-system,\'PingFang SC\',\'Helvetica Neue\',sans-serif">' % (W, H),
           '<rect width="%d" height="%d" fill="#FFFFFF"/>' % (W, H),
           '<text x="72" y="38" font-size="17" font-weight="500" fill="%s">逐年收益：2022 年失手，超额集中在 2024-2026</text>' % INK]
    lx = 72
    for lab, _, col in keys:
        out.append('<rect x="%d" y="56" width="12" height="12" fill="%s" rx="2"/>' % (lx, col))
        out.append('<text x="%d" y="67" font-size="12" fill="%s">%s</text>' % (lx + 18, INK, lab))
        lx += 24 + len(lab) * 13
    zero = bottom - (0 - vmin) / (vmax - vmin) * (bottom - top)
    out.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="%s" stroke-width="0.8"/>'
               % (left, zero, right, zero, "#C9C7BF"))
    gw = (right - left) / len(yrs)
    bw = gw * 0.2
    for gi, y in enumerate(yrs):
        gx = left + gi * gw + gw * 0.5
        for bi, (lab, k, col) in enumerate(keys):
            v = d["yearly"][k].get(y, 0)
            h = abs(v) / (vmax - vmin) * (bottom - top)
            x = gx - bw * 1.6 + bi * bw * 1.05
            y0 = zero - h if v >= 0 else zero
            out.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s" rx="1.5"/>'
                       % (x, y0, bw, max(h, 0.7), col))
            out.append('<text x="%.1f" y="%.1f" text-anchor="middle" font-size="10" fill="%s">%+.0f</text>'
                       % (x + bw / 2, y0 - 5 if v >= 0 else y0 + h + 12, col, v * 100))
        out.append('<text x="%.1f" y="%d" text-anchor="middle" font-size="12" fill="%s">%s</text>'
                   % (gx, bottom + 24, MUT, y))
    out.append('<text x="72" y="%d" font-size="11" fill="%s">单位 %%；按自然年复利，2022 年自 1 月 20 日起算</text>'
               % (H - 18, MUT))
    out.append("</svg>")
    return "".join(out)


def bucket_chart(d, W=1200, H=340):
    hs = [("5 日", "h5", "#BBD0E4"), ("20 日", "h20", "#6E9BC5"), ("60 日", "h60", "#185FA5")]
    labs = ["Q1 最冷", "Q2", "Q3", "Q4", "Q5 最热"]
    data = {hk: [d["s3"][hk]["buckets"][q]["mean_bp"] for q in d["s3"][hk]["buckets"]]
            for _, hk, _ in hs}
    allv = [v for k in data for v in data[k]]
    lo, hi = min(allv + [0]), max(allv + [0])
    step = 50 if (hi - lo) > 120 else 25
    vmin = (int(lo) // step - 1) * step
    vmax = (int(hi) // step + 1) * step
    left, right, top, bottom = 76, 1118, 92, 268
    out = ['<svg viewBox="0 0 %d %d" width="100%%" xmlns="http://www.w3.org/2000/svg" '
           'font-family="-apple-system,\'PingFang SC\',\'Helvetica Neue\',sans-serif">' % (W, H),
           '<rect width="%d" height="%d" fill="#FFFFFF"/>' % (W, H),
           '<text x="72" y="36" font-size="17" font-weight="500" fill="%s">'
           '按温度五分组的未来超额收益（相对当日全池均值，bp）</text>' % INK,
           '<text x="72" y="58" font-size="12" fill="%s">'
           'Q1 = 当日温度最低的 1/5，Q5 = 最高。若"低买高卖"成立，Q1 应为正、Q5 应为负。</text>' % MUT]
    lx = 72
    for lab, _, col in hs:
        out.append('<rect x="%d" y="70" width="12" height="12" fill="%s" rx="2"/>' % (lx, col))
        out.append('<text x="%d" y="81" font-size="12" fill="%s">%s</text>' % (lx + 18, INK, lab))
        lx += 24 + len(lab) * 13
    # 刻度
    v = vmin
    while v <= vmax + 1e-9:
        y = bottom - (v - vmin) / (vmax - vmin) * (bottom - top)
        out.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="%s" stroke-width="0.5"/>'
                   % (left, y, right, y, LINE))
        out.append('<text x="%d" y="%.1f" text-anchor="end" dominant-baseline="central" '
                   'font-size="11" fill="%s">%+.0f</text>' % (left - 8, y, MUT, v))
        v += step
    zero = bottom - (0 - vmin) / (vmax - vmin) * (bottom - top)
    out.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="%s" stroke-width="0.8"/>'
               % (left, zero, right, zero, "#C9C7BF"))
    gw = (right - left) / 5
    bw = gw * 0.18
    for qi, lab in enumerate(labs):
        gx = left + qi * gw + gw * 0.5
        for bi, (hl, hk, col) in enumerate(hs):
            v = data[hk][qi]
            h = abs(v) / (vmax - vmin) * (bottom - top)
            x = gx - bw * 1.6 + bi * bw * 1.05
            y0 = zero - h if v >= 0 else zero
            out.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s" rx="1.5"/>'
                       % (x, y0, bw, max(h, 0.7), col))
            if hl == "20 日" and h > 20:
                out.append('<text x="%.1f" y="%.1f" text-anchor="middle" '
                           'dominant-baseline="central" font-size="9.5" fill="#FFFFFF">%+.0f</text>'
                           % (x + bw / 2, y0 + 10 if v >= 0 else zero + h - 10, v))
            elif hl == "20 日":
                out.append('<text x="%.1f" y="%.1f" text-anchor="middle" font-size="9.5" '
                           'fill="%s">%+.0f</text>'
                           % (x + bw / 2, y0 - 6 if v >= 0 else zero + h + 12, col, v))
        out.append('<text x="%.1f" y="%d" text-anchor="middle" font-size="12" fill="%s">%s</text>'
                   % (gx, bottom + 24, MUT, lab))
    out.append("</svg>")
    return "".join(out)


def table_rotation(d):
    rows = []
    lab = {"M": "月频", "W": "周频"}
    for freq in ("M", "W"):
        for k in (3, 5, 8):
            c = d["rotation"]["%s_k%d_cold" % (freq, k)]
            h = d["rotation"]["%s_k%d_hot" % (freq, k)]
            rows.append(
                "<tr><td>%s · 前 %d 只</td><td class='num' style='color:%s'>%s</td>"
                "<td class='num'>%.2f</td><td class='num'>%s</td>"
                "<td class='num' style='color:%s'>%s</td><td class='num'>%.2f</td></tr>"
                % (lab[freq], k, BLUE, fmt_pct(c["cagr"]), c["sharpe"], fmt_pct(c["mdd"]),
                   RED, fmt_pct(h["cagr"]), h["sharpe"]))
    return ("<table><thead><tr><th>组合</th><th class='num'>最冷 CAGR</th><th class='num'>夏普</th>"
            "<th class='num'>最大回撤</th><th class='num'>最热 CAGR</th><th class='num'>夏普</th>"
            "</tr></thead><tbody>" + "".join(rows) + "</tbody></table>")


def table_single(d):
    order = [("温度计", "thermo"), ("① 30 日动量分位", "f_ret"), ("② 30 日成交额环比", "f_amtyoy"),
             ("③ 30 日均成交额", "f_amt"), ("④ 偏离年线", "f_dev"), ("⑤ 池内成交额占比", "f_crowd"),
             ("对照：20 日动量", "mom20"), ("对照：60 日动量", "mom60"), ("对照：120 日动量", "mom120")]
    rows = []
    for lab, k in order:
        c = d["single_factor"]["%s_cold" % k]
        h = d["single_factor"]["%s_hot" % k]
        rows.append("<tr><td>%s</td><td class='num'>%s</td><td class='num'>%.2f</td>"
                    "<td class='num' style='color:%s'>%s</td><td class='num'>%.2f</td>"
                    "<td class='num'>%s</td></tr>"
                    % (lab, fmt_pct(c["cagr"]), c["sharpe"], RED, fmt_pct(h["cagr"]),
                       h["sharpe"], fmt_pct(h["mdd"])))
    return ("<table><thead><tr><th>单因子（月频 top5）</th><th class='num'>最冷组 CAGR</th>"
            "<th class='num'>夏普</th><th class='num'>最热组 CAGR</th><th class='num'>夏普</th>"
            "<th class='num'>最热组回撤</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table>")


def table_cost(d):
    rows = []
    for bp in ("0.0000", "0.0005", "0.0010", "0.0020", "0.0030"):
        c = d["cost_sens"]["cold@" + bp]
        h = d["cost_sens"]["hot@" + bp]
        rows.append("<tr><td>单边 %.0f bp</td><td class='num'>%s</td><td class='num'>%s</td>"
                    "<td class='num'>%s</td><td class='num'>%s</td></tr>"
                    % (float(bp) * 1e4, fmt_pct(c["cagr"]), fmt_pct(h["cagr"]),
                       "%.1f" % c["turnover_yr"], "%.1f" % h["turnover_yr"]))
    return ("<table><thead><tr><th>交易成本</th><th class='num'>最冷5只 CAGR</th>"
            "<th class='num'>最热5只 CAGR</th><th class='num'>最冷年换手</th>"
            "<th class='num'>最热年换手</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table>")


def table_latest(d):
    import csv
    rows = list(csv.DictReader(open(os.path.join(OUT, "thermo_long.csv"), encoding="utf-8")))
    last = d["latest"]["date"]
    cur = [r for r in rows if r["date"] == last and r["thermo"] != ""]
    cur.sort(key=lambda r: float(r["thermo"]))
    html = []
    for i, r in enumerate(cur):
        v = float(r["thermo"])
        w = v * 100
        col = BLUE if v < 0.34 else (RED if v > 0.66 else "#B08A3E")
        html.append(
            "<tr><td class='rk'>%d</td><td>%s</td><td class='code'>%s</td>"
            "<td class='bar'><span style='width:%.1f%%;background:%s'></span></td>"
            "<td class='num' style='color:%s'>%.3f</td>"
            "<td class='num'>%.2f</td><td class='num'>%.2f</td><td class='num'>%.2f</td>"
            "<td class='num'>%.2f</td><td class='num'>%.2f</td></tr>"
            % (i + 1, r["name"], r["code"], w, col, col, v,
               float(r["f_ret"]), float(r["f_amtyoy"]), float(r["f_amt"]),
               float(r["f_dev"]), float(r["f_crowd"])))
    return ("<table class='dense'><thead><tr><th>#</th><th>板块</th><th>代码</th><th>温度</th>"
            "<th class='num'>温度计</th><th class='num'>动量分位</th><th class='num'>额环比分位</th>"
            "<th class='num'>额分位</th><th class='num'>偏离年线分位</th><th class='num'>拥挤度分位</th>"
            "</tr></thead><tbody>" + "".join(html) + "</tbody></table>")


def table_sub(d):
    p1 = d["subperiod"]["P1_选池窗口外_2022-01~2023-11"]
    p2 = d["subperiod"]["P2_选池窗口内_2023-12~2026-11"]
    full = {"ew28": d["ew28"]["cagr"], "cold_M_k5": d["rotation"]["M_k5_cold"]["cagr"],
            "hot_M_k5": d["rotation"]["M_k5_hot"]["cagr"],
            "沪深300": d["bench"]["沪深300"]["cagr"], "中证全指": d["bench"]["中证全指"]["cagr"]}
    rows = []
    for lab, k in [("等权持有 28 只", "ew28"), ("最冷 5 只", "cold_M_k5"),
                   ("最热 5 只", "hot_M_k5"), ("沪深300", "沪深300"), ("中证全指", "中证全指")]:
        a, b, c = p1.get(k), p2.get(k), full.get(k)
        rows.append("<tr><td>%s</td><td class='num'>%s</td><td class='num'>%s</td>"
                    "<td class='num'>%s</td></tr>"
                    % (lab, fmt_pct(a) if a is not None else "-",
                       fmt_pct(b) if b is not None else "-", fmt_pct(c) if c is not None else "-"))
    return ("<table><thead><tr><th>年化收益</th><th class='num'>窗口外<br>2022-01~2023-11"
            "</th><th class='num'>窗口内<br>2023-12~2026-11</th><th class='num'>全期<br>2022-01~2026-11"
            "</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table>")


def table_timing(d):
    keys = ["entry0.15_exit0.70", "entry0.20_exit0.75", "entry0.25_exit0.80",
            "entry0.30_exit0.70", "entry0.35_exit0.65"]
    rows = []
    for k in keys:
        t = d["timing_sets"][k]
        p = d["timing_pooled"][k]
        e, x = k.replace("entry", "").split("_exit")
        rows.append("<tr><td>温度 &lt; %s 买 / &gt; %s 卖</td><td class='num'>%s</td>"
                    "<td class='num'>%d / 28</td><td class='num'>%.0f%%</td>"
                    "<td class='num'>%s</td><td class='num'>%s</td>"
                    "<td class='num'>%s</td><td class='num'>%.2f</td></tr>"
                    % (e, x, fmt_pct(t["mean_cagr"]), t["beat"], t["mean_exposure"] * 100,
                       fmt_pct(p["cagr"]), fmt_pct(p["vol"]), fmt_pct(p["mdd"]), p["sharpe"]))
    return ("<table><thead><tr><th>阈值</th><th class='num'>单只平均 CAGR<br>（买入持有 %s）</th>"
            "<th class='num'>跑赢只数</th><th class='num'>平均仓位</th>"
            "<th class='num'>组合 CAGR</th><th class='num'>组合波动</th>"
            "<th class='num'>组合回撤</th><th class='num'>组合夏普</th></tr></thead><tbody>"
            % fmt_pct(d["timing_sets"]["entry0.20_exit0.75"]["mean_bh"])
            + "".join(rows) + "</tbody></table>")


def table_pool(d):
    pt = d["pool_timing"]
    rows = []
    for cut in ("0.40", "0.45", "0.50"):
        q = pt["cut" + cut]
        rows.append("<tr><td>平均温度 &lt; %s 才持仓</td><td class='num'>%.0f%%</td>"
                    "<td class='num'>%s</td><td class='num'>%.2f</td><td class='num'>%s</td>"
                    "<td class='num'>%s</td><td class='num'>%.2f</td><td class='num'>%s</td></tr>"
                    % (cut, q["exposure"] * 100, fmt_pct(q["cagr"]), q["sharpe"],
                       fmt_pct(q["mdd"]), fmt_pct(q["base_cagr"]), q["base_sharpe"],
                       fmt_pct(q["base_mdd"])))
    return ("<table><thead><tr><th>规则</th><th class='num'>平均仓位</th>"
            "<th class='num'>策略 CAGR</th><th class='num'>夏普</th><th class='num'>最大回撤</th>"
            "<th class='num'>同仓位等权<br>CAGR</th><th class='num'>夏普</th>"
            "<th class='num'>最大回撤</th></tr></thead><tbody>" + "".join(rows)
            + "</tbody></table>")


def main():
    d = json.load(open(os.path.join(OUT, "study.json"), encoding="utf-8"))
    r = d["rotation"]
    ew, cold, hot = d["ew28"], r["M_k5_cold"], r["M_k5_hot"]
    mc = d["mc_random5"]
    hs = d["bench"].get("沪深300", {})

    cards = [
        ("最冷 5 只（低买）", fmt_pct(cold["cagr"]), "CAGR，夏普 %.2f" % cold["sharpe"], BLUE),
        ("等权 28 只", fmt_pct(ew["cagr"]), "CAGR，夏普 %.2f" % ew["sharpe"], INK),
        ("最热 5 只（高卖反向）", fmt_pct(hot["cagr"]), "CAGR，夏普 %.2f" % hot["sharpe"], RED),
        ("沪深300 同期", fmt_pct(hs.get("cagr", 0)), "CAGR，夏普 %.2f" % hs.get("sharpe", 0), LGRAY),
    ]
    card_html = "".join(
        "<div class='c'><div class='k'>%s</div><div class='v' style='color:%s'>%s</div>"
        "<div class='s'>%s</div></div>" % (k, c, v, s) for k, v, s, c in cards)

    html = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>温度计低买高卖轮动效果研究</title>
<style>
*{box-sizing:border-box}
body{margin:0;padding:28px;background:%(BG)s;color:%(INK)s;
font-family:-apple-system,'PingFang SC','Helvetica Neue',sans-serif;line-height:1.65}
.wrap{max-width:1280px;margin:0 auto;background:#fff;border:1px solid %(LINE)s;
border-radius:12px;padding:26px 28px 18px}
h1{font-size:23px;font-weight:600;margin:0 0 6px;letter-spacing:.2px}
.sub{font-size:13px;color:%(MUT)s;margin:0 0 20px}
h2{font-size:16px;font-weight:600;margin:34px 0 12px;padding-top:16px;border-top:1px solid %(LINE)s}
h2:first-of-type{border-top:none;padding-top:0;margin-top:24px}
.cards{display:flex;gap:14px;margin:0 0 8px;flex-wrap:wrap}
.c{flex:1;min-width:170px;background:%(BG)s;border:1px solid #EDEBE5;border-radius:8px;padding:13px 15px}
.k{font-size:12px;color:%(MUT)s;margin-bottom:5px}
.v{font-size:23px;font-weight:500;font-variant-numeric:tabular-nums;letter-spacing:-.3px}
.s{font-size:11.5px;color:%(MUT)s;margin-top:4px}
.verdict{background:#FBF7F2;border-left:3px solid %(RED)s;border-radius:0 8px 8px 0;
padding:14px 18px;margin:16px 0 4px;font-size:14px}
.verdict b{font-weight:600}
ul{margin:8px 0 0;padding-left:22px;font-size:14px}
li{margin:6px 0}
table{width:100%%;border-collapse:collapse;font-size:13px;margin:10px 0 6px}
th{text-align:left;font-weight:500;color:%(MUT)s;font-size:12px;padding:8px 10px;
border-bottom:1px solid %(LINE)s;white-space:nowrap}
td{padding:7px 10px;border-bottom:1px solid #F2F0EA}
tbody tr:hover{background:%(BG)s}
.num{text-align:right;font-variant-numeric:tabular-nums}
.code{color:%(MUT)s;font-size:12px}
.rk{color:%(MUT)s;font-size:12px;width:28px}
table.dense td{font-size:12.5px}
td.bar{width:120px;padding-right:14px}
td.bar span{display:block;height:7px;border-radius:3px;opacity:.85}
.note{margin:24px 0 0;padding-top:14px;border-top:1px solid %(LINE)s;font-size:12px;
line-height:1.9;color:%(MUT)s}
.tag{display:inline-block;font-size:11px;padding:1px 7px;border-radius:9px;
background:#F1EFE8;color:%(MUT)s;margin-left:6px;vertical-align:1px}
.warn{background:#FFF8F3;border:1px solid #F3DFD2;border-radius:8px;padding:12px 16px;
font-size:13px;margin:12px 0}
</style></head>
<body><div class="wrap">
<h1>温度计「低买高卖」做 ETF 轮动：效果检验</h1>
<p class="sub">标的：ETF 轮动池首页 F 列 28 个行业/主题指数　·　数据：工作簿「行业指数行情 / 行业指数成交额」2020-01-02~2026-11-30
（1,674 个交易日）　·　可回测区间 %(START)s~%(END)s（1,176 日）<span class="tag">温度计为量价 5 因子降级版</span></p>

<div class="cards">%(CARDS)s</div>

<div class="verdict">
<b>结论：这套温度计没有「低买高卖」的择时价值；它是一支动量/拥挤度表，不是估值表。</b><br>
买最冷 5 只：年化 <b>%(COLD)s</b>，比等权持有全池低 <b>%(SPREAD1)s</b>；
400 次「随机抽 5 只、月度换仓」模拟中落在第 <b>%(COLDPCT)s</b> 百分位——不是运气差，是方向错。
买最热 5 只：年化 <b>%(HOT)s</b>，高于等权 <b>%(SPREAD2)s</b>，落在随机分布第 <b>%(HOTPCT)s</b> 百分位，
但超额几乎全部来自 2023-12 之后（见第三节），恰好与「池子按 2023-12~2026-12 规模与相关性筛选」的窗口重叠，
<b>不能直接当成可交易的能力</b>。
</div>

<h2>一、净值曲线</h2>
%(CHART1)s

<h2>二、逐年拆解：2022 年失手，2024-2026 才是超额主来源</h2>
%(CHART2)s
<p style="font-size:13.5px;margin:10px 0 0">最热组 2022 年单年 %(HOT2022)s（等权 %(EW2022)s）——那一年是典型的动量崩盘：
4 月、10 月两次反转，前期强势方向被无差别抛售，高波动标的放大回撤。此后 2024、2025、2026 连续大幅跑赢，
2025 年单年 %(HOT2025)s。最冷组没有一年显著跑赢，2026 年更是 %(COLD2026)s。</p>

<h2>三、分区间检验：冷组的劣势稳定，热组的优势不稳定</h2>
%(T_SUB)s
<p style="font-size:13.5px;margin:10px 0 0">
把样本按「选池窗口」切开：这 28 只是用 <b>2023-12-04~2026-12-03</b> 的相关性与 2026-12 的 ETF 规模筛出来的，
所以 2023-11 之前属于窗口外。<br>
<b>冷组：</b>窗口外年化 %(P1COLD)s、比等权低 %(P1COLDSP)s；窗口内年化 %(P2COLD)s、比等权低 %(P2COLDSP)s。
两个区间都输，方向一致——<b>「买冷」无效这个结论是稳的</b>。<br>
<b>热组：</b>窗口外年化 %(P1HOT)s，只比等权高 %(P1HOTSP)s，几乎等于没有；窗口内年化 %(P2HOT)s、高出 %(P2HOTSP)s。
超额高度集中在窗口内，这正是选池偏差最可能起作用的地方（池子里活到 2026 年、且做大了的方向，本身就是这段时间的赢家）。
所以「买热有效」这句话，本报告只能给到<b>「样本内成立、样本外未验证」</b>。
</p>

<h2>四、横截面轮动：不同频率、不同持仓数都指向同一方向</h2>
%(T_ROT)s
<p style="font-size:13px;color:%(MUT)s;margin:6px 0 0">
月频优于周频（换手更低、信号更稳）；持仓越集中，冷热两端的差异越大。
12 组配置没有一组例外：最冷组 6 组全部为负（%(COLDRANGE)s），最热组 6 组全部为正（%(HOTRANGE)s）。
持仓也没有锁死在单一板块：59 次月末调仓里，28 只标的全部至少进过一次「最冷 5 只」，
频率最高的是中证煤炭（37%% 的月份），所以「买冷跑输」不是「押注了医药消费」造成的单一板块解释。</p>

<h2>五、分组前瞻收益：只有最热一端有正超额</h2>
%(CHART3)s
<p style="font-size:13.5px;margin:10px 0 0">
20 日横截面 IC 均值 %(IC20)s（t = %(IC20T)s），符号为正——温度越高、未来收益越高，
与「低买」相反。但单调性很差：Q2 反而最差、Q3 在 60 日窗口反而最好，
说明这个信号真正有效的部分只是「极端热端」，不是一条线性因子。
60 日 IC 掉到 %(IC60)s，热度对两个月以上的预测力基本消失。</p>

<h2>六、归因：温度计 ≈ 30 日动量的马甲，组合起来没有增量</h2>
%(T_SINGLE)s
<p style="font-size:13.5px;margin:10px 0 0">
把 5 个分项拆开单独用，方向全部一致：热的一端赢、冷的一端输。贡献最大的是
「30 日动量分位」（最热组 %(FRET)s）；温度计作为 5 项等权平均拿到 %(THOT)s，
和纯 20 日动量 top5 的 %(M20)s 几乎一样，但月度名单平均只有 %(OVERLAP)s 重合——
换句话说，<b>换了选股方式，没换到新信息</b>。
温度排序与 20 日动量排序的截面相关均值 %(CORR20)s、与 60 日动量 %(CORR60)s，
本质上是同一类「近期强势 + 资金关注」暴露。</p>

<h2>七、时序阈值版「低买高卖」：只是把仓位降下来</h2>
<p style="font-size:13.5px;margin:6px 0 10px">
对 28 只逐一执行阈值策略、再把 28 条策略等权拼成一个组合。5 组参数的组合夏普落在
<b>%(SHRANGE)s</b> 之间，没有一组超过等权持有的 %(EWSH)s。参数从「0.15 买 / 0.70 卖」挪到
「0.20 买 / 0.75 卖」，夏普就从 %(BESTSH)s 掉到 %(WORSTSH)s——这不像是择时能力，更像是仓位水平的副产品：
平均仓位 %(EXPO)s，收益、波动、回撤同步缩小。跑赢买入持有的标的数在 %(BEATRANGE)s / 28 之间摇摆，
没有一组稳定过半。</p>
%(T_TIMING)s
<p style="font-size:13px;color:%(MUT)s;margin:8px 0 0">
换句话说，时序版的「低买高卖」只能改变你承担多少风险，不能改变风险的价格。
对照等权持有（%(EWCAGR)s / %(EWVOL)s / %(EWMDD)s / 夏普 %(EWSH)s），
最好的一组把波动压到 %(BESTVOL)s、回撤压到 %(BESTMDD)s，代价是收益也压到 %(BESTCAGR)s。</p>

<h2>八、全池平均温度的择时：把仓位集中在了坏时段</h2>
<p style="font-size:13.5px;margin:6px 0 10px">
横截面之外还有第三种「低买高卖」：不看单只，看整个主题板块<b>整体</b>冷不冷，冷就加仓、热就撤。
把 28 只温度等权平均当日均温度（区间均值 %(AGGMEAN)s，范围 %(AGGRANGE)s），
只在均值低于阈值时持有等权组合：
</p>
%(T_POOL)s
<p style="font-size:13.5px;margin:10px 0 0">
三个阈值结论一致，而且是负的。阈值 0.40 时平均仓位 29%%，年化 %(PC40)s、夏普 %(PS40)s、回撤 %(PM40)s；
同样 29%% 仓位的等权持有是 %(BC40)s、夏普 %(BS40)s、回撤 %(BM40)s——<b>收益更差、回撤更大</b>。
放宽到 0.50，仓位 56%%，年化 %(PC50)s，同仓位等权 %(BC50)s，差距反而拉大。
原因和横截面同源：温度低恰恰对应「这个方向正在下跌」，而不是「即将反弹」。
用平均温度择时，等于系统性地在下跌段满仓、上涨段空仓。</p>

<h2>九、成本敏感性</h2>
%(T_COST)s
<p style="font-size:13px;color:%(MUT)s;margin:6px 0 0">
月频轮动的年换手约 13 倍（单边），最热组即使按单边 30bp 计仍有 %(HOT30)s，
成本不是结论的边界条件；最冷组在任何成本下都为负。</p>

<h2>十、当下读数（%(LAST)s）</h2>
%(T_LAST)s
<p style="font-size:13px;color:%(MUT)s;margin:8px 0 0">
按本报告的检验结果，这张表的正确用法不是「买最上面 5 只」，而是把它当成
<b>拥挤度/趋势强度排序</b>读：上端是资金正在涌入、量价同步走强的方向，下端是被资金抛弃的方向。
若要顺着信号做，方向应当是「买上端、不买下端」，且必须接受 2022 年式的动量崩盘。</p>

<h2>十一、方法与局限</h2>
<div class="warn">
<b>① 温度计是 5 因子降级版。</b>工作簿内只有收盘价与成交额，原模板 9 项里缺 4 项：
换手率、成份股上涨家数、成份股涨跌停家数、指数 PE。缺的这 4 项里，<b>PE 是唯一带估值含义的</b>，
也就是说本报告检验的是「量价冷热」，<b>没有检验「估值便宜」这一维度</b>。
若补齐 PE，温度计的语义会偏向「便宜/贵」，结论存在改写的可能，这是本报告最大的未完成项。
</div>
<p style="font-size:13px;margin:12px 0 0">
公式口径与 industry_thermometer/thermo.py 逐项对齐：30 行滚动均值、Excel PERCENTRANK.INC
（count(window&lt;x)/(n-1)，窗口 [t-249, t]）、偏离 MA250 用点数而非百分比。
numpy 实现已用模板的纯 Python 函数在 400 点随机序列上校验，最大误差 0（分位）、3.2e-14（均值）。
拥挤度的分母从「万得全A 成交额」降级为「池内 28 只成交额合计」，只改变横截面相对位置，不改变单调方向。<br>
执行：t 日收盘算信号，t+1 收盘成交；两次调仓之间权重自然漂移，不隐含每日再平衡；成本按单边 bp 从调仓日净值扣除。<br>
<b>② 池子本身有选择偏差，而且它正好落在「热组超额」上。</b>这 28 只是 2026-12 按 ETF 规模与相关性
从 130 只里筛出来的，天然是「事后活下来且做大」的方向。证据一：等权持有这 28 只年化 %(EWCAGR)s，
同期中证全指 %(ZZQZ)s、沪深300 %(HS300)s，池子本身就跑赢宽基 5~6pp。证据二更关键：
把样本按 2023-12 切开，最热组相对等权的超额在窗口外只有 %(P1HOTSP)s、窗口内是 %(P2HOTSP)s。
超额与选池窗口同源，所以本报告不把「买热」当作可用结论。<br>
<b>③ 样本长度。</b>可回测 4.85 年，含 2022 年熊市、2024 年 2 月与 9 月两次极端反转、
2025 年单边上涨。动量类信号在 5 年样本上的结论不足以外推，尤其 2022 年式的崩盘只出现过一次。<br>
<b>④ 未做的事。</b>没有补 PE/换手率；没有做行业中性；没有测试「温度变化率」而只用水平值；
没有考虑 ETF 实际跟踪误差与折溢价（用指数代替 ETF）。
</p>

<div class="note">
数据来源：ETF轮动池_相关性优化版_20261203(3).xlsx（工作簿内「行业指数行情」「行业指数成交额」「宽基指数行情」三张表）。
计算脚本：etf_rotation/pool_thermo.py（温度计）、etf_rotation/study.py（回测）、etf_rotation/render.py（本页）。<br>
本页所有数字可由上述脚本重跑复现；结论止于「该区间该池子的状态描述」，不含预测含义，不构成投资建议。
</div>
</div></body></html>""" % {
        "BG": BG, "INK": INK, "MUT": MUT, "LINE": LINE, "RED": RED, "BLUE": BLUE,
        "START": d["window"][0], "END": d["window"][1],
        "CARDS": card_html,
        "COLD": fmt_pct(cold["cagr"]), "HOT": fmt_pct(hot["cagr"]),
        "SPREAD1": fmt_pct(abs(cold["cagr"] - ew["cagr"])),
        "SPREAD2": fmt_pct(hot["cagr"] - ew["cagr"]),
        "MCRANGE": "%s ~ %s" % (fmt_pct(mc["p05"]), fmt_pct(mc["p95"])),
        "COLDPCT": "%.1f%%" % (mc["cold_pct"] * 100),
        "HOTPCT": "%.1f%%" % (mc["hot_pct"] * 100),
        "CHART1": line_chart(d),
        "CHART2": yearly_chart(d),
        "CHART3": bucket_chart(d),
        "T_ROT": table_rotation(d),
        "T_SINGLE": table_single(d),
        "T_COST": table_cost(d),
        "T_POOL": table_pool(d),
        "AGGMEAN": "%.3f" % d["pool_timing"]["agg_mean"],
        "AGGRANGE": "%.3f ~ %.3f" % (d["pool_timing"]["agg_min"], d["pool_timing"]["agg_max"]),
        "PC40": fmt_pct(d["pool_timing"]["cut0.40"]["cagr"]),
        "PS40": "%.2f" % d["pool_timing"]["cut0.40"]["sharpe"],
        "PM40": fmt_pct(d["pool_timing"]["cut0.40"]["mdd"]),
        "BC40": fmt_pct(d["pool_timing"]["cut0.40"]["base_cagr"]),
        "BS40": "%.2f" % d["pool_timing"]["cut0.40"]["base_sharpe"],
        "BM40": fmt_pct(d["pool_timing"]["cut0.40"]["base_mdd"]),
        "PC50": fmt_pct(d["pool_timing"]["cut0.50"]["cagr"]),
        "BC50": fmt_pct(d["pool_timing"]["cut0.50"]["base_cagr"]),
        "T_SUB": table_sub(d),
        "COLDRANGE": "%s ~ %s" % (
            fmt_pct(min(d["rotation"]["%s_k%d_cold" % (f, k)]["cagr"]
                        for f in ("M", "W") for k in (3, 5, 8))),
            fmt_pct(max(d["rotation"]["%s_k%d_cold" % (f, k)]["cagr"]
                        for f in ("M", "W") for k in (3, 5, 8)))),
        "HOTRANGE": "%s ~ %s" % (
            fmt_pct(min(d["rotation"]["%s_k%d_hot" % (f, k)]["cagr"]
                        for f in ("M", "W") for k in (3, 5, 8))),
            fmt_pct(max(d["rotation"]["%s_k%d_hot" % (f, k)]["cagr"]
                        for f in ("M", "W") for k in (3, 5, 8)))),
        "P1COLD": fmt_pct(d["subperiod"]["P1_选池窗口外_2022-01~2023-11"]["cold_M_k5"]),
        "P1COLDSP": fmt_pct(abs(d["subperiod"]["P1_选池窗口外_2022-01~2023-11"]["cold_M_k5"]
                                - d["subperiod"]["P1_选池窗口外_2022-01~2023-11"]["ew28"])),
        "P2COLD": fmt_pct(d["subperiod"]["P2_选池窗口内_2023-12~2026-11"]["cold_M_k5"]),
        "P2COLDSP": fmt_pct(abs(d["subperiod"]["P2_选池窗口内_2023-12~2026-11"]["cold_M_k5"]
                                - d["subperiod"]["P2_选池窗口内_2023-12~2026-11"]["ew28"])),
        "P1HOT": fmt_pct(d["subperiod"]["P1_选池窗口外_2022-01~2023-11"]["hot_M_k5"]),
        "P1HOTSP": fmt_pct(d["subperiod"]["P1_选池窗口外_2022-01~2023-11"]["hot_M_k5"]
                           - d["subperiod"]["P1_选池窗口外_2022-01~2023-11"]["ew28"]),
        "P2HOT": fmt_pct(d["subperiod"]["P2_选池窗口内_2023-12~2026-11"]["hot_M_k5"]),
        "P2HOTSP": fmt_pct(d["subperiod"]["P2_选池窗口内_2023-12~2026-11"]["hot_M_k5"]
                           - d["subperiod"]["P2_选池窗口内_2023-12~2026-11"]["ew28"]),
        "HOT2025": fmt_pct(d["yearly"]["hot_M_k5"]["2025"]),
        "T_LAST": table_latest(d),
        "IC20": "%.4f" % d["s3"]["h20"]["ic"]["mean"],
        "IC20T": "%.2f" % d["s3"]["h20"]["ic"]["t"],
        "IC60": "%.4f" % d["s3"]["h60"]["ic"]["mean"],
        "FRET": fmt_pct(d["single_factor"]["f_ret_hot"]["cagr"]),
        "THOT": fmt_pct(d["single_factor"]["thermo_hot"]["cagr"]),
        "M20": fmt_pct(d["single_factor"]["mom20_hot"]["cagr"]),
        "OVERLAP": "%.0f%%" % (d["overlap_thermo_mom20_hot5"]["mean"] * 100),
        "CORR20": "%.2f" % d["rank_corr_with_momentum"]["mom20"]["mean"],
        "CORR60": "%.2f" % d["rank_corr_with_momentum"]["mom60"]["mean"],
        "T_TIMING": table_timing(d),
        "SHRANGE": "%.2f ~ %.2f" % (
            min(v["sharpe"] for v in d["timing_pooled"].values()),
            max(v["sharpe"] for v in d["timing_pooled"].values())),
        "BESTSH": "%.2f" % max(v["sharpe"] for v in d["timing_pooled"].values()),
        "WORSTSH": "%.2f" % d["timing_pooled"]["entry0.20_exit0.75"]["sharpe"],
        "BEATRANGE": "%d~%d" % (min(v["beat"] for v in d["timing_sets"].values()),
                                max(v["beat"] for v in d["timing_sets"].values())),
        "BESTVOL": fmt_pct(d["timing_pooled"]["entry0.15_exit0.70"]["vol"]),
        "BESTMDD": fmt_pct(d["timing_pooled"]["entry0.15_exit0.70"]["mdd"]),
        "BESTCAGR": fmt_pct(d["timing_pooled"]["entry0.15_exit0.70"]["cagr"]),
        "EWCAGR": fmt_pct(ew["cagr"]), "EWVOL": fmt_pct(ew["vol"]),
        "EWMDD": fmt_pct(ew["mdd"]), "EWSH": "%.2f" % ew["sharpe"],
        "EXPO": "%.0f%%" % (d["timing_sets"]["entry0.20_exit0.75"]["mean_exposure"] * 100),
        "HOT30": fmt_pct(d["cost_sens"]["hot@0.0030"]["cagr"]),
        "LAST": d["latest"]["date"],
        "HOT2022": fmt_pct(d["yearly"]["hot_M_k5"]["2022"]),
        "EW2022": fmt_pct(d["yearly"]["ew28"]["2022"]),
        "COLD2026": fmt_pct(d["yearly"]["cold_M_k5"]["2026"]),
        "ZZQZ": fmt_pct(d["bench"]["中证全指"]["cagr"]),
        "HS300": fmt_pct(d["bench"]["沪深300"]["cagr"]),
    }

    p = os.path.join(OUT, "温度计轮动效果研究.html")
    with open(p, "w", encoding="utf-8") as f:
        f.write(html)
    print("写出", p, "%.1f KB" % (os.path.getsize(p) / 1024))


if __name__ == "__main__":
    main()
