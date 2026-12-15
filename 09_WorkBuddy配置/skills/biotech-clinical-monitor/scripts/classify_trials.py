# [biotech-clinical-monitor 参考实现] 分类器参考实现（v2 结构，v3.0 规则见 classification_rules.md，硬编码路径需按部署调整）
# 来源：2026-05-12-task-2 实战工作区迁移；日期/路径类硬编码需按部署环境调整。

# -*- coding: utf-8 -*-
"""
临床试验统一分类引擎 v2.0（六类制）
生效日期：2026-08-30
作者：WorkBuddy agent（分类规则经用户逐项确认）

六类定义（二维交叉，同一项目只归一类）：
  C1 全球三期/注册临床        —— 公司自主主导 + 注册性 + 非纯国内
  C2 国内三期/注册临床        —— 公司自主主导 + 注册性 + 纯国内
  C3 全球早期临床（公司自主） —— 公司自主主导 + 非注册性 + 非纯国内
  C4 国内早期临床（公司自主） —— 公司自主主导 + 非注册性 + 纯国内
  C5 全球 IIT/合作方主导临床  —— IIT 或合作方主导 + 非纯国内
  C6 国内 IIT/合作方主导临床  —— IIT 或合作方主导 + 纯国内

判定顺序（固定，不可调换）：
  Step1 主导方属性：企业自主 vs IIT/合作方   （来自 classify_2026-08-30.py 的 origin 字段）
  Step2 若为企业自主 → 再判注册属性：注册性 vs 非注册性（来自 reg 字段）
       若为 IIT/合作方 → 不再区分阶段，直接按地域落 C5/C6
  Step3 地域：国内 vs 全球（含海外、含欧洲站点）

信息不足处理：
  - 地域无法判定（CT.gov locations 未填）→ 仍落入由申办方属地兜底推断出的类别，
    但整行打 ⚠ 待确认 标记，并在报告末尾「待确认清单」集中列出，不静默归类。
  - 未分期（phases=NA）→ 归入非注册性一侧（C3/C4 或 C5/C6），并打 ⚠ 待确认。
  - IIT 三期 → 按主导方落 C5/C6（不因期别升格为注册类），并打 ⚠ 待确认备注。

欧洲项目处理：EU CTIS 登记不改变上述六类归属，仅在报告中以独立标记列体现，
并按亚盛/康方既有的「逐国双维度（Trial start / Recruitment start）」方式单独成章。
"""
import json, io, csv, os, re, ast, sys
from collections import OrderedDict, defaultdict

BASE = r"<WORKDIR>"
DATE = "2026-09-02"
VERSION = "v2.0"

CATS = OrderedDict([
    ("C1", "全球三期/注册临床"),
    ("C2", "国内三期/注册临床"),
    ("C3", "全球早期临床（公司自主主导）"),
    ("C4", "国内早期临床（公司自主主导）"),
    ("C5", "全球 IIT / 合作方主导临床"),
    ("C6", "国内 IIT / 合作方主导临床"),
])

COMPANY_ORDER = ["亚盛", "康方", "再鼎", "映恩", "维立志博", "复宏汉霖"]

# ---------- 输入 ----------
tax = json.load(io.open(os.path.join(BASE, "taxonomy_result_%s.json" % DATE), encoding="utf-8"))
rows = json.load(io.open(os.path.join(BASE, "ctgov_rows_%s.json" % DATE), encoding="utf-8"))
sec_of = {r["nct"]: r["h3"] for r in rows}

# ---------- EU CTIS 关联映射（NCT -> [CTIS编号/代号]）----------
def load_eu_map():
    """用 AST 直接解析 build_report_final 的 EU 数据结构（正则易漏，勿改回正则）"""
    import ast as _ast
    src = io.open(os.path.join(BASE, "build_report_final_2026-08-17.py"), encoding="utf-8").read()
    tree = _ast.parse(src)
    vals = {}
    for node in tree.body:
        if isinstance(node, _ast.Assign):
            for t in node.targets:
                if isinstance(t, _ast.Name) and t.id in (
                        "asp_eu_summary", "akeso_eu", "zai_eu", "db_eu", "henlius_eu"):
                    try:
                        vals[t.id] = _ast.literal_eval(node.value)
                    except Exception:
                        pass
    m = {}
    for t in vals.get("asp_eu_summary", []):          # (ctis, code, nct, ...)
        if len(t) > 2 and str(t[2]).startswith("NCT"):
            m.setdefault(t[2], []).append((t[0], t[1]))
    for name in ("akeso_eu", "zai_eu", "db_eu", "henlius_eu"):
        for ctis, d in vals.get(name, {}).items():
            n = d.get("nct", "")
            if str(n).startswith("NCT"):
                m.setdefault(n, []).append((ctis.replace("🆕", "").strip(), d.get("code", "")))
    return m

EU_MAP = load_eu_map()

# ---------- 地域规范化 ----------
EU_COUNTRIES = {
    "Austria", "Belgium", "Bulgaria", "Croatia", "Cyprus", "Czechia", "Denmark",
    "Estonia", "Finland", "France", "Germany", "Greece", "Hungary", "Ireland",
    "Italy", "Latvia", "Lithuania", "Luxembourg", "Malta", "Netherlands", "Poland",
    "Portugal", "Romania", "Slovakia", "Slovenia", "Spain", "Sweden",
    "Norway", "Iceland", "Liechtenstein", "Serbia", "Georgia", "Türkiye", "Turkey",
    "United Kingdom", "Switzerland",
}
CN_ALIAS = {"China", "Taiwan", "Hong Kong", "Macao", "Macau"}

def region_of(r):
    """返回 (地域标签, 是否含欧洲站点, 地区简述)
    2026-09-01 修订：已在 EU CTIS 登记的试验（EU_MAP 有映射）即便 CT.gov 未填
    locations，也一律计为「全球 + 含欧洲站点」。原因：CT.gov locations 更新严重滞后，
    NCT06984718（AK104 肝癌二线 / AK104-22S）在 EU 已有法意波西 4 国站点，
    却因 locations 为空被兜底判「国内」，导致全球注册项漏出 C1。"""
    cs = r.get("countries") or []
    cn = any(c in CN_ALIAS for c in cs)
    eu = [c for c in cs if c in EU_COUNTRIES]
    other = [c for c in cs if c not in CN_ALIAS and c not in EU_COUNTRIES]
    # EU CTIS 登记 → 强制补充欧洲属性与全球范围
    ctis_hit = EU_MAP.get(r["nct"]) or []
    if ctis_hit and not eu:
        eu = ["(EU CTIS 登记)"]
        other = list(other) + ["EU/EEA"]
    if not cs:
        if ctis_hit:
            return ("全球", True, "EU CTIS 登记（CT.gov 未填 locations，按全球计）")
        return ("未知", False, "CT.gov 未填 locations")
    if cs and not cn:
        scope = "海外"
    elif cn and (eu or other):
        scope = "全球"
    else:
        scope = "国内"
    # 简述
    parts = []
    if cn: parts.append("中国")
    if eu: parts.append("欧洲%d国" % len(eu))
    if other: parts.append("其他境外%d国" % len(other))
    return (scope, bool(eu), "+".join(parts))

# ---------- 主分类 ----------
out = []
flags_summary = defaultdict(list)

for r in tax:
    nct = r["nct"]
    origin = r["origin"]          # 企业自主 / IIT / 合作伙伴
    reg = r["reg"]                # 注册性 / 非注册性
    stage = r["stage"]            # 关键/注册性 / 二期 / 早期 / 未分期
    geo, has_eu, geo_desc = region_of(r)
    flags = list(r.get("flags") or [])

    sponsor_driven = (origin == "企业自主")
    global_side = geo in ("全球", "海外")

    # Step1+2+3
    if sponsor_driven:
        if reg == "注册性":
            code = "C1" if global_side else "C2"
            stage_basis = "注册性（%s）" % stage
        else:
            code = "C3" if global_side else "C4"
            stage_basis = "非注册性（%s）" % stage
    else:
        code = "C5" if global_side else "C6"
        stage_basis = "%s（IIT/合作方·不判注册）" % stage

    # 待确认标记
    pending = []
    if geo == "未知" or r.get("geo_flag"):
        pending.append("地域待确认")
    if stage == "未分期":
        pending.append("分期未定")
    if "IIT三期（注册属性存疑）" in flags:
        pending.append("IIT三期·注册属性存疑")
    if "二类弱信号" in flags:
        pending.append("二期注册性弱信号")

    eu_hits = EU_MAP.get(nct, [])

    out.append(OrderedDict([
        ("nct", nct),
        ("company", r["company"]),
        ("cat", code),
        ("cat_name", CATS[code]),
        ("drug", r["drug"]),
        ("indication", r["indication"]),
        ("phase", r["phase"]),
        ("stage", stage),
        ("status", r["status"]),
        ("scope", geo),
        ("geo_desc", geo_desc),
        ("has_eu", has_eu),
        ("origin", origin),
        ("origin_why", r.get("origin_why", "")),
        ("sponsor", r.get("sponsor_raw", "")),
        ("reg", reg),
        ("stage_basis", stage_basis),
        ("enroll", r.get("enroll")),
        ("lu", r.get("lu", "")),
        ("eu_ctis", "; ".join("%s %s" % (c, n) for c, n in eu_hits) if eu_hits else ""),
        ("eu_ctis_code", "; ".join(n for c, n in eu_hits) if eu_hits else ""),
        ("pending", pending),
        ("section", sec_of.get(nct, "")),
        ("countries", r.get("countries") or []),
    ]))
    for p in pending:
        flags_summary[p].append(nct)

# ---------- 输出 ----------
json.dump(out, io.open(os.path.join(BASE, "taxonomy_v2_%s.json" % DATE), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

with io.open(os.path.join(BASE, "taxonomy_v2_%s.csv" % DATE), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["公司", "分类", "分类名称", "NCT", "药物/方案", "适应症", "期别",
                "研究阶段", "状态", "地域范围", "地区构成", "主导方属性", "申办方/主导方",
                "注册类型", "入组", "Last Update", "EU CTIS", "待确认"])
    for r in out:
        w.writerow([r["company"], r["cat"], r["cat_name"], r["nct"], r["drug"], r["indication"],
                    r["phase"], r["stage"], r["status"], r["scope"], r["geo_desc"],
                    r["origin"], r["sponsor"], r["reg"], r["enroll"], r["lu"],
                    r["eu_ctis"], "|".join(r["pending"])])

# ---------- 控制台摘要 ----------
print("分类引擎 %s（生效 %s）" % (VERSION, DATE))
print("总项数：%d" % len(out))
print()
print("=== 六类分布（全样本） ===")
cnt = defaultdict(int)
for r in out:
    cnt[r["cat"]] += 1
for k in CATS:
    print("  %-4s %-28s %3d" % (k, CATS[k], cnt[k]))
print("  合计 %d" % sum(cnt.values()))
print()
print("=== 公司 × 六类 ===")
cc = defaultdict(lambda: defaultdict(int))
for r in out:
    cc[r["company"]][r["cat"]] += 1
print("  %-8s %s" % ("公司", "  ".join("%-4s" % k for k in CATS)))
for c in COMPANY_ORDER:
    print("  %-8s %s  合计%3d" % (c, "  ".join("%4d" % cc[c][k] for k in CATS), sum(cc[c].values())))
print()
print("=== 待确认 ===")
for k, v in flags_summary.items():
    print("  %-24s %d 项" % (k, len(v)))
print("  合计待确认（去重后）：%d 项" % len({n for v in flags_summary.values() for n in v}))
print()
print("=== 含欧洲站点（CT.gov 口径）===")
eh = [r for r in out if r["has_eu"]]
print("  %d 项；其中已在 EU CTIS 登记 %d 项" % (len(eh), sum(1 for r in eh if r["eu_ctis"])))
orphan = [r for r in eh if not r["eu_ctis"]]
if orphan:
    print("  ⚠ 有欧洲站点但无 CTIS 映射（需人工核对）：")
    for r in orphan[:20]:
        print("     %s %s %s | %s" % (r["nct"], r["company"], r["geo_desc"], r["drug"][:40]))
