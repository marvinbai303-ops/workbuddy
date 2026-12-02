# -*- coding: utf-8 -*-
"""一次性迁移脚本：把两个池子的成员关系汇总成 更-产业趋势&指增基金池.xlsx
================================================================
来源（迁移后这些文件/常量降级为缓存与兼容备份，池子成员以 Excel 为准）：
  产业趋势池 << 生成观察池海报.py 的 STRUCT / HOLD / IND_BETA + 基金元数据.json 的元信息
  指增池     << 指增raw/blocks.json + 生成指增海报.py 的 GROUP_NAME / GROUP_DESC
              + 指增周更.py 的 FLY_CODES（基准取数源）

用法：python3 建池表.py          # 生成/覆盖 ../更-产业趋势&指增基金池.xlsx
注意：一次性迁移用，已完成；会覆盖已有 Excel。后续池子维护只改 Excel，不要再跑本脚本。
"""
import json, pathlib, importlib.util, unicodedata
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import get_column_letter

HERE = pathlib.Path(__file__).parent
ROOT = HERE.parent
OUT = ROOT / "更-产业趋势&指增基金池.xlsx"


def _mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


base = _mod("poster", HERE / "生成观察池海报.py")
zz = _mod("zzposter", HERE / "生成指增海报.py")
zzw = _mod("zzweek", HERE / "指增周更.py")

# ── 样式 ──────────────────────────────────────────────
NAVY, STEEL, LINE = "1F3B57", "2E6F9E", "D8E2EC"
F_HEAD = Font(name="微软雅黑", size=10, bold=True, color="FFFFFF")
F_BODY = Font(name="微软雅黑", size=10, color="1B2E40")
F_DIM = Font(name="微软雅黑", size=10, color="9BAEC0")
F_HOLD = Font(name="微软雅黑", size=10, bold=True, color="B3272A")
F_IDX = Font(name="微软雅黑", size=10, color="5E7488")
F_SEC = Font(name="微软雅黑", size=11.5, bold=True, color="FFFFFF")
F_TITLE = Font(name="微软雅黑", size=15, bold=True, color="0E2A44")
F_SUB = Font(name="微软雅黑", size=10, color="7D92A6")
F_LBL = Font(name="微软雅黑", size=10, bold=True, color="0E2A44")
F_TXT = Font(name="微软雅黑", size=10, color="33506B")
FILL_HEAD = PatternFill("solid", fgColor=NAVY)
FILL_BAND = PatternFill("solid", fgColor="F4F8FB")
FILL_SEC = PatternFill("solid", fgColor=STEEL)
THIN = Side(style="thin", color=LINE)
BOX = Border(bottom=THIN)


def header(ws, cols, widths, row=1, height=32):
    for i, (title, width) in enumerate(zip(cols, widths), 1):
        c = ws.cell(row=row, column=i, value=title)
        c.font, c.fill, c.border = F_HEAD, FILL_HEAD, BOX
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(i)].width = width
    ws.row_dimensions[row].height = height


def body(ws, r, vals, kinds, dim=False, band=False):
    for i, (v, k) in enumerate(zip(vals, kinds), 1):
        c = ws.cell(row=r, column=i, value=v)
        if dim:
            c.font = F_DIM
        elif k == "hold":
            c.font = F_HOLD
        elif k == "idx":
            c.font = F_IDX
        else:
            c.font = F_BODY
        c.border = BOX
        c.alignment = Alignment(
            horizontal="left" if k in ("txt", "hold", "idx", "num") else "center",
            vertical="center", wrap_text=False)
        if band:
            c.fill = FILL_BAND
    ws.row_dimensions[r].height = 21


def _dw(v):
    """中文按 2 个字符宽估算"""
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in str(v))


def fit(ws):
    """按内容自适应列宽：表头与单元格取大者，留 2 字符余量，上限 58"""
    for col in range(1, ws.max_column + 1):
        L = get_column_letter(col)
        need = max([_dw(ws.cell(r, col).value) for r in range(1, ws.max_row + 1) if ws.cell(r, col).value] or [0])
        ws.column_dimensions[L].width = max(ws.column_dimensions[L].width or 8, min(need + 2, 58))


def dv(ws, formula, rng):
    d = DataValidation(type="list", formula1=formula, allow_blank=True, showDropDown=False)
    ws.add_data_validation(d)
    d.add(rng)


# ── 1. 产业趋势池 ──────────────────────────────────────
meta = {f["code"]: f for f in json.load(open(HERE / "基金元数据.json", encoding="utf-8"))["funds"]}
HOLD = base.HOLD

# 未进图但留档的标的：代码 -> (组, 细分赛道, 备注)
EXTRA = {
    "932580.CSI": ("科技组", "AI硬件-国产算力", "备用：国产存储β"),
    "987036.SZ": ("科技组", "AI应用", "备用：港股AI应用β"),
    "930967.CSI": ("科技组", "AI硬件-海外算力", "备用：港股AI硬件β"),
    "932666.CSI": ("科技组", "AI硬件-海外算力", "备用：PCBβ"),
    "970083.SZ": ("科技组", "AI硬件-海外算力", "备用：算力宽基β"),
    "931066.CSI": ("制造组", "商业航天", "停用：与商业航天指数重复"),
}

rows_zz = []
for gi, (gname, gdesc, subs) in enumerate(base.STRUCT):
    for si, (sname, funds, idxs) in enumerate(subs):
        idxs = list(idxs) + [c for c, (g, s, _) in EXTRA.items() if g == gname and s == sname]
        for code in funds:
            m = meta.get(code, {})
            rows_zz.append([gname, sname, "基金", code, m.get("name", ""),
                            m.get("pmg") or "", m.get("tag") or "",
                            (m.get("tenure") or ""), "√" if code in HOLD else "",
                            "", m.get("src") or "",
                            gdesc if (si == 0 and len(rows_zz) == 0 or si == 0 and rows_zz[-1][0] != gname) else "", gi])
        for code in idxs:
            m = meta.get(code, {})
            beta = base.IND_BETA.get(code) or m.get("pmg") or ""
            note = EXTRA.get(code, (None, None, ""))[2]
            rows_zz.append([gname, sname, "指数", code, m.get("name", ""), beta, "",
                            "", "", "×" if code in EXTRA else "", note, "", gi])

# ── 2. 指增池 ─────────────────────────────────────────
pool = json.load(open(HERE / "指增raw" / "blocks.json", encoding="utf-8"))
FLY = set(zzw.FLY_CODES)
KEEP = {"000300.SH", "000905.SH", "000852.SH", "932000.CSI",
        "883418.TI", "000510.CSI", "701013.TI"}      # 2026-11-30 定稿的七子池
rows_zs = []
for b in pool["blocks"]:
    bench = b["bench"]
    keep = bench in KEEP
    for i, f in enumerate(b["funds"]):
        rows_zs.append([zz.GROUP_NAME.get(bench, b["bench_name"]),
                        zz.GROUP_DESC.get(bench, ""), bench, b["bench_name"],
                        "扶摇" if (bench in FLY or bench.endswith((".SH", ".SZ"))) else "iFinD",
                        "√" if keep else "×",
                        f["code"], f["name"], f.get("pm") or "", f.get("tenure") or "",
                        ".SZ" if f["raw_code"].endswith(".SZ") else ".OF",
                        f.get("a_code") or "",
                        "" if keep or i else "整只子池留档，暂不进周报"])

# ── 写盘 ──────────────────────────────────────────────
wb = Workbook()

# --- 产业趋势池 ---
ws = wb.active
ws.title = "产业趋势池"
ws.sheet_properties.tabColor = NAVY
header(ws, ["组", "细分赛道", "类型", "代码", "名称", "基金经理·贝塔", "季报方向",
            "任职日期", "持仓", "纳入", "备注", "组说明"],
       [10, 20, 7, 14, 36, 22, 17, 12, 7, 7, 24, 16])
for r, row in enumerate(rows_zz, 2):
    *vals, gi = row
    kinds = ["txt", "txt", "txt"] + (["idx"] * 5 if vals[2] == "指数" else ["txt"] * 5) + ["c", "c", "txt", "txt"]
    if vals[4] and vals[3] in HOLD:
        kinds[4] = "hold"
    body(ws, r, vals, kinds, dim=(vals[9] == "×"), band=(gi % 2 == 1))
fit(ws)
ws.freeze_panes = "A2"
ws.auto_filter.ref = f"A1:L{len(rows_zz)+1}"
dv(ws, '"基金,指数"', f"C2:C{len(rows_zz)+1}")
dv(ws, '"√,×"', f"I2:J{len(rows_zz)+1}")

# --- 指增池 ---
ws2 = wb.create_sheet("指增池")
ws2.sheet_properties.tabColor = STEEL
header(ws2, ["子池名称", "子池说明", "基准代码", "基准名称", "基准取数源", "纳入",
             "代码", "名称", "基金经理", "任职日期", "取数后缀", "A类代码", "备注"],
       [15, 13, 14, 18, 12, 7, 10, 36, 14, 12, 10, 11, 24])
prev, band = None, False
for r, row in enumerate(rows_zs, 2):
    if row[0] != prev:
        band, prev = not band, row[0]
    body(ws2, r, row, ["txt", "txt", "txt", "txt", "c", "c", "txt", "hold", "txt", "txt", "c", "c", "txt"],
         dim=(row[5] == "×"), band=band)
fit(ws2)
ws2.freeze_panes = "A2"
ws2.auto_filter.ref = f"A1:M{len(rows_zs)+1}"
dv(ws2, '"√,×"', f"F2:F{len(rows_zs)+1}")
dv(ws2, '"扶摇,iFinD"', f"E2:E{len(rows_zs)+1}")

# --- 说明 ---
ws3 = wb.create_sheet("说明")
ws3.sheet_properties.tabColor = "8FA3B6"
ws3.column_dimensions["A"].width = 24
ws3.column_dimensions["B"].width = 108

TEXT = [
    ("T", "更-产业趋势&指增基金池 · 使用说明", ""),
    ("S", "", ""),
    ("L", "这份表是什么", "两个周报池子（产业趋势基金观察池、守正&指增基金观察池）的唯一维护入口。"
                    "改完保存，直接说「跑周报」，出图脚本按本表重新取数出图，不再依赖任何脚本常量。"),
    ("L", "最后整理", "2026-12-01（由 基金元数据.json / 指增raw/blocks.json / 脚本常量 汇总生成）"),
    ("S", "", ""),
    ("H", "一、产业趋势池", ""),
    ("L", "一行代表什么", "一只基金或一条对照指数。行顺序即海报分组顺序，同「组」同「细分赛道」的相邻即可。"),
    ("L", "A 组 / B 细分赛道", "决定海报里的大分区与小标题。新增赛道直接写新名字，按首次出现位置排序。"),
    ("L", "C 类型", "基金 / 指数（下拉）。指数行在海报里显示为灰底 β 行。"),
    ("L", "D 代码", "基金填 6 位数字；指数带后缀（.CSI / .SH / .SZ / .TI / .GI / .CNI）。"),
    ("L", "F 基金经理·贝塔", "基金填现任经理（多人用英文逗号分隔，海报上原样显示）；指数填 β 说明，如「国产算力β」。"),
    ("L", "G 季报方向", "基金侧彩色胶囊标签，取自最近一期季报重仓方向，可自由填写，留空则不显示。"),
    ("L", "H 任职日期", "YYYY-MM-DD。现任经理任职日晚于某区间起点时，该区间显示「—」，避免用前任业绩充数。"),
    ("L", "I 持仓", "√ = 当前持仓，海报里标红（姓名红字 + 浅红底 + 左侧红条）。"),
    ("L", "J 纳入", "空或 √ = 进海报；× = 留档但不进图（行会变灰）。停用标的建议标 × 而不是删行，方便回看。"),
    ("L", "K 备注", "份额变更（A转C）、备用指数用途等，不参与出图。"),
    ("L", "L 组说明", "海报里组标题右侧的小字（如「AI 算力 / 应用」）。填在每组的首行即可，组内留空沿用。"),
    ("S", "", ""),
    ("H", "二、指增池", ""),
    ("L", "一行代表什么", "一只指数增强 / 量化增强基金，同「子池名称」的连续行归为一个子池。"),
    ("L", "A 子池名称 / B 子池说明", "海报里的子池标题与括注（如「沪深300增强 · 大盘宽基」）。"),
    ("L", "C 基准代码 / D 基准名称", "子池的 β。超额 = 子池收益 − 该指数收益，基准行在组内灰底展示。"),
    ("L", "E 基准取数源", "扶摇 / iFinD（下拉）。扶摇只认 .SH/.SZ/.BJ/.TI；.CSI、.CNI、.GI 与同花顺自编指数一律走 iFinD。"),
    ("L", "F 纳入", "同上。整个子池标 × 则该子池不进周报，也不会去取它的基准行情。"),
    ("L", "G/H/I/J", "代码、名称、现任经理、任职日（任职日晚于区间起点则该区间显示「—」）。"),
    ("L", "K 取数后缀", ".OF 场外（默认）/ .SZ 场内。个别场内份额要用 .SZ 才能取到净值。"),
    ("L", "L A类代码", "仅供参考，不参与取数。池内统一用 C 类份额，A 类原码留在这里备查。"),
    ("L", "M 备注", "留档说明。"),
    ("S", "", ""),
    ("H", "三、口径（出图脚本固定逻辑，改表不影响）", ""),
    ("P", "收益口径", "复权净值，日涨跌幅累乘；指数用收盘点位比。区间期初取起始日「前一交易日」，区间含首日。"),
    ("P", "产业趋势区间", "上周 / 本月以来 / 当年YTD / 4-6月冲顶 / 7月大跌 / 9.22至今 / 前三年全年。"),
    ("P", "指增区间", "上周 / 本月以来 / 当年YTD / 近1年（上周五 −1年 +1天起），收益与超额并排。"),
    ("P", "配色", "红涨绿跌（A 股习惯）。"),
    ("S", "", ""),
    ("H", "四、增删改注意事项", ""),
    ("P", "新增基金", "在对应子池末尾插一行，填全代码/名称/经理/任职日/纳入。首次出图前确认该代码能在扶摇或 iFinD 取到净值，否则该行显示「—」。"),
    ("P", "剔除基金", "把「纳入」改成 × 并顺手在备注写原因和日期，不要直接删行——历史上跑过的周报要能对得上。"),
    ("P", "新增子池", "指增池：新开一组行，A/B/C/D/E 五列填全即可，海报会自动多一个子池。基准走 iFinD 的，prep 会自动把它列进取数清单（指增raw/ifind_idx.csv），照着取数即可。"),
    ("P", "规模(亿)", "不在本表维护。指增海报的规模列走 指增raw/size.json，超 14 天由脚本自动刷新（C 类份额口径）。"),
    ("P", "不要动的文件", "基金元数据.json、指增raw/blocks.json 已降级为脚本缓存 / 迁移备份，手工改了不会生效；取数中间文件在 基金池制图/raw 与 指增raw 下，同样不用管。"),
]

r = 1
for kind, a, b in TEXT:
    if kind == "T":
        ws3.cell(row=r, column=1, value=a).font = F_TITLE
        ws3.row_dimensions[r].height = 30
    elif kind in ("L", "P"):
        ca = ws3.cell(row=r, column=1, value=a)
        ca.font, ca.alignment = F_LBL, Alignment(vertical="center", wrap_text=True)
        cb = ws3.cell(row=r, column=2, value=b)
        cb.font, cb.alignment = F_TXT, Alignment(vertical="center", wrap_text=True)
        lines = max(1, -(-_dw(b) // 104))
        ws3.row_dimensions[r].height = lines * 15 + 8
    elif kind == "H":
        ws3.merge_cells(start_row=r, start_column=1, end_row=r, end_column=2)
        c = ws3.cell(row=r, column=1, value=a)
        c.font, c.fill = F_SEC, FILL_SEC
        c.alignment = Alignment(vertical="center", indent=1)
        ws3.row_dimensions[r].height = 26
    else:
        ws3.row_dimensions[r].height = 8
    r += 1

wb.save(OUT)
print("saved:", OUT)
print("产业趋势池 %d 行（基金 %d / 指数 %d），持仓 %d，未纳入 %d"
      % (len(rows_zz), sum(1 for x in rows_zz if x[2] == "基金"),
         sum(1 for x in rows_zz if x[2] == "指数"), len(HOLD),
         sum(1 for x in rows_zz if x[9] == "×")))
print("指增池 %d 只 / %d 个子池，纳入 %d 个子池"
      % (len(rows_zs), len({x[0] for x in rows_zs}),
         len({x[0] for x in rows_zs if x[5] == "√"})))
