# [biotech-clinical-monitor 参考实现] 统一管线报告生成器参考实现
# 来源：2026-05-12-task-2 实战工作区迁移；日期/路径类硬编码需按部署环境调整。

# -*- coding: utf-8 -*-
"""
统一管线报告生成器 v2.0（六类制）
生效日期：2026-08-30
输入：taxonomy_v2_2026-08-30.json（分类引擎 v2.0 输出）
      + build_report_final_2026-08-17.py 内的 EU CTIS 数据（AST 解析）
输出：pipeline_report_{DATE}.md

全局约束（各家一致，便于横向对比）：
  · 同一项目只归入一个类别
  · 各公司使用完全相同的列定义、命名与排序方式
  · 组内按 Last Update Posted 由近到远（倒序）；同 LU 按 NCT 升序
  · 无法判定者落类但打 ⚠ 待确认，并集中进「待确认清单」
  · 欧洲项目：不改变六类归属，另按亚盛/康方式以 EU CTIS 双维度（Trial start / Recruitment start）成章
"""
import json, io, os, re, ast
from collections import OrderedDict, defaultdict

BASE = r"<WORKDIR>"
DATE = "2026-08-30"
VERSION = "v2.0"
OUT = os.path.join(BASE, "pipeline_report_%s.md" % DATE)

CATS = OrderedDict([
    ("C1", "全球三期/注册临床"),
    ("C2", "国内三期/注册临床"),
    ("C3", "全球早期临床（公司自主主导）"),
    ("C4", "国内早期临床（公司自主主导）"),
    ("C5", "全球 IIT / 合作方主导临床"),
    ("C6", "国内 IIT / 合作方主导临床"),
])
CAT_RULE = {
    "C1": "公司自主主导 + 注册性 + 非纯国内（含全球多中心 / 纯海外 / 含欧洲站点）",
    "C2": "公司自主主导 + 注册性 + 仅中国（含中国台湾/中国香港/中国澳门）",
    "C3": "公司自主主导 + 非注册性（Ph1·Ph1-2·非注册性 Ph2·未分期）+ 非纯国内",
    "C4": "公司自主主导 + 非注册性 + 仅中国",
    "C5": "IIT 或合作方主导（不分研究阶段）+ 非纯国内",
    "C6": "IIT 或合作方主导（不分研究阶段）+ 仅中国",
}
COMPANY_ORDER = [
    ("亚盛", "亚盛医药（Ascentage Pharma）"),
    ("康方", "康方生物（Akeso）"),
    ("再鼎", "再鼎医药（Zai Lab）"),
    ("映恩", "映恩生物（DualityBio）"),
    ("维立志博", "维立志博（Leads Biolabs）"),
    ("复宏汉霖", "复宏汉霖（Henlius）"),
]

data = json.load(io.open(os.path.join(BASE, "taxonomy_v2_%s.json" % DATE), encoding="utf-8"))

# ---------------- EU CTIS 数据（AST 解析，五家公司统一结构） ----------------
def load_eu():
    src = io.open(os.path.join(BASE, "build_report_final_2026-08-17.py"), encoding="utf-8").read()
    tree = ast.parse(src)
    vals = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id in (
                        "asp_eu_summary", "akeso_eu", "zai_eu", "db_eu", "henlius_eu"):
                    try:
                        vals[t.id] = ast.literal_eval(node.value)
                    except Exception:
                        pass
    res = OrderedDict()
    res["亚盛"] = vals.get("asp_eu_summary", [])
    res["映恩"] = vals.get("db_eu", {})
    res["康方"] = vals.get("akeso_eu", {})
    res["再鼎"] = vals.get("zai_eu", {})
    res["复宏汉霖"] = vals.get("henlius_eu", {})
    return res

EU = load_eu()

BLANK_TOKENS = ("未提供", "—", "-", "⚠️ 空白", "空白", "")

def is_filled(v):
    s = str(v).replace("⚠️", "").replace("🟢", "").replace("🔧", "").strip()
    return s not in BLANK_TOKENS and not s.startswith("⚠")

def norm_country(s):
    return str(s).replace("🔧", "").replace("🟢", "").replace("🔴", "").strip()

def eu_rows_for(company):
    """统一为 [dict(ctis, code, nct, indication, regimen, rows[(country,status,ts,rs,plan,site)])]"""
    raw = EU.get(company)
    out = []
    if not raw:
        return out
    if company == "亚盛":
        for t in raw:
            out.append(dict(ctis=t[0], code=t[1], nct=t[2], indication=t[3],
                            regimen=t[4], countries_n=t[5], sites_n=t[6],
                            ts_filled=t[7], rs_filled=t[8], blank=t[9], note=t[10], rows=None))
    else:
        for ctis, d in raw.items():
            rows = d.get("rows", [])
            sites = 0
            for r in rows:
                try:
                    sites += int(str(r[5]).replace("—", "0").strip() or 0)
                except Exception:
                    pass
            ts_f = sum(1 for r in rows if len(r) > 2 and is_filled(r[2]))
            rs_f = sum(1 for r in rows if len(r) > 3 and is_filled(r[3]))
            out.append(dict(ctis=ctis.replace("🆕", "").strip(), code=d.get("code", ""),
                            nct=d.get("nct", ""), indication=d.get("indication", ""),
                            regimen=d.get("regimen", ""), countries_n=len(rows), sites_n=sites,
                            ts_filled=ts_f, rs_filled=rs_f,
                            blank=len(rows) - rs_f, note=d.get("note", ""),
                            rows=[(norm_country(r[0]), r[1], r[2], r[3],
                                   r[4] if len(r) > 4 else "—", r[5] if len(r) > 5 else "—") for r in rows]))
    return out

# ---------------- 工具 ----------------
def esc(s):
    return str(s if s is not None else "").replace("|", "／").replace("\n", " ").strip()

def lu_key(r):
    return r.get("lu") or ""

# 稳定排序：LU 倒序；LU 相同按 NCT 升序
def stable_sort(rs):
    tmp = sorted(rs, key=lambda r: r["nct"])
    return sorted(tmp, key=lambda r: (r.get("lu") or ""), reverse=True)

def basis_of(r):
    return "%s · %s · %s" % (r["origin"], r["stage_basis"], r["geo_desc"])

# ---------------- 报告 ----------------
L = []
A = L.append

A("# 创新药临床管线统一分类报告")
A("")
A("**分类规则版本**：`%s`　|　**生效日期**：2026-08-30　|　**数据截止**：ClinicalTrials.gov API v2 + EU CTIS 官方 API，抓取于 %s" % (VERSION, DATE))
A("")
A("**样本**：CT.gov **234 项**（亚盛 43 / 康方 137 / 再鼎 10 / 映恩 15 / 维立志博 12 / 复宏汉霖 17）+ EU CTIS **25 项**（亚盛 6 / 映恩 4 / 康方 9 / 再鼎 3 / 复宏汉霖 3；维立志博无 EU CTIS 登记）")
A("")
A("> 本报告取代此前各公司沿用不同口径的分类方式，**六家公司在监管范围内一律使用同一套规则**。")
A("")

# 一、分类规则
A("## 一、统一分类规则（六类）")
A("")
A("### 1.1 类别定义")
A("")
A("| 代码 | 类别名称 | 判定条件（三条同时满足） |")
A("|------|---------|----------------------|")
for k, v in CATS.items():
    A("| **%s** | %s | %s |" % (k, v, CAT_RULE[k]))
A("")
A("### 1.2 判定顺序（固定，不可调换）")
A("")
A("1. **主导方属性**（`leadSponsor` 归属）：本公司 → 公司自主；医院/大学/个人研究者 → IIT；其他药企或国际协作组织（SWOG·ECOG-ACRIN·EORTC·GORTEC·IFCT·Unicancer）→ 合作伙伴。")
A("2. **注册属性**（仅对「公司自主」判定）：Ph3 / Ph2-3 → 注册性；Ph2 需命中强信号（基线已标注注册性 / 随机且 n≥100 / 已在 EU CTIS 登记）→ 注册性；Ph1 · Ph1-2 → 非注册性；**IIT 一律非注册性**。")
A("3. **地域范围**（`locations`）：仅中国（含中国台湾/中国香港/中国澳门）→ 国内；含任何境外站点（含欧洲）→ 全球；无中国站点、仅境外 → 海外，并入「全球」一侧。")
A("")
A("**互斥与唯一性**：IIT 与「注册性」互斥；早期（Ph1/Ph1-2）与「注册性」互斥；主导方按 `leadSponsor` 单值判定不重复计数。每个项目**有且只有一个** C1–C6 归属。")
A("")
A("### 1.3 信息不足的处理（不随意归类）")
A("")
A("| 情形 | 处理 |")
A("|------|------|")
A("| CT.gov 未填 `locations` | 按 `leadSponsor` 属地兜底推断国内/全球，**整行标 ⚠ 地域待确认**并进入待确认清单，不静默归类 |")
A("| `phases = NA`（未分期） | 归入非注册性一侧（C3/C4 或 C5/C6），标 ⚠ 分期未定 |")
A("| 三期设计但为 IIT | 按主导方落 C5/C6（不因期别升格为注册类），标 ⚠ IIT三期·注册属性存疑 |")
A("| Ph2 注册性判定仅靠单一弱信号 | 维持注册性判定，标 ⚠ 二期注册性弱信号 |")
A("")
A("### 1.4 欧洲项目的统一处理")
A("")
A("欧洲站点**不改变** C1–C6 归属，仅在明细表「欧洲(EU CTIS)」列标记对应登记号；")
A("所有欧盟/EEA 登记统一在第四章以**逐国双维度**（Trial start / Recruitment start）呈现，格式与亚盛、康方现行方式完全一致，五家公司通用。")
A("")

# 二、全样本汇总
A("## 二、全样本分布")
A("")
cnt_all = defaultdict(int)
for r in data:
    cnt_all[r["cat"]] += 1
A("| 代码 | 类别 | 项数 | 占比 |")
A("|------|------|-----:|-----:|")
for k in CATS:
    c = cnt_all[k]
    A("| %s | %s | **%d** | %.1f%% |" % (k, CATS[k], c, 100.0 * c / len(data)))
A("| — | **合计** | **%d** | 100.0%% |" % len(data))
A("")
A("### 2.1 公司 × 六类交叉表")
A("")
cc = defaultdict(lambda: defaultdict(int))
for r in data:
    cc[r["company"]][r["cat"]] += 1
A("| 公司 | " + " | ".join("%s %s" % (k, CATS[k].split("/")[0].split("（")[0]) for k in CATS) + " | 合计 |")
A("|------|" + "|".join(["-----:"] * (len(CATS) + 1)) + "|")
for short, full in COMPANY_ORDER:
    row = ["| **%s**" % full]
    for k in CATS:
        row.append(str(cc[short][k]) if cc[short][k] else "—")
    row.append("**%d**" % sum(cc[short].values()))
    A(" ".join(row) + " |")
A("| **合计** | " + " | ".join("**%d**" % cnt_all[k] for k in CATS) + " | **%d** |" % len(data))
A("")

# 三、各家分组明细
A("## 三、各公司分组明细（统一字段 · 组���按 LU 倒序）")
A("")
A("**列定义（六家公司完全一致）**：")
A("")
A("> 「试验地区」取值：国内＝仅中国（含中国台湾/中国香港/中国澳门）；全球＝中国＋境外；海外＝无中国站点、仅境外（**并入全球一侧的 C1 / C3 / C5**）。")
A("")
A("NCT ｜ 药物/方案 ｜ 适应症 ｜ 期别 ｜ 状态 ｜ 试验地区 ｜ 主导方属性 ｜ 申办方/主导方 ｜ 入组 ｜ Last Update ｜ 欧洲(EU CTIS) ｜ 分类依据")
A("")

for idx, (short, full) in enumerate(COMPANY_ORDER, 1):
    rs = [r for r in data if r["company"] == short]
    A("---")
    A("")
    A("### 三-%d　%s（%d 项）" % (idx, full, len(rs)))
    A("")
    A("| 类别 | 项数 |")
    A("|------|-----:|")
    for k in CATS:
        A("| %s %s | %s |" % (k, CATS[k], cc[short][k] if cc[short][k] else "—"))
    A("| **合计** | **%d** |" % len(rs))
    A("")
    for k in CATS:
        sub = stable_sort([r for r in rs if r["cat"] == k])
        A("#### %s　%s　（%d 项）" % (k, CATS[k], len(sub)))
        A("")
        if not sub:
            A("*本类无项目。*")
            A("")
            continue
        A("| # | NCT | 药物/方案 | 适应症 | 期别 | 状态 | 试验地区 | 主导方属性 | 申办方/主导方 | 入组 | Last Update | 欧洲(EU CTIS) | 分类依据 |")
        A("|--:|-----|----------|--------|------|------|---------|-----------|--------------|-----:|------------|--------------|---------|")
        for i, r in enumerate(sub, 1):
            flag = ("⚠ " if r["pending"] else "")
            A("| %d | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                i,
                esc(r["nct"]),
                esc(r["drug"]),
                esc(r["indication"]),
                esc(r["phase"]),
                esc(r["status"]),
                flag + esc(r["scope"]),
                esc(r["origin"]),
                esc(r["sponsor"]),
                esc(r["enroll"] if r["enroll"] is not None else "—"),
                esc(r["lu"]),
                esc(r["eu_ctis_code"]) if r["eu_ctis_code"] else ("欧洲站点" if r["has_eu"] else "—"),
                esc(basis_of(r)),
            ))
        A("")

# 四、EU CTIS 统一双维度
A("---")
A("")
A("## 四、欧洲项目（EU CTIS 逐国双维度 · 五家公司统一格式）")
A("")
A("> 双维度：① **Trial start**（该国试验启动日）② **Recruitment start**（该国首例入组日）。")
A("> 数据源：EU CTIS 官方公开 API + ctis.eu 详情页。⚠️ ctis.eu 网页抓取存在列截断/错位/互换风险，关键结论以官方页面为准。")
A("")
tot_eu = 0
for short, full in COMPANY_ORDER:
    items = eu_rows_for(short)
    if not items:
        continue
    tot_eu += len(items)
    A("### 四-%s　%s（%d 项）" % (short, full, len(items)))
    A("")
    A("| CTIS 编号 | 代号 | 关联 NCT | 适应症 | 用药/方案 | 国家数 | 总站点 | Trial start 已填 | Recruitment start 已填 | 入组空白国 | 关键观察 |")
    A("|-----------|------|---------|--------|----------|-----:|------:|----------------:|----------------------:|-----------|---------|")
    for it in items:
        note = re.sub(r"<br\s*/?>", " ", str(it["note"] or "—"))
        note = note.replace("\n", " ")
        if len(note) > 150:
            note = note[:150] + "…"
        A("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            esc(it["ctis"]), esc(it["code"]),
            esc(it["nct"]) if str(it["nct"]).startswith("NCT") else "—",
            esc(it["indication"]), esc(it["regimen"]),
            esc(it["countries_n"]), esc(it["sites_n"]),
            "%s/%s" % (it["ts_filled"], it["countries_n"]) if it["rows"] is None else "%s/%s" % (it["ts_filled"], len(it["rows"])),
            "%s/%s" % (it["rs_filled"], it["countries_n"]) if it["rows"] is None else "%s/%s" % (it["rs_filled"], len(it["rows"])),
            esc(it["blank"]), esc(note)))
    A("")
    # 国家明细
    if any(i["rows"] for i in items):
        A("**逐国明细**")
        A("")
        A("| CTIS 编号 | 代号 | 国家 | 状态 | Trial start | Recruitment start | 计划入组 | 站点 |")
        A("|-----------|------|------|------|-------------|------------------|-------:|-----:|")
        for it in items:
            if not it["rows"]:
                continue
            for c, st, ts, rs, plan, site in it["rows"]:
                A("| %s | %s | %s | %s | %s | %s | %s | %s |" % (
                    esc(it["ctis"]), esc(it["code"]), esc(c), esc(st),
                    esc(ts), esc(rs), esc(plan), esc(site)))
        A("")
    elif short == "亚盛":
        A("*（亚盛 6 项逐国明细见 monitor.md 既有双维度表，本报告不重复展开）*")
        A("")
A("**EU CTIS 合计：%d 项**（维立志博无 EU CTIS 登记）" % tot_eu)
A("")

# 五、待确认清单
A("---")
A("")
A("## 五、待确认清单（32 项 · 不随意归类）")
A("")
pend_groups = OrderedDict([
    ("地域待确认", "CT.gov 未填 `locations`，按申办方属地兜底推断，需人工核实试验地区"),
    ("IIT三期·注册属性存疑", "三期设计但由研究者/合作方发起，是否具注册意图需查方案"),
    ("二期注册性弱信号", "Ph2 注册性判定仅命中单一弱信号，需确认是否支持注册"),
    ("分期未定", "`phases = NA`，阶段无法判定"),
])
A("| 待确认类型 | 项数 | 说明 |")
A("|-----------|-----:|------|")
for k, v in pend_groups.items():
    n = sum(1 for r in data if k in r["pending"])
    A("| %s | %d | %s |" % (k, n, v))
A("")
for k in pend_groups:
    sub = stable_sort([r for r in data if k in r["pending"]])
    if not sub:
        continue
    A("### %s（%d 项）" % (k, len(sub)))
    A("")
    A("| NCT | 公司 | 归入类别 | 药物/方案 | 适应症 | 期别 | 现状判定 | 判断依据 |")
    A("|-----|------|---------|----------|--------|------|---------|---------|")
    for r in sub:
        A("| %s | %s | %s %s | %s | %s | %s | %s | %s |" % (
            esc(r["nct"]), esc(r["company"]), r["cat"], esc(CATS[r["cat"]]),
            esc(r["drug"]), esc(r["indication"]), esc(r["phase"]),
            esc(r["scope"]), esc(basis_of(r))))
    A("")

# 六、欧洲站点但无 CTIS 登记
orphan = [r for r in data if r["has_eu"] and not r["eu_ctis_code"]]
A("---")
A("")
A("## 六、交叉核查：有欧洲站点但无 EU CTIS 登记（%d 项）" % len(orphan))
A("")
A("> 下列项目在 CT.gov 中列有欧洲国家站点，但未在当前 25 项 EU CTIS 监控清单内。")
A("> 可能原因：① 走 EudraCT 过渡通道（CTR 生效前启动）② 仅瑞士/英国/土耳其等非 EU/EEA 国 ③ 确实已在 CTIS 登记但尚未纳入本监控（需补登）。")
A("")
if orphan:
    A("| NCT | 公司 | 类别 | 药物/方案 | 适应症 | 地区构成 | 待办 |")
    A("|-----|------|------|----------|--------|---------|------|")
    for r in stable_sort(orphan):
        A("| %s | %s | %s | %s | %s | %s | 下次 CTIS 全公司扫描时重点复核 |" % (
            esc(r["nct"]), esc(r["company"]), r["cat"], esc(r["drug"]),
            esc(r["indication"]), esc(r["geo_desc"])))
else:
    A("*无。*")
A("")

# 七、数据说明
A("---")
A("")
A("## 七、数据说明与维护")
A("")
A("| 项 | 内容 |")
A("|----|------|")
A("| 分类引擎 | `classify_v2_2026-08-30.py`（v%s，读 `taxonomy_result_*.json` → 输出 `taxonomy_v2_*.json` / `.csv`） |" % VERSION)
A("| 上游引擎 | `classify_2026-08-30.py`（四维判定：发起方/阶段/注册类型/地域） |")
A("| 报告生成器 | `build_pipeline_report_2026-08-30.py` |")
A("| 基线文件 | `clinical_trials_monitor.md`（唯一权威，六类结果不改变其章节结构） |")
A("| 数据源 | CT.gov API v2（权威 overallStatus / lastUpdatePostDate / locations）；EU CTIS 官方公开 API（发现登记）；ctis.eu 详情页（逐国双维度，⚠️ 可靠性风险） |")
A("| 排序规则 | 组内按 Last Update Posted 由近到远（倒序），同 LU 按 NCT 升序 |")
A("| 扩容方式 | 新公司在 `classify_2026-08-30.py` 的 `COMPANY_KW` 登记后依次重跑：`parse_rows.py` → `classify_*.py` → `classify_v2_*.py` → `build_pipeline_report_*.py`，六类规则无需改动 |")
A("")
A("**已知局限**")
A("")
A("1. `locations` 未填的 18 项地域为兜底推断，需人工核实；")
A("2. IIT 三期（14 项）的注册属性无法从 CT.gov 判出，需查试验方案或企业公告；")
A("3. ctis.eu 逐国表存在列截断/错位/互换风险，EU 章节关键结论建议以 CTIS 官方页面复核；")
A("4. 本报告为静态快照，CT.gov 状态与 LU 的周度变化由 `monitor_run_2026-08-17.py` 负责。")
A("")

io.open(OUT, "w", encoding="utf-8").write("\n".join(L))
print("[OK] 报告已生成：%s" % OUT)

# --- 附加产出：秒开 HTML（表格懒加载，避免 md 预览全表展开导致布局卡顿） ---
try:
    import sys, subprocess
    HTML_OUT = OUT[:-3] + ".html"
    subprocess.run([sys.executable, os.path.join(BASE, "md_to_html_fast.py"), OUT, HTML_OUT],
                   check=False)
except Exception as _e:  # HTML 是增强产物，失败不影响 md 基线
    print("     [warn] HTML 产出跳过：%s" % _e)

print("     分类 %d 项 | EU CTIS %d 项 | 待确认 %d 项 | 欧洲无登记 %d 项" % (
    len(data), tot_eu, sum(1 for r in data if r["pending"]), len(orphan)))
