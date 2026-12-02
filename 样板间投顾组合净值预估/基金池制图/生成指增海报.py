# -*- coding: utf-8 -*-
"""守正&指增基金观察池 · 周报长图（版式/配色沿用产业趋势海报）

读取 指增raw/week.json + 指增raw/computed.json + 指增raw/size.json 出图。
所有日期、标签、点评数值均由数据推导，不做硬编码。
"""
import json, os, subprocess, tempfile, statistics, importlib.util, pathlib, datetime as dt
from PIL import Image

HERE = pathlib.Path(__file__).parent
_spec = importlib.util.spec_from_file_location("poster", HERE / "生成观察池海报.py")
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)

TITLE = "守正&指增基金观察池"
SUBTITLE_TPL = ("{n} 大子池 ｜ 复权净值口径 ｜ <b>超额 = 子池收益 − 对应指数</b> ｜ "
                "灰底 β 行为基准指数")
# 子池名称/说明以 更-产业趋势&指增基金池.xlsx 为准（经 computed.json 传过来），下列仅为旧版兜底
GROUP_DESC = {"000300.SH": "大盘宽基", "000905.SH": "中盘宽基", "000852.SH": "小盘宽基",
              "932000.CSI": "小微盘", "000510.CSI": "A500宽基", "883418.TI": "微盘量化",
              "701013.TI": "全市场选股"}
GROUP_NAME = {"000300.SH": "沪深300增强", "000905.SH": "中证500增强", "000852.SH": "中证1000增强",
              "932000.CSI": "中证2000增强", "000510.CSI": "中证A500增强", "883418.TI": "微盘股增强",
              "701013.TI": "偏股基金增强"}

EXTRA_CSS = """
.cv small{font-size:15px;font-weight:600;color:#8FA3B6;letter-spacing:0}
td.exv{font-weight:600}
.poster{padding-bottom:36px}
.card.sum{background:#F7FAFD;border-top-color:#12304B}
.hint{margin:7px 34px 0;font-size:9px;color:#9AAFC2;letter-spacing:.1px}
.hint b{color:#5E7488;font-weight:600}
tr.grp td.gb{font-size:9.4px;color:#8FA3B6;text-align:right;padding-right:8px;letter-spacing:0}
"""


def d(x):
    return x if isinstance(x, dt.date) else dt.date.fromisoformat(x)


def fmt(v, nd=2, pct=True):
    if v is None:
        return '<span class="na">—</span>'
    c = "up" if v > 0 else ("dn" if v < 0 else "fl")
    return f'<span class="{c}">{v:+.{nd}f}{"%" if pct else ""}</span>'


def build_cols(w):
    s, e = d(w["week_start"]), d(w["week_end"])
    ms, ys = d(w["mtd_start"]), d(w["y1_start"])
    return [("r", "wk", "上周", f"{s:%m.%d}–{e:%m.%d}"),
            ("ex", "wk", "上周超额", "减基准"),
            ("r", "mtd", "本月以来", f"{ms:%m.%d}–{e:%m.%d}"),
            ("ex", "mtd", "本月超额", "减基准"),
            ("r", "ytd", f"{e.year}YTD", "年初至今"),
            ("ex", "ytd", "YTD超额", "减基准"),
            ("r", "y1", "近1年", f"{ys:%y.%m.%d}起"),
            ("ex", "y1", "近1年超额", "减基准")]


def main():
    w = json.load(open(HERE / "指增raw/week.json"))
    d_ = json.load(open(HERE / "指增raw/computed.json"))
    blocks = d_["blocks"]
    sizes = json.load(open(HERE / "指增raw/size.json"))
    for b in blocks:
        for f in b["funds"]:
            sc = sizes.get(f["code"])
            f["size"] = round(sc / 1e8, 1) if sc else None

    COLS = build_cols(w)

    # ── 覆盖校验：现任经理任职日早于区间起点才展示 ──
    START = {"wk": w["week_start"], "mtd": w["mtd_start"],
             "ytd": w["ytd_start"], "y1": w["y1_start"]}
    masked = 0
    for b in blocks:
        for f in b["funds"]:
            ten = (f.get("tenure") or "")[:10]
            for k, s in START.items():
                if ten and ten > s:
                    if f["r"].get(k) is not None:
                        masked += 1
                    f["r"][k] = None
                    f["ex"][k] = None

    rows_html, cards, tot, tot_win = [], [], 0, 0
    for gi, b in enumerate(blocks, 1):
        bench = b["bench"]
        gname = b.get("name") or GROUP_NAME.get(bench["code"], bench["name"])
        gdesc = b.get("desc") or GROUP_DESC.get(bench["code"], "")
        bfs = sorted([f for f in b["funds"] if f["ex"]["wk"] is not None],
                     key=lambda x: -x["ex"]["wk"])
        rest = [f for f in b["funds"] if f["ex"]["wk"] is None]
        n = len(b["funds"])
        win = sum(1 for f in b["funds"] if (f["ex"]["wk"] or 0) > 0)
        exs = [f["ex"]["wk"] for f in b["funds"] if f["ex"]["wk"] is not None]
        eq = sum(exs) / len(exs) if exs else None
        tot += n
        tot_win += win

        cards.append({"code": bench["code"], "name": gname,
                      "n": n, "win": win, "eq": eq})

        rows_html.append(
            f'<tr class="grp"><td class="gn" colspan="4"><em>{gi:02d}</em>{gname}'
            f'<span class="gd">{bench["name"]} · {bench["code"]}'
            f'{" · " + gdesc if gdesc else ""}</span></td>'
            f'<td class="gb" colspan="4">{n} 只 ｜ 基准 {fmt(bench["r"]["wk"])}</td>'
            f'<td class="n gval" colspan="4">超额等权 {fmt(eq)}</td></tr>')
        rows_html.append('<tr class="cols">' +
                         ''.join(f'<td class="{"cl" if i < 4 else "cr"}">{lab}</td>'
                                 for i, lab in enumerate(["基金 / 指数", "基金经理", "任职日", "规模(亿)"] +
                                                         [c[2] for c in COLS])) + '</tr>')
        for f in bfs + rest:
            cells = "".join(
                f'<td class="n{" exv" if kind == "ex" else ""}">{fmt(f[kind].get(key))}</td>'
                for kind, key, *_ in COLS)
            rows_html.append(
                f'<tr><td class="nm">{f["name"]}<span class="cd">{f["code"]}</span></td>'
                f'<td class="pm">{f["pm"] or "—"}</td>'
                f'<td class="pm">{f["tenure"] or "—"}</td>'
                f'<td class="n" style="color:#7D92A6;font-size:10.6px">'
                f'{f["size"] if f["size"] is not None else "—"}</td>{cells}</tr>')
        cells = "".join(f'<td class="n">{"—" if kind == "ex" else fmt(bench["r"].get(key))}</td>'
                        for kind, key, *_ in COLS)
        rows_html.append(
            f'<tr class="idx"><td class="nm"><span class="beta">β</span>{bench["name"]}'
            f'<span class="cd">{bench["code"]}</span></td><td class="pm"></td>'
            f'<td class="pm"></td><td class="pm"></td>{cells}</tr>')

    # ── 顶部六格 ──
    zz = d_["zzqz"]["wk"]
    ranked = sorted(cards, key=lambda c: (-(c["win"] / c["n"]), -(c["eq"] or -99)))
    pool_wr = tot_win / tot * 100
    cw = "up" if pool_wr > 50 else ("dn" if pool_wr < 50 else "fl")
    cardhtml = (f'<div class="card sum"><div class="cl">中证全指 · 上周</div>'
                f'<div class="cv">{fmt(zz)}</div>'
                f'<div class="cs">000985.CSI ｜ 全市场 β</div></div>'
                f'<div class="card sum"><div class="cl">全池增强超额胜率</div>'
                f'<div class="cv"><span class="{cw}">{pool_wr:.1f}%</span></div>'
                f'<div class="cs">{tot} 只中 {tot_win} 只跑赢</div></div>')
    for c in ranked[:4]:
        r = c["win"] / c["n"]
        cc = "up" if r > 0.5 else ("dn" if r < 0.5 else "fl")
        cardhtml += (f'<div class="card"><div class="cl">{c["name"]}</div>'
                     f'<div class="cv"><span class="{cc}">{r*100:.1f}%</span></div>'
                     f'<div class="cs">{c["win"]}/{c["n"]} 只跑赢 · 等权 {fmt(c["eq"])}</div></div>')

    # ── 点评（两条，全部由数据生成）──
    best = max(cards, key=lambda x: x["eq"] if x["eq"] is not None else -99)
    worst = min(cards, key=lambda x: x["eq"] if x["eq"] is not None else 99)
    all_ex = [f["ex"]["wk"] for b in blocks for f in b["funds"] if f["ex"]["wk"] is not None]
    pool_eq = sum(all_ex) / len(all_ex)
    pool_med = statistics.median(all_ex)
    med_txt = f"{pool_med:+.2f}" if abs(pool_med) >= 0.005 else "0.00"
    n1 = (f"<b>全池等权超额 {fmt(pool_eq, 2, False)}pp、中位 {med_txt}pp。</b>"
          f"{best['name']} 最强 {fmt(best['eq'])}，{worst['name']} 最弱 {fmt(worst['eq'])}。")

    bycode = {b["bench"]["code"]: b for b in blocks}
    card_by = {c["code"]: c for c in cards}

    def rr(c):
        return bycode[c]["bench"]["r"]["wk"]

    small = [c for c in ("932000.CSI", "883418.TI") if c in bycode]
    sn = sum(card_by[c]["n"] for c in small)
    sw = sum(card_by[c]["win"] for c in small)
    ratio = sw / sn if sn else 0
    if sw == 0:
        mid = f"中证2000 与微盘合计 {sn} 只全部跑输"
    elif sw == sn:
        mid = f"中证2000 与微盘合计 {sn} 只全部跑赢"
    elif ratio < 0.3:
        mid = f"中证2000 与微盘合计 {sn} 只仅 {sw} 只跑赢"
    elif ratio < 0.5:
        mid = f"中证2000 与微盘合计 {sn} 只中 {sw} 只跑赢"
    else:
        mid = f"中证2000 与微盘合计 {sn} 只中 {sw} 只跑赢，小盘增强未失守"
    lead = "小盘 β 反噬超额" if ratio < 0.5 else "小盘 β 未拖累超额"
    desc = ("指增普遍跟不上涨幅，" if ratio < 0.5 else "") + mid
    tail = (f"沪深300 {card_by['000300.SH']['win']}/{card_by['000300.SH']['n']}、"
            f"中证500 {card_by['000905.SH']['win']}/{card_by['000905.SH']['n']} 跑赢。")
    n2 = (f"<b>{lead}。</b>上周中证2000 {fmt(rr('932000.CSI'))}、"
          f"中证1000 {fmt(rr('000852.SH'))}、微盘 {fmt(rr('883418.TI'))}，{desc}；{tail}")

    html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<style>{base.CSS}{EXTRA_CSS}</style></head>
<body><div class="poster">
<div class="mast">
  <div class="kick"><i></i>WEEKLY · 指增观察池</div>
  <h1>{TITLE.replace("&", "&amp;")}<span>{w["span"]}</span></h1>
  <div class="sub">{SUBTITLE_TPL.format(n=len(blocks))}</div>
  <div class="stamp">数据截止<strong>{w["asof"]}</strong></div>
</div>
<div class="cards">{cardhtml}</div>
<div class="hint">前两格 = 全市场 β 与全池超额胜率；<b>后四格 = 超额胜率最高的四个子池（降序）</b>，胜率 = 上周跑赢对应基准的只数占比</div>
<div class="note"><ul><li>{n1}</li><li>{n2}</li></ul></div>
<div class="sec"><h2>子池明细 ｜ 组内按上周超额降序</h2>
  <div class="lg"><s></s>灰底 β = 基准指数 ｜ 超额 = 子池收益 − 基准 ｜ 「—」= 任职不足</div></div>
<table>
<thead><tr><th style="width:252px">基金 / 指数</th><th style="width:82px">基金经理</th>
<th style="width:82px">任职日</th><th style="width:52px">规模(亿)</th>
{"".join(f'<th><span class="h1">{c[2]}</span><span class="h2">{c[3]}</span></th>' for c in COLS)}</tr></thead>
<tbody>{"".join(rows_html)}</tbody></table>
</div></body></html>"""

    out = str(HERE.parent / f'指增基金观察池_{w["file_tag"]}')
    open(out + ".html", "w").write(html)
    png_raw = out + "_raw.png"
    prof = tempfile.mkdtemp()
    subprocess.run(["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                    "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                    f"--user-data-dir={prof}", "--force-device-scale-factor=2",
                    "--window-size=1080,8200", f"--screenshot={png_raw}",
                    "file://" + out + ".html"], capture_output=True)
    im = Image.open(png_raw)
    wpx, hpx = im.size
    px = im.convert("RGB").load()
    bg = px[5, hpx - 5]
    last = 0
    for y in range(hpx - 1, -1, -1):
        if px[wpx // 2, y] != bg:
            last = y
            break
    im.crop((0, 0, wpx, last + 1)).save(out + ".png")
    os.remove(png_raw)
    print("saved:", out + ".png", im.size, "masked:", masked)
    print("cards:", [(c["name"], f'{c["win"]}/{c["n"]}', round(c["eq"], 2)) for c in cards])
    print("pool_wr=%.1f%% eq=%+.2f" % (pool_wr, pool_eq))
    return out + ".png"


if __name__ == "__main__":
    main()
