#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把「推特科技大V观点日报」Markdown 渲染成带排版的单文件 HTML。

用法：
    python3 render_report.py <report.md> [out.html]

仅依赖标准库。约定输入遵循 twitter-kol-daily 技能的「输出格式」：
  - 首行 `# 标题 | YYYY-MM-DD（可选后缀）`
  - 标题后可有 > 开头的说明块
  - `覆盖时间/追踪范围/覆盖状态/活跃度说明/数据说明：` 开头的元信息行
  - `##` 章节、`###` 卡片、`|` 表格、`-` 列表、`[原话]` 等置信度标签
输出为与 md 同名的 .html（可指定 out）。
"""
import datetime as _dt
import html
import re
import sys

CONF = {
    "原话": "t1",
    "原话·转引": "t2",
    "转述": "t3",
    "未核实": "t4",
}
FORM_RE = re.compile(r"^(原创|引用|转推|串帖续帖|串帖|回复|原创（[^）]+）|引用（[^）]+）)$")
META_RE = re.compile(r"^(覆盖时间|追踪范围|覆盖状态|活跃度说明|数据说明|数据来源|修正说明)：")

CSS = r"""
:root{
  --paper:#f3f4f6; --card:#ffffff; --ink:#13181f; --ink2:#3d4856; --muted:#6b7686;
  --line:#e4e8ee; --line2:#eef1f5; --navy:#152c47; --accent:#b23a2f;
  --t1-bg:#e5f3ec; --t1-fg:#0d6b4a;
  --t2-bg:#e3f2f3; --t2-fg:#0b6570;
  --t3-bg:#fbf1dc; --t3-fg:#865800;
  --t4-bg:#fbe7e7; --t4-fg:#9b2c2c;
  --form-bg:#eef1f5; --form-fg:#4a5564;
  --radius:14px;
}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{
  margin:0; background:var(--paper); color:var(--ink);
  font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Hiragino Sans GB","Noto Sans SC","Microsoft YaHei",sans-serif;
  font-size:15px; line-height:1.75; letter-spacing:.01em;
  font-variant-numeric:tabular-nums;
}
.sheet{max-width:1000px; margin:28px auto 48px; background:var(--card); border:1px solid var(--line);
  border-radius:20px; box-shadow:0 1px 2px rgba(16,24,40,.04),0 12px 32px -12px rgba(16,24,40,.12)}
.topbar{display:flex; align-items:center; justify-content:space-between; gap:16px;
  padding:12px 34px; background:var(--navy); color:#fff; border-radius:20px 20px 0 0}
.topbar .brand{font-size:12px; letter-spacing:.18em; text-transform:uppercase; opacity:.85}
.topbar .date-mini{font-size:12px; opacity:.85}
.hero{padding:34px 34px 22px; border-bottom:1px solid var(--line2)}
.hero .eyebrow{font-size:12px; letter-spacing:.18em; color:var(--muted); text-transform:uppercase; margin-bottom:10px}
.hero h1{font-family:"Songti SC","STSong","Noto Serif SC",Georgia,serif; font-weight:700;
  font-size:40px; line-height:1.2; margin:0; color:var(--navy); letter-spacing:.02em}
.hero .sub{display:flex; flex-wrap:wrap; gap:10px; align-items:center; margin-top:14px}
.hero .day{font-family:"Songti SC","STSong",serif; font-size:22px; font-weight:600; color:var(--accent)}
.hero .tag{font-size:12px; padding:3px 10px; border-radius:999px; background:#f1f3f7; color:var(--ink2); border:1px solid var(--line)}
.notice{margin:18px 34px 0; padding:14px 16px; border-radius:12px; background:#f4f7fb;
  border:1px solid #dbe5f0; border-left:4px solid #5b7ea6; color:var(--ink2); font-size:13.5px; line-height:1.7}
.notice strong{color:var(--navy)}
.kpis{display:grid; grid-template-columns:repeat(4,1fr); gap:12px; padding:20px 34px 4px}
.kpi{border:1px solid var(--line); border-radius:12px; padding:12px 14px; background:#fbfcfe}
.kpi .v{font-size:24px; font-weight:700; color:var(--navy); line-height:1.3}
.kpi .v small{font-size:12px; font-weight:500; color:var(--muted); margin-left:2px}
.kpi .k{font-size:12px; color:var(--muted); letter-spacing:.04em}
.kpi.alert .v{color:var(--accent)}
nav.toc{position:sticky; top:0; z-index:9; display:flex; flex-wrap:wrap; gap:6px;
  padding:12px 34px; background:rgba(255,255,255,.94); backdrop-filter:blur(6px);
  border-top:1px solid var(--line2); border-bottom:1px solid var(--line)}
nav.toc a{font-size:12.5px; color:var(--ink2); text-decoration:none; padding:4px 10px; border-radius:999px;
  border:1px solid var(--line); background:#fff; white-space:nowrap}
nav.toc a:hover{border-color:var(--navy); color:var(--navy)}
main{padding:6px 34px 30px}
section.sec{padding-top:26px}
.sec-head{display:flex; align-items:baseline; gap:12px; margin:0 0 14px; padding-bottom:10px; border-bottom:1px solid var(--line)}
.sec-head .no{font-family:"Songti SC","STSong",serif; font-size:17px; font-weight:700; color:var(--accent); min-width:26px}
.sec-head h2{font-size:20px; margin:0; color:var(--navy); letter-spacing:.02em}
.meta{margin:22px 34px 4px; display:grid; grid-template-columns:92px 1fr; border:1px solid var(--line);
  border-radius:12px; overflow:hidden; font-size:13px; line-height:1.7}
.meta .mk{background:#f7f8fa; color:var(--muted); padding:9px 12px; border-bottom:1px solid var(--line2);
  font-weight:600; letter-spacing:.04em}
.meta .mv{padding:9px 14px; border-bottom:1px solid var(--line2); color:var(--ink2)}
.meta > :nth-last-child(1), .meta > :nth-last-child(2){border-bottom:none}
.meta .mv strong{color:var(--ink)}
h3.card{font-size:16px; margin:18px 0 8px; padding:12px 16px; background:#f8fafc;
  border:1px solid var(--line); border-left:4px solid var(--navy); border-radius:10px; color:var(--navy)}
ul.pts{margin:8px 0 6px; padding-left:0; list-style:none}
ul.pts li{position:relative; padding-left:18px; margin:8px 0; color:var(--ink2)}
ul.pts li:before{content:""; position:absolute; left:3px; top:.72em; width:6px; height:6px; border-radius:50%; background:#9fb0c3}
ul.pts li strong{color:var(--ink)}
p{margin:10px 0; color:var(--ink2)}
p.lead-strong{color:var(--ink)}
.tablewrap{margin:12px 0 4px; overflow-x:auto; border:1px solid var(--line); border-radius:12px}
table{border-collapse:collapse; width:100%; font-size:13px; line-height:1.6; background:#fff}
thead th{background:#f5f7fa; color:var(--ink2); font-weight:600; text-align:left; padding:10px 12px;
  border-bottom:1px solid var(--line); white-space:nowrap; letter-spacing:.03em; font-size:12.5px}
tbody td{padding:10px 12px; border-bottom:1px solid var(--line2); vertical-align:top; color:var(--ink2)}
tbody tr:nth-child(even) td{background:#fbfcfd}
tbody tr:hover td{background:#f4f8fc}
tbody tr:last-child td{border-bottom:none}
td:first-child{font-weight:600; color:var(--ink); min-width:72px}
.pill{display:inline-block; font-size:11.5px; line-height:1.5; padding:1px 8px; border-radius:999px;
  font-weight:600; white-space:nowrap; vertical-align:1px; letter-spacing:.02em}
.pill.t1{background:var(--t1-bg); color:var(--t1-fg)}
.pill.t2{background:var(--t2-bg); color:var(--t2-fg)}
.pill.t3{background:var(--t3-bg); color:var(--t3-fg)}
.pill.t4{background:var(--t4-bg); color:var(--t4-fg)}
.pill.form{background:var(--form-bg); color:var(--form-fg); font-weight:500}
a.src{display:inline-block; font-size:11.5px; color:var(--navy); text-decoration:none; padding:1px 8px;
  border:1px solid #cfdbe8; border-radius:999px; background:#f6f9fc; white-space:nowrap; margin:0 2px}
a.src:hover{background:var(--navy); color:#fff; border-color:var(--navy)}
a{color:#1f4e79}
code{font-family:ui-monospace,SFMono-Regular,Menlo,monospace; font-size:12.5px; background:#f1f3f6;
  padding:1px 5px; border-radius:5px; color:#334155}
hr{border:none; border-top:1px solid var(--line); margin:28px 0 14px}
.small,.foot{font-size:12.5px; color:var(--muted)}
footer{padding:16px 34px 26px; border-top:1px solid var(--line2); background:#fbfcfd; font-size:12.5px; color:var(--muted)}
@media (max-width:760px){
  .sheet{margin:0; border-radius:0; border-left:none; border-right:none}
  .hero,.topbar,nav.toc,main,footer,.notice{padding-left:18px; padding-right:18px}
  .kpis{grid-template-columns:repeat(2,1fr); padding-left:18px; padding-right:18px}
  .meta{margin-left:18px; margin-right:18px; grid-template-columns:1fr}
  .meta .mk{border-bottom:none; padding-bottom:2px}
  .hero h1{font-size:30px}
}
@media print{
  body{background:#fff}
  .sheet{box-shadow:none; border:none; margin:0; max-width:none}
  nav.toc{display:none}
  .sec-head{break-after:avoid}
  h3.card, table, .notice{break-inside:avoid}
  a.src{border-color:#bbb}
}
"""


def inline(text):
    """行内 Markdown -> HTML 片段。"""
    s = html.escape(text, quote=False)
    # 链接：带 /status/<id> 的换成「原帖」跳转胶囊
    def _link(m):
        label, url = m.group(1), m.group(2)
        if re.search(r"x\.com/[^/\"'<>]+/status/\d+", url):
            return f'<a class="src" href="{url}" target="_blank" rel="noreferrer">原帖 ↗</a>'
        return f'<a href="{url}" target="_blank" rel="noreferrer">{label}</a>'

    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", _link, s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    for k in ("原话·转引", "原话", "转述", "未核实"):
        s = s.replace(f"[{k}]", f'<span class="pill {CONF[k]}">{k}</span>')
    return s


def _cells(line):
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [c.strip() for c in line.split("|")]


def _is_sep(line):
    return bool(re.match(r"^\s*\|?(\s*:?-{3,}:?\s*\|)+\s*:?-{3,}:?\s*\|?\s*$", line))


def render_table(rows):
    if len(rows) < 2:
        return "<p>" + inline(rows[0]) + "</p>" if rows else ""
    head, body = rows[0], [r for r in rows[2:]]
    out = ['<div class="tablewrap"><table><thead><tr>']
    for c in head:
        out.append(f"<th>{inline(c)}</th>")
    out.append("</tr></thead><tbody>")
    for r in body:
        out.append("<tr>")
        for idx, c in enumerate(r):
            cls = ""
            plain = c.strip()
            if plain in CONF:
                out.append(f'<td><span class="pill {CONF[plain]}">{plain}</span></td>')
                continue
            if FORM_RE.match(plain):
                out.append(f'<td><span class="pill form">{inline(plain)}</span></td>')
                continue
            out.append(f"<td>{inline(c)}</td>")
        out.append("</tr>")
    out.append("</tbody></table></div>")
    return "".join(out)


def render(md_text):
    lines = md_text.replace("\r\n", "\n").split("\n")
    title, date_s, suffix = "", "", ""
    if lines and lines[0].startswith("# "):
        raw = lines[0][2:].strip()
        m = re.match(r"^(.*?)\s*\|\s*(\d{4}-\d{2}-\d{2})\s*(.*)$", raw)
        if m:
            title, date_s, suffix = m.group(1).strip(), m.group(2), m.group(3).strip("（）() ")
        else:
            title = raw
        lines = lines[1:]
    # 日期中文展示
    day_label = date_s
    weekday = ""
    if date_s:
        try:
            d = _dt.date.fromisoformat(date_s)
            weekday = "周" + "一二三四五六日"[d.weekday()]
            day_label = f"{d.year} 年 {d.month} 月 {d.day} 日 · {weekday}"
        except Exception:
            pass

    # 先扫描 meta / quote / sections
    meta_items, notices, secs = [], [], []  # secs: [(title, [lines...])]
    cur = None
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("## "):
            cur = (line[3:].strip(), [])
            secs.append(cur)
            i += 1
            continue
        target = cur[1] if cur else None
        if target is not None:
            target.append(line)
        else:
            if line.startswith("> "):
                notices.append(line[2:].strip())
            elif META_RE.match(line.strip()):
                m = META_RE.match(line.strip())
                meta_items.append((m.group(1), line.strip()[m.end():].strip()))
            elif i > 0 or True:
                # 标题前的其他说明文字并入 notice
                if line.strip() and not line.startswith("#"):
                    notices.append(line.strip())
        i += 1

    # KPI 提取（解析失败则整块省略）
    kpis = []
    joined_meta = "\n".join(v for _, v in meta_items)
    m_ok = re.search(r"接口确认\s*\**(\d+)\s*人", joined_meta)
    m_tot = re.search(r"有发言\s*(\d+)\s*人", joined_meta)
    m_n = re.search(r"共\s*(\d+)\s*条", joined_meta)
    m_fail = re.search(r"接口失败\s*\**(\d+)\s*人", joined_meta)
    if m_ok and m_n and m_fail:
        kpis.append((f"{m_ok.group(1)}<small>人</small>", "接口确认账号", False))
        kpis.append((f"{m_n.group(1)}<small>条</small>", "窗内去重帖文", False))
        if m_tot:
            kpis.append((f"{m_tot.group(1)}<small>人</small>", "窗内有发言", False))
        kpis.append((f"{m_fail.group(1)}<small>人</small>", "接口失败需兜底", int(m_fail.group(1)) > 0))

    # 正文渲染
    body = []
    toc = []
    sec_no = 0
    for si, (stitle, slines) in enumerate(secs, 1):
        sid = f"sec-{si}"
        toc.append((sid, stitle))
        body.append(f'<section class="sec" id="{sid}">')
        if stitle == "今日主线":
            body.append(f'<div class="sec-head"><span class="no">{si:02d}</span><h2>{html.escape(stitle)}</h2></div>')
            content = []
            para = []

            def flush_para():
                if para:
                    txt = " ".join(x.strip() for x in para).strip()
                    if txt:
                        content.append(f'<p class="lead-strong" style="font-size:16.5px;line-height:1.85">{inline(txt)}</p>')
                    para.clear()

            for ln in slines:
                if not ln.strip():
                    flush_para()
                    continue
                para.append(ln)
            flush_para()
            body.extend(content)
        else:
            body.append(f'<div class="sec-head"><span class="no">{si:02d}</span><h2>{html.escape(stitle)}</h2></div>')
            j = 0
            while j < len(slines):
                ln = slines[j]
                if not ln.strip():
                    j += 1
                    continue
                if ln.startswith("### "):
                    body.append(f'<h3 class="card">{inline(ln[4:].strip())}</h3>')
                    j += 1
                    continue
                if ln.lstrip().startswith("|"):
                    block = []
                    while j < len(slines) and slines[j].lstrip().startswith("|"):
                        block.append(slines[j])
                        j += 1
                    body.append(render_table(block))
                    continue
                if ln.startswith("- "):
                    body.append('<ul class="pts">')
                    while j < len(slines) and slines[j].startswith("- "):
                        body.append(f"<li>{inline(slines[j][2:].strip())}</li>")
                        j += 1
                    body.append("</ul>")
                    continue
                if re.match(r"^\s*---+\s*$", ln):
                    j += 1
                    continue
                if ln.strip().startswith("注："):
                    j += 1
                    continue
                # 普通段落（合并连续行）
                para = [ln]
                j += 1
                while j < len(slines) and slines[j].strip() and not lines_is_blockish(slines[j]):
                    para.append(slines[j])
                    j += 1
                body.append(f"<p>{inline(' '.join(x.strip() for x in para))}</p>")
        body.append("</section>")

    # 去掉最后一条 hr 之后在 md 里的「注：」若成为独立段则当 footer
    footer_note = ""
    # 检查最后一个 section 末尾是否含「注：」段
    parts = []
    parts.append('<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">')
    parts.append('<meta name="viewport" content="width=device-width,initial-scale=1">')
    parts.append(f"<title>{html.escape(title)} · {html.escape(date_s)}</title>")
    parts.append(f"<style>{CSS}</style></head><body>")
    parts.append('<div class="sheet">')
    parts.append('<div class="topbar"><span class="brand">Twitter KOL Daily · 推特科技大V观点日报</span>'
                 f'<span class="date-mini">{html.escape(date_s)}　北京时间</span></div>')
    parts.append('<header class="hero">')
    parts.append('<div class="eyebrow">Daily Intelligence Brief · X / Twitter Tech Leaders</div>')
    parts.append(f"<h1>{html.escape(title)}</h1>")
    parts.append('<div class="sub">')
    if day_label:
        parts.append(f'<span class="day">{html.escape(day_label)}</span>')
    if suffix:
        parts.append(f'<span class="tag">{html.escape(suffix)}</span>')
    parts.append('<span class="tag">时间窗：过去 24 小时（北京时间）</span>')
    parts.append("</div></header>")
    for n in notices:
        parts.append(f'<div class="notice">{inline(n)}</div>')
    if kpis:
        parts.append('<div class="kpis">')
        for v, k, alert in kpis:
            parts.append(f'<div class="kpi{" alert" if alert else ""}"><div class="v">{v}</div><div class="k">{html.escape(k)}</div></div>')
        parts.append("</div>")
    if meta_items:
        parts.append('<div class="meta">')
        for k, v in meta_items:
            parts.append(f'<div class="mk">{html.escape(k)}</div><div class="mv">{inline(v)}</div>')
        parts.append("</div>")
    if toc:
        parts.append('<nav class="toc">')
        for sid, t in toc:
            parts.append(f'<a href="#{sid}">{html.escape(t)}</a>')
        parts.append("</nav>")
    parts.append("<main>")
    parts.extend(body)
    parts.append("</main>")
    parts.append('<footer>本日报基于 X 平台公开发言与公开媒体报道整理，不构成投资建议。'
                 '除标注媒体来源的背景外，全部条目均来自 fxtwitter 镜像接口原文，附帖子 ID 可逐条复核。'
                 f'　生成日期：{html.escape(date_s)}</footer>')
    parts.append("</div></body></html>")
    return "\n".join(parts)


def lines_is_blockish(ln):
    s = ln.lstrip()
    return (s.startswith("### ") or s.startswith("|") or s.startswith("- ") or s.startswith("## ")
            or re.match(r"^\s*---+\s*$", ln) is not None or s.startswith("> "))


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    src = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else re.sub(r"\.md$", ".html", src)
    with open(src, encoding="utf-8") as f:
        md = f.read()
    html_doc = render(md)
    with open(out, "w", encoding="utf-8") as f:
        f.write(html_doc)
    print(f"已生成：{out}")


if __name__ == "__main__":
    main()
