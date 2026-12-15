# [biotech-clinical-monitor 参考实现] 监控报告生成器参考实现（884 行，7 处硬编码路径需按部署调整）
# 来源：2026-05-12-task-2 实战工作区迁移；日期/路径类硬编码需按部署环境调整。

# -*- coding: utf-8 -*-
"""生成统一格式的最终监控报告（满足 5 项格式要求）：
1) CT.gov 明细表中「当期有变更」行高亮（🔴 + 加粗）
2) 亚盛 lisaftoclax 扩展组已并入既有表（Phase 3 / Early Phase / IIT），所有明细表含「申办方」列
3) 映恩生物(DualityBio) 16 项逐行明细（格式同亚盛/康方）
4) EU CTIS 统一格式：每家公司均含「按CTIS编号汇总表」+「按国家明细表」
5) 明细表列：基线状态（英文）/ 当前LU / 实际开始时间 / 预期读出时间 / 预计招募 / 主要临床终点 / 申办方 / 对照组 / 🔴 标记
"""
import re, json

DATA = r"<WORKDIR>\ctgov_monitor_data_2026-09-02.json"
MD   = r"<WORKDIR>\clinical_trials_monitor.md"
OUT  = r"<WORKDIR>\clinical_trials_report_2026-09-02.md"
TAX  = r"<WORKDIR>\taxonomy_v2_2026-09-02.json"
ATTRS = r"<WORKDIR>\ctgov_attrs_2026-09-02.json"

d = json.load(open(DATA, encoding="utf-8"))
records = d["all"]
changes = d["changes"]
dist = d["status_dist"]
gen = d["generated"]

# CT.gov 静态属性（enrollment 等）从 ctgov_attrs_{date}.json 取
ATTRS_ALL = json.load(open(ATTRS, encoding="utf-8"))
ENROLL_MAP = {nct: ATTRS_ALL[nct].get("enroll") for nct in ATTRS_ALL}

STATUS_CN = {
    "RECRUITING": "招募中", "NOT_YET_RECRUITING": "尚未招募",
    "ACTIVE_NOT_RECRUITING": "活跃未招募", "UNKNOWN": "未知",
    "ENROLLING_BY_INVITATION": "邀请入组", "SUSPENDED": "暂停",
    "WITHDRAWN": "撤回", "COMPLETED": "已完成", "TERMINATED": "已终止",
}

def company_of(g):
    if g.startswith("三"): return "康方生物"
    if g.startswith("四"): return "再鼎医药"
    if g.startswith("五") or "映恩" in g or "DualityBio" in g: return "映恩生物"
    if g.startswith("六") or "维立志" in g or "Leads" in g: return "维立志博"
    if g.startswith("一") or g.startswith("Phase"): return "亚盛医药"
    if g.startswith("七") or "复宏汉霖" in g or "Henlius" in g: return "复宏汉霖"
    return "其他"

def fmt_status(s):
    return STATUS_CN.get(s, s)

def fmt_start(d, t):
    """实际开始时间 / 预期读出时间：显示日期 + (估/实) 后缀"""
    if not d:
        return "—"
    s = d
    if t == "ESTIMATED":
        s += " (估)"
    elif t == "ACTUAL":
        s += " (实)"
    return s

def fmt_po(p):
    """主要临床终点：超长截断"""
    if not p:
        return "—"
    p = p.strip()
    return p if len(p) <= 60 else p[:60] + "…"

def fmt_enroll(n):
    """预计招募人数。CT.gov `enrollmentCount` 字段；缺失以 — 留白。"""
    if n is None or n == "" or n == 0:
        return "—"
    return f"{n:,}"

CTRL_ARM_TYPES = {"ACTIVE_COMPARATOR", "PLACEBO_COMPARATOR", "SHAM_COMPARATOR", "NO_INTERVENTION"}

def _norm_placebo(s):
    """安慰剂及剂型变体统一归一化（Placebo Injection / Placebo Infusion / Placebo Control 等）。"""
    t = s.strip()
    if re.fullmatch(r"(?i)placebo(\s+(injection|infusion|oral|tablet|capsule|saline|solution|"
                    r"control|comparator|iv|inf\.|inj\.))?", t):
        return "Placebo (安慰剂)"
    return t

def _clean_cmp(s):
    """清理对照组文本：去前后空白、截断分隔符后的冗余"""
    if not s:
        return ""
    r = s.strip()
    for stop in [' / ', '，', '；', '、']:
        if stop in r:
            r = r.split(stop, 1)[0].strip()
    return r

def _cmp_from_text(text):
    """一级判据：从药物/治疗描述或官方标题中按 ' vs / versus ' 抽取右侧方案。"""
    if not text:
        return ""
    m = re.search(r"\s+(?:vs|versus)\s+", text, re.I)
    if not m:
        return ""
    r = _clean_cmp(text[m.end():])
    if not r:
        return ""
    # 从标题抽取时会带上尾部从句（"T-DM1 in Breast Cancer" / "Placebo as First-line ..."），
    # 截断到首个从句介词；"of" 不在其列，否则会误伤 "Standard of Care" / "Choice of Chemotherapy"
    m2 = re.search(r"\s+(?:in|for|as|among)\s+", r, re.I)
    if m2 and len(r[:m2.start()].strip()) >= 2:
        r = r[:m2.start()].strip()
    return _norm_placebo(r)

def _cmp_from_arms(arm_groups, drug=""):
    """二级判据（权威）：CT.gov `armGroups.type` 为对照臂类型时取该臂用药。
    做法：对照臂干预集 − 试验臂干预集 = 真正的对照成分（自动剔除共享骨干药，
    如 NCT06389292 两臂都用 Azacitidine，差集只剩 Placebo）。

    ⚠️ 两种 CT.gov 数据质量问题必须兜底：
      a) 两臂都被标成 ACTIVE_COMPARATOR（NCT06104566 实证）→ 无「非对照臂」可用。
         处理：以「干预描述最长」的臂作为试验臂代理，其余作对照臂。
      b) 对照药是试验臂药名的子串（"BTK inhibitor" ⊂ "lisaftoclax +BTK inhibitor"）
         → 差集需按子串包含剔除，非仅字符串相等。
    """
    if not arm_groups:
        return ""
    ctrl_ivs, exp_ivs = [], []
    arms_with_ivs = [g for g in arm_groups if [i for i in (g.get("ivs") or []) if i]]
    non_ctrl = [g for g in arms_with_ivs if g.get("type") not in CTRL_ARM_TYPES]
    ctrl_arms = [g for g in arms_with_ivs if g.get("type") in CTRL_ARM_TYPES]

    if ctrl_arms and non_ctrl:
        for g in ctrl_arms:
            ctrl_ivs.extend(i for i in g["ivs"] if i)
        for g in non_ctrl:
            exp_ivs.extend(i for i in g["ivs"] if i)
    elif ctrl_arms and not non_ctrl and len(ctrl_arms) >= 2:
        # 仅当「全部臂都被标成对照臂类型」时才取最长臂作试验臂代理。
        # 🔴 反之若全部臂都是非对照型（Ph1 剂量爬坡多队列 / 双臂探索），说明本就无对照臂，
        #    必须返回空——否则会凭空造出「对照药」，把单臂试验污染成有对照。
        ranked = sorted(ctrl_arms, key=lambda g: max(len(i) for i in g["ivs"]), reverse=True)
        exp_ivs = [i for i in ranked[0]["ivs"] if i]
        for g in ranked[1:]:
            ctrl_ivs.extend(i for i in g["ivs"] if i)
    else:
        return ""

    if not ctrl_ivs:
        return ""
    # 🔑 差集只做「精确匹配」剔除共享骨干药，不能用子串包含：
    #    NCT07651176 的试验臂叫 "Lisaftoclax+daunorubicin+cytarabine"，恰好包含对照臂
    #    "Daunorubicin+cytarabine"，子串规则会把真正的对照药误删（2026-09-01 实证）。
    exp_set = set(exp_ivs)
    diff = [i for i in ctrl_ivs if i not in exp_set]

    if not diff:
        # 对照臂没有独有成分：按臂类型/臂标签兜底识别
        if any(g.get("type") == "PLACEBO_COMPARATOR" for g in ctrl_arms):
            return "Placebo (安慰剂)"
        if any(g.get("type") == "SHAM_COMPARATOR" for g in ctrl_arms):
            return "Sham (假处理)"
        if any(g.get("type") == "NO_INTERVENTION" for g in ctrl_arms):
            return "无干预（观察）"
        for g in ctrl_arms:                      # 臂标签本身即方案名（如 "Arm C: Daunorubicin+cytarabine"）
            lab = (g.get("label") or "").strip()
            if lab and not re.fullmatch(r"(?i)(arm|cohort|group|part|dose|stage)\s*[\w\-\.]*", lab):
                return _clean_cmp(re.sub(r"(?i)^arm\s+[\w\d]+\s*[:：]\s*", "", lab))
        return ""
    use = diff
    # 去重保序
    seen, uniq = set(), []
    for i in use:
        if i not in seen:
            seen.add(i); uniq.append(i)
    txt = _clean_cmp(" + ".join(uniq))
    if not txt:
        return ""
    # 干预名有时是整段给药方案描述（NCT07772557 实证：SOX 方案剂量表塞进 interventionName），
    # 长度超阈值时改用臂标签展示（"Standard Treatment Group"），更可读且不失准。
    if len(txt) > 60:
        for g in ctrl_arms:
            lab = (g.get("label") or "").strip()
            if lab and not re.fullmatch(r"(?i)(arm|cohort|group|part|dose|stage)\s*[\w\-\.]*", lab):
                return _norm_placebo(_clean_cmp(lab))
        return _norm_placebo(txt[:60] + "…")
    return _norm_placebo(txt)

def extract_comparator(drug, nct=""):
    """对照组用药方案 —— 三级判据（2026-09-01 修订，判据优先级：文本 → 臂类型 → 标题）：
    ① 药物/治疗字段含 'vs / versus' → 右侧方案
    ② 官方标题含 'vs / versus' → 右侧方案
    ③ CT.gov `armGroups.type` ∈ {ACTIVE/PLACEBO/SHAM_COMPARATOR, NO_INTERVENTION}
       → 该臂用药（差集法剔除共享骨干药；两臂同类型时按干预长度定试验臂代理）
    均无 → '—'（单臂早期/IIT 无对照设计）

    🔑 为什么「臂类型」优先于「标题」：标题 vs 抽取会带上冗长后缀，而 armGroups 是
    CT.gov 的结构化权威字段；只有 arms 缺失/无法判定时才退回标题。
    """
    c = _cmp_from_text(drug)
    if c:
        return _trunc(c)
    a = ATTRS_ALL.get(nct) if nct else None
    if a:
        c = _cmp_from_arms(a.get("arm_groups") or [], drug)
        if c:
            return _trunc(c)
        c = _cmp_from_text(a.get("title", ""))
        if c:
            return _trunc(c)
    return "—"

def _trunc(s, n=60):
    s = (s or "").strip()
    return s if len(s) <= n else s[:n] + "…"

COMPANY_SPONSOR = {
    "亚盛医药": "Ascentage Pharma",
    "康方生物": "Akeso (康方)",
    "再鼎医药": "Zai Lab (再鼎)",
    "映恩生物": "DualityBio / BioNTech",
    "维立志博": "Nanjing Leads Biolabs (维立志博)",
    "复宏汉霖": "Shanghai Henlius Biotech",
}

# ============ EU CTIS 数据 ============
# 亚盛：从 monitor.md 第二章解析国家明细；汇总表硬编码（双维度汇总表）
def parse_ascentage_eu(md_path):
    lines = open(md_path, encoding="utf-8").read().splitlines()
    trials, cur, in_two = {}, None, False
    for ln in lines:
        if ln.startswith("## 二"): in_two = True; continue
        if ln.startswith("## 三"): in_two = False
        if not in_two: continue
        if ln.startswith("### "):
            cur = None
            continue
        if ln.startswith("#### "):
            m = re.match(r"####\s+([\d-]+)\s+—\s+(.+?)\s*↔\s*(NCT\d+)", ln)
            if m:
                cur = {"ct": m.group(1), "code": m.group(2), "nct": m.group(3), "rows": []}
                trials[m.group(1)] = cur
            continue
        if cur is None: continue
        if ln.strip().startswith("|"):
            cols = [c.strip() for c in ln.strip().strip("|").split("|")]
            if len(cols) < 6: continue
            if cols[0].startswith("国家") or set(cols[0]) <= set("-: "): continue
            if "合计" in cols[0]: continue
            cur["rows"].append((cols[0], cols[1], cols[2], cols[3], cols[4], cols[5]))
    return trials

asp_eu = parse_ascentage_eu(MD)

def norm_ctis(s):
    """归一化 CTIS 编号：去除 🆕 前缀与首尾空白，用于脚本键与权威表键对齐"""
    return s.strip().lstrip("🆕").strip()

def parse_eu_master(md_path):
    """解析 monitor.md 中『EU CTIS 适应症/方案权威表』作为唯一数据源。
    返回 {归一化CTIS: {code, nct, indication, regimen, company}}"""
    lines = open(md_path, encoding="utf-8").read().splitlines()
    rows, in_sec = {}, False
    for ln in lines:
        if ln.startswith("## ") and "EU CTIS 适应症/方案权威表" in ln:
            in_sec = True
            continue
        if in_sec and ln.startswith("## "):
            break
        if not in_sec:
            continue
        if not ln.strip().startswith("|"):
            continue
        cols = [c.strip() for c in ln.strip().strip("|").split("|")]
        if len(cols) < 6:
            continue
        if cols[0] == "CTIS编号" or set(cols[0]) <= set("-: "):
            continue
        ct = norm_ctis(cols[0])
        rows[ct] = {"code": cols[1], "nct": cols[2],
                    "indication": cols[3], "regimen": cols[4], "company": cols[5]}
    return rows

# 亚盛 EU 汇总（来自 monitor.md 双维度汇总表；适应症/用药方案稍后被权威表覆盖）
asp_eu_summary = [
    ("2023-508005-24-00","GLORA","NCT06104566","CLL/SLL（Ph3，全球）","Lisaftoclax(APG-2575) + BTK 抑制剂","11","73","11","9","2 (DE,HU)","德国/匈牙利recruiting但Recruitment Start空白"),
    ("2024-514084-26-00","GLORA-2","NCT06319456","新诊断 CLL/SLL（Ph3）","Lisaftoclax + Acalabrutinib vs 免疫化疗","3","10","2","1","2 (ES,BG)","Spain Recruitment空白；⚠️保加利亚疑似终止(需确认)"),
    ("2024-516436-10-00","GLORA-3","NCT06389292","新诊断急性髓系白血病 (AML, Ph3 Pivotal)","Lisaftoclax + Azacitidine vs 安慰剂+阿扎","3","10","1","1","2 (IT,PL)","🆕 西班牙ES Trial 2026-06-18 / Recruit 2026-06-29；IT/PL仍pending"),
    ("2024-517247-31-00","GLORA-4","NCT06641414","高危骨髓增生异常综合征 (HR-MDS, Ph3)","Lisaftoclax + Azacitidine vs 安慰剂+Azacitidine","13","93","13","10","3 (FI,SE,NO)","🔧 2026-08-30 列互换纠正：FI/SE 2026-06-15 实为 Trial start（试验启动 13/13 全填齐），北欧三国 Recruit 均空白；站点 92→93（FI 2→3）"),
    ("2024-511496-14-00","POLARIS-1","NCT06051409","新诊断 Ph+ ALL（Ph3）","Olverembatinib(HQP1351) vs 研究者选择 TKI","9","44","3","2","6+1终止","🆕 第9国DE已识别；FR/ES双维度2026-05启动；BG已终止"),
    ("2024-511495-32-00","POLARIS-2","NCT06423911","慢性期慢性髓系白血病 (CP-CML, Ph3)","Olverembatinib(HQP1351) vs Bosutinib","6","56","6","5","1 (DE)","🆕 法国Recruit=2026-06-01；仅剩德国空白"),
]

# 康方 EU：硬编码（akeso_eu，国家行格式 country,status,ts,rs,plan,site）
akeso_eu = {
 "2025-524623-50-00": {
   "code":"RMC-APEX-103","nct":"NCT07397338","sponsor":"Revolution Medicines Inc.","phase":"I/II",
   "title":"RAS(ON)抑制剂 + Ivonescimab 实体瘤",
   "indication":"RAS(ON)突变实体瘤","regimen":"RAS(ON)抑制剂 + Ivonescimab(AK112)",
   "rows":[("Belgium BE","Authorised, recruitment pending","未提供","未提供","22","6"),
     ("France FR","Authorised, recruitment pending","未提供","未提供","48","14"),
     ("Germany DE","Authorised, recruitment pending","未提供","未提供","28","6"),
     ("Greece GR","Authorised, recruitment pending","未提供","未提供","14","3"),
     ("Ireland IE","Authorised, recruitment pending","未提供","未提供","11","2"),
     ("Italy IT","Authorised, recruitment pending","未提供","未提供","48","13"),
     ("Poland PL","Authorised, recruitment pending","未提供","未提供","14","4"),
     ("Spain ES","Authorised, recruitment pending","未提供","未提供","48","12"),
     ("Sweden SE","Authorised, recruitment pending","未提供","未提供","19","3")],
   "note":"9 国全部 Authorised, recruitment pending；双维度均空白 → 重点监控空白国后续 Trial start 填日期。初始决策日 2026-06-30。🔔 2026-08-29 首次检出意大利 IT 转 Ongoing, recruiting（Trial 2026-08-10 / Recruit 2026-08-21，相差 11 天符合逻辑），余 8 国仍 pending；⚠️ 单周 WebFetch 仅 IT 入 Country Notifications 表、逐国站点数未交叉验证（三证不全），本周不落盘，标注待 CTIS 官方页面确认。"},
 "2025-522996-27-00": {
   "code":"GORTEC 2024-04","nct":"NCT07264075","sponsor":"GORTEC (法国学术)","phase":"III",
   "title":"Ivonescimab±Ligufalimab vs Pembrolizumab 一线复发/转移性头颈鳞癌",
   "indication":"一线复发/转移性头颈鳞癌","regimen":"Ivonescimab(AK112) ± Ligufalimab(AK117) vs Pembrolizumab",
   "rows":[("France FR","Ongoing, recruiting","2026-05-05","2026-05-28","—","—"),
     ("Belgium BE","Authorised, recruitment pending","未提供","未提供","—","—"),
     ("Spain ES","Authorised, recruitment pending","未提供","未提供","—","—")],
   "note":"✅ 法国 Trial start=2026-05-05 / Recruitment start=2026-05-28 经 2026-08-29 ctis.eu 抓取确认（消除此前「空白/列混淆待确认」歧义）；BE/ES 仍 Authorised, recruitment pending。双维度法国均已填。"},
 "2025-521587-35-00": {
   "code":"SMT112-3005 HARMONi-GI3","nct":"NCT07228832","sponsor":"Summit Therapeutics Inc.","phase":"III",
   "title":"Ivonescimab+FOLFOX vs Bev+FOLFOX 一线转移性结直肠癌",
   "indication":"一线转移性结直肠癌","regimen":"Ivonescimab(AK112)+FOLFOX vs Bev+FOLFOX",
   "rows":[("Belgium BE","Ongoing, recruiting","2026-06-03","2026-08-06","—","—"),
     ("Czechia CZ","Ongoing, recruiting","2026-06-11","2026-06-15","—","—"),
     ("France FR","Ongoing, recruiting","2026-06-04","2026-06-12","—","—"),
     ("Germany DE","Ongoing, recruiting","2026-06-09","2026-07-07","—","—"),
     ("Hungary HU","Ongoing, recruiting","2026-08-04","2026-08-18","—","—"),
     ("Italy IT","Ongoing, recruiting","2026-06-22","2026-07-15","—","—"),
     ("Poland PL","Ongoing, recruiting","2026-06-08","2026-06-11","—","—"),
     ("Spain ES","Ongoing, recruiting","2026-06-09","2026-06-11","—","—")],
   "note":"8 国全部已启动入组（EU 整体 2026-06-03 启动）。🟢 2026-08-29 匈牙利 HU 入组启动补全：Trial 2026-08-04 / Recruitment start 空白→2026-08-18，8 国 Recruitment start 全部填齐，EU 入组维度完成。双维度最完整."},
 "2025-520694-39-00": {
   "code":"UC-GIG-2411 GRACIE","nct":"NCT06846346","sponsor":"Unicancer (法国)","phase":"II",
   "title":"Ivonescimab + 化疗 晚期/转移性胃及胃食管腺癌",
   "indication":"晚期/转移性胃及胃食管腺癌","regimen":"Ivonescimab(AK112) + 化疗",
   "rows":[("France FR","Ongoing, recruiting","2025-10-24","⚠️ 空白(推断同Trial)","17","—")],
   "note":"仅法国。Trial start=2025-10-24 已填；Recruitment start 官方列空白（状态 Ongoing, recruiting）。"},
 "2024-519052-82-00": {
   "code":"IFCT-2403 BI-MAPS","nct":"NCT06840834","sponsor":"IFCT (法语区胸科肿瘤协组)","phase":"II",
   "title":"Ivonescimab 单药 既往免疫+化疗后复发胸膜间皮瘤",
   "indication":"既往免疫+化疗后复发胸膜间皮瘤","regimen":"Ivonescimab(AK112) 单药",
   "rows":[("France FR","Ongoing, recruiting","2025-06-30","2025-06-30","21","38")],
   "note":"仅法国。Trial start 与 Recruitment start 同为 2025-06-30，双维度均已填，最完整。"},
 "2024-515875-36-00": {
   "code":"UC-GIG-2404 SEVILLA","nct":"NCT06529718","sponsor":"Unicancer (法国)","phase":"II",
   "title":"Ivonescimab vs FOLFOX 晚期胆道癌",
   "indication":"晚期胆道癌","regimen":"Ivonescimab(AK112) vs FOLFOX",
   "rows":[("France FR","Ongoing, recruiting","2025-08-18","⚠️ 空白(推断同Trial)","40","—")],
   "note":"仅法国。Trial start=2025-08-18 已填；Recruitment start 官方列空白（状态 Ongoing, recruiting）。"},
 "2024-513087-26-00": {
   "code":"SMT112-3003 HARMONi-3","nct":"NCT05899608","sponsor":"Summit Therapeutics Inc.","phase":"III",
   "title":"Ivonescimab + 化疗 vs Pembrolizumab + 化疗 一线转移性 NSCLC (HARMONi-3)",
   "indication":"一线转移性非小细胞肺癌 (NSCLC)","regimen":"Ivonescimab(AK112) + 化疗 vs Pembrolizumab + 化疗",
   "rows":[("Belgium BE","Ongoing, recruitment ended","2025-09-25","2025-11-13","—","5"),
     ("France FR","Ongoing, recruitment ended","2024-11-18","2024-12-06","—","5"),
     ("Germany DE","Ongoing, recruitment ended","2024-12-03","2025-02-05","—","5"),
     ("Greece GR","Ongoing, recruitment ended","2024-09-24","2024-10-29","—","5"),
     ("Ireland IE","Ongoing, recruitment ended","2024-10-18","2024-11-29","—","5"),
     ("Italy IT","Ongoing, recruitment ended","2025-03-04","2025-04-04","—","5"),
     ("Poland PL","Ongoing, recruitment ended","2024-12-03","2025-01-28","—","5"),
     ("Spain ES","Ongoing, recruitment ended","2024-09-10","2024-09-23","—","5"),
     ("Sweden SE","Ongoing, recruitment ended","2025-05-26","2025-06-25","—","5")],
   "note":"🔴 **2026-08-30 重新纳入（纠正 08-14 误剔除）**：2026-08-14 检索时误判为「已结束」，经 ctis.eu 详情页复核实为 **Ongoing, recruitment ended**（招募已结束、试验进行中）。**9 国 85 站点 —— 本监控 EU footprint 最大项**；EU 计划 724 例、全球 1,663 例；EU 整体启动 2024-09-10 = 西班牙 Trial start（首个启动成员国），初始决策日 2024-08-16（后续决策 2025-05-28）。**双维度 9/9 全部填齐、无空白国**，9 国 Recruitment end 统一为 2026-06-15。↔ 三-B NCT05899608（CT.gov RECRUITING）。⚠️ **站点数两源冲突**：详情页 EU 合计 85 站点，而 CTIS 官方 API trialCountries 显示 9 国各 5（=45，疑为早期快照），逐国分布待官方页面核实（未达三证，表中暂记 API 值）。监控价值已由「入组启动」转为「读出/终止节点」。"},
 "2023-504434-22-00": {
   "code":"AK112-301","nct":"NCT06396065","sponsor":"Summit Therapeutics Inc.","phase":"III",
   "title":"Ivonescimab 或安慰剂 + 培美曲塞/卡铂 — EGFR-TKI 失败后 EGFR 突变非鳞状 NSCLC",
   "indication":"EGFR-TKI 失败后 EGFR 突变局部晚期/转移性非鳞状 NSCLC","regimen":"Ivonescimab(AK112) 或安慰剂 + 培美曲塞/卡铂",
   "rows":[("France FR","Ongoing, recruitment ended","2024-01-22","2024-02-22","—","5"),
     ("Italy IT","Ongoing, recruitment ended","2024-01-18","2024-02-28","—","5"),
     ("Spain ES","Ended","2023-10-03","2023-11-02","—","13")],
   "note":"🔴 **2026-08-30 重新纳入（纠正 08-14 误剔除）**：同样误判为「已结束」，实为 **Ongoing, recruitment ended**。3 国 23 站点（FR5/IT5/ES13）；EU 整体启动 2023-10-03 = 西班牙 Trial start，初始决策日 2023-07-24（后续 2023-10-26）。**双维度 3/3 全部填齐**：FR Recruitment end 2024-08-20、IT 2024-09-26、ES 2024-09-19；西班牙 Trial end 2026-06-19（状态 Ended），FR/IT 仍 Ongoing。↔ 三-B NCT06396065（CT.gov **ACTIVE_NOT_RECRUITING**，与 CTIS recruitment ended 状态自洽 ✓）。监控价值转为「读出节点」。"},
 "🆕 2025-524591-30-00": {
   "code":"AK104-22S","nct":"NCT06984718","sponsor":"Akeso Biopharma Co., Ltd.","phase":"II",
   "title":"Cadonilimab (AK104) + Lenvatinib vs Lenvatinib 既往 Atezolizumab+Bevacizumab 治疗后进展的晚期 HCC（二线 HCC · 全球注册 Ph2）",
   "indication":"晚期肝细胞癌(HCC)二线(既往Atezo+Bev进展后)","regimen":"Cadonilimab(AK104) + Lenvatinib vs Lenvatinib",
   "rows":[("🔧 France FR","Authorised, recruitment pending","⚠️ 空白","⚠️ 空白","15","5"),
     ("🔧 Italy IT","Authorised, recruitment pending","⚠️ 空白","⚠️ 空白","7","6"),
     ("Poland PL","Authorised, recruitment pending","⚠️ 空白","⚠️ 空白","7","2"),
     ("🔧 Spain ES","Authorised, recruitment pending","⚠️ 空白","⚠️ 空白","8","4")],
   "note":"🔧 **2026-08-26 基线校正（国家范围 1→4）**：2026-08-19 初始基线源于用户局部截图，仅捕获波兰 1 国；本次 ctis.eu 官方页面抓取确认 EU/EEA 实为 **4 国 17 站点** — 法国FR(15例/5站点)、意大利IT(7例/6站点)、波兰PL(7例/2站点)、西班牙ES(8例/4站点)，另 RoW(中国/美国) 计划 83 例。初始决策日 2026-08-19，法国申请结论日 2026-08-14/18。四国状态均为 Authorised, recruitment pending，**Trial start / Recruitment start 双维度全部空白**（与 08-19 基线一致，无入组进展）。判定为基线补全而非新增国家扩展（决策日与授权日同期）。持续监控首个国家 Trial start 填日期。"},
}

# 映恩 EU：来自 2026-08-14 ctis.eu 抓取（国家行格式 country,status,sites,planned,ts,rs）
db_eu = {
 "2023-507525-42-00": {
   "code":"BNT323-01","nct":"NCT06340568","sponsor":"BioNTech + DualityBio","phase":"III",
   "title":"BNT323/DB-1303 复发性子宫内膜癌 (Ph3)",
   "indication":"复发性子宫内膜癌","regimen":"BNT323/DB-1303 vs 化疗(多柔比星/紫杉醇/多西他赛)",
   "rows":[("Belgium BE","Ongoing, recruiting","11","20","2026-03-13","2026-03-13"),
     ("Czechia CZ","Ongoing, recruiting","6","13","2026-04-17","2026-04-17"),
     ("Denmark DK","Ongoing, recruiting","5","12","2025-12-29","2025-12-29"),
     ("Finland FI","Ongoing, recruiting","4","9","2026-06-01","2026-06-01"),
     ("France FR","Ongoing, recruiting","9","20","2025-12-23","2025-12-23"),
     ("Greece GR","Ongoing, recruiting","5","11","2026-04-02","2026-04-02"),
     ("Hungary HU","Ongoing, recruiting","5","11","2026-07-28","2026-07-28"),
     ("Italy IT","Ongoing, recruiting","13","22","2026-02-27","2026-02-27"),
     ("Netherlands NL","Ongoing, recruiting","2","7","2026-02-23","2026-02-23"),
     ("Norway NO","Ongoing, recruiting","2","12","2026-06-09","2026-06-09"),
     ("Poland PL","Ongoing, recruiting","4","9","2026-05-06","2026-05-06"),
     ("Spain ES","Ongoing, recruiting","14","24","2026-04-09","2026-04-09"),
     ("Sweden SE","Ongoing, recruiting","3","7","2026-03-13","2026-03-13"),
     ("Austria AT","Authorised, recruitment pending","4","18","⚠️ 空白","⚠️ 空白"),
     ("Germany DE","Authorised, recruitment pending","9","30","⚠️ 空白","⚠️ 空白")],
   "note":"15国(13已启动 + AT/DE待启动)。EU合计96站点/225计划入组。Recruit维度最前置监控重点：AT/DE两国Recruitment Start空白。"},
 "2024-517979-20-00": {
   "code":"BNT323-03","nct":"NCT06827236","sponsor":"BioNTech + DualityBio","phase":"I/II",
   "title":"BNT323 + BNT327 晚期乳腺癌",
   "indication":"晚期乳腺癌","regimen":"BNT323 + BNT327",
   "rows":[("France FR","Ongoing, recruiting","5","20","2026-03-04","2026-03-04"),
     ("Italy IT","Ongoing, recruiting","5","17","2026-06-25","2026-06-25"),
     ("Spain ES","Ongoing, recruiting","9","58","2026-05-25","2026-07-24")],
   "note":"3国全已入组。西班牙Recruitment Start=2026-07-24最晚，为入组维度最新进展。"},
 "2025-523895-22-00": {
   "code":"DB-1311-201","nct":"NCT06892548","sponsor":"BioNTech + DualityBio","phase":"I/II",
   "title":"BNT324 + BNT327 晚期肺癌",
   "indication":"晚期肺癌","regimen":"BNT324 + BNT327",
   "rows":[("France FR","Authorised, recruitment pending","7","17","⚠️ 空白","⚠️ 空白"),
     ("Germany DE","Authorised, recruitment pending","2","15","⚠️ 空白","⚠️ 空白"),
     ("Italy IT","Authorised, recruitment pending","8","25","⚠️ 空白","⚠️ 空白"),
     ("Poland PL","Authorised, recruitment pending","1","19","⚠️ 空白","⚠️ 空白"),
     ("Spain ES","Authorised, recruitment pending","5","26","⚠️ 空白","⚠️ 空白")],
   "note":"5国全pending，入组维度最前置监控重点（FR/DE/IT/PL/ES）。"},
 "2023-507333-17-00": {
   "code":"DYNASTY-Breast02","nct":"NCT06018337","sponsor":"DualityBio + BioNTech","phase":"III",
   "title":"DB-1303 vs 化疗 HER2-low HR+ mBC",
   "indication":"HER2-low HR+ 转移性乳腺癌","regimen":"DB-1303 vs 化疗",
   "rows":[],
   "note":"EU 招募已结束(Ended)。ctis.eu 详情页被内容过滤器拦截，无逐国明细；7国EU注册(Ended)。"},
}

# 再鼎 EU：来源于 ctis.eu 检索（2024-514446-36-00 已确认；2025-522818-23-00 由 EudraCT 2025-522818-23 映射，待 CTIS 官方确认）
zai_eu = {
 "2024-514446-36-00": {
   "code":"ZL-1310-001","nct":"NCT06179069","sponsor":"Zai Lab (US) LLC","phase":"I",
   "title":"ZL-1310 (DLL3 ADC) 单药 ± Atezolizumab ± 卡铂",
   "indication":"小细胞肺癌 (SCLC, FIH)","regimen":"ZL-1310 (DLL3 ADC) ± Atezolizumab ± 卡铂",
   "rows":[("Spain ES","Ongoing, recruiting","2024-11-21","2024-11-27","80","11")],
   "note":"仅西班牙1国11站点(Trial start 2024-11-21 / Recruitment start 2024-11-27 均已填，双维度完整)；另 RoW(US/China)89例。初始决策日 2024-10-31。"},
 "2025-522888-15-00": {
   "code":"DeLphi-313 (Protocol 20250114)","nct":"NCT07531095","sponsor":"Amgen Inc.","phase":"Ib",
   "title":"Tarlatamab + ZL-1310 ± 抗PD-L1 小细胞肺癌 (Ph1b)",
   "indication":"小细胞肺癌 (SCLC, Ph1b)","regimen":"Tarlatamab + ZL-1310 (DLL3 ADC) ± 抗PD-L1",
   "rows":[("Belgium BE","Ongoing, recruiting","2026-06-05","2026-06-22","9","3"),
     ("France FR","Ongoing, recruiting","2026-06-25","2026-08-03","11","3"),
     ("Germany DE","Ongoing, recruiting","2026-05-27","2026-08-03","11","3"),
     ("Poland PL","Ongoing, recruiting","2026-06-18","2026-07-24","10","3"),
     ("Spain ES","Ongoing, recruiting","2026-06-05","2026-06-12","12","5")],
   "note":"🆕 **2026-08-30 新增（再鼎 EU CTIS 第 3 项）**：经 EU CTIS 官方 API 扫描检出的全新登记，**Ongoing, recruiting**；**5 国 17 站点**（BE3/FR3/DE3/PL3/ES5），EU 计划 53 例 + RoW(土耳其/澳大利亚/韩国/美国/瑞士) 107 例 = 160；EU 整体启动 **2026-05-27** = 德国 Trial start（与官方 API startDateEU 完全吻合 ✓），初始决策日 2026-05-05（参考成员国比利时，2026-05-04 结论 Acceptable）。**双维度 5/5 全部填齐、无空白国**：BE 06-05→06-22（17 天）、FR 06-25→08-03（39 天）、DE 05-27→08-03（68 天）、PL 06-18→07-24（36 天）、ES 06-05→06-12（7 天），Trial→Recruitment 先后与间隔均符合临床逻辑。**三证齐全（①逐国站点合计 17 与详情页一致 / ②双日期顺序合理 / ③5 国 MS 状态同步为 Ongoing, recruiting）→ 当周落盘。** ↔ 四章 NCT07531095（CT.gov RECRUITING，LU 2026-08-21）。⚠️ 官方 API trialCountries 显示 5 国各 4 站点（=20），与详情页 17 冲突，判定 API 为早期快照，已按详情页 17 记录。🔑 由 Amgen 申办（tarlatamab 为其产品），但 ZL-1310 属再鼎管线，**纯 CT.gov 申办方检索（Zai Lab）会漏掉此项**——须以药物代号 ZL-1310 检索。"},
 "2025-522818-23-00": {
   "code":"DLLEVATE (ZL-1310-003)","nct":"NCT07218146","sponsor":"Zai Lab (US) LLC","phase":"III",
   "title":"ZL-1310 (DLL3 ADC) vs 研究者选择治疗",
   "indication":"复发小细胞肺癌 (ES-SCLC)","regimen":"ZL-1310 (DLL3 ADC) vs 研究者选择疗法",
   "rows":[("Netherlands NL","Authorised, recruiting","2026-06-26","⚠️ 空白","11","6"),
     ("Spain ES","Ongoing, recruiting","2026-06-30","2026-07-16","34","26"),
     ("Austria AT","Authorised, recruiting","2026-07-01","⚠️ 空白","5","3"),
     ("France FR","Authorised, recruiting","2026-07-08","⚠️ 空白","64","23"),
     ("Germany DE","Authorised, recruiting","2026-07-10","⚠️ 空白","24","15"),
     ("Poland PL","Ongoing, recruiting","2026-07-13","2026-07-17","15","11"),
     ("Belgium BE","Authorised, recruiting","2026-07-24","⚠️ 空白","27","9"),
     ("Italy IT","Authorised, recruiting","2026-07-24","⚠️ 空白","31","23"),
     ("🟢 Czechia CZ","Ongoing, recruiting","🟢 2026-08-14","🟢 2026-08-20","8","4"),
     ("Denmark DK","Authorised, recruitment pending","—","⚠️ 空白","5","2"),
     ("Greece GR","Authorised, recruitment pending","—","⚠️ 空白","10","11")],
   "note":"CTIS编号 2025-522818-23-00 已获 ctis.eu 官方确认；全球III期(480例, 2025-11-30启动, 2028-06-30主要完成)；EU/EEA 11国133站点（本次抓取逐国站点数合计 133 完全吻合基线，抓取可靠性高），计划入组234人；初始决策日 2026-06-08。🟢 **2026-08-26 新增入组启动**：捷克 CZ 由 Authorised, recruitment pending → **Ongoing, recruiting**，Trial start 空白→**2026-08-14**、Recruitment start 空白→**2026-08-20**（双日期相差 6 天，符合 Trial→Recruitment 先后逻辑，无列互换嫌疑，判定为真实入组启动）。Recruitment start 已填 2/11 → **3/11**（CZ/PL/ES）；入组空白国 9 → **8**（AT/BE/FR/DE/IT/NL 已启动试验待入组 + DK/GR 仍 recruitment pending），为持续监控重点。"},
}


# 复宏汉霖 EU：EU CTIS 官方 API 检出（2026-08-29 新增；国家行格式 country,status,ts,rs,plan,site）
henlius_eu = {
 "2024-515047-31-00": {
   "code":"HLX10-020-SCLC302","nct":"NCT05353257","sponsor":"Shanghai Henlius Biotech Inc.","phase":"III",
   "title":"Serplulimab(HLX10) + 卡铂/顺铂-依托泊苷 + 同步放疗 vs 安慰剂+化疗+放疗 — 局限期小细胞肺癌(LS-SCLC) 全球III期",
   "indication":"局限期小细胞肺癌 (LS-SCLC)","regimen":"Serplulimab(HLX10) + 卡铂/顺铂-依托泊苷 + 同步放疗 vs 安慰剂+化疗+放疗",
   "rows":[("Latvia LV","Ongoing, recruitment ended","2023-08-28","2023-08-28","8","2"),
     ("Spain ES","Ongoing, recruitment ended","2023-10-26","⚠️ 2024-10-26(疑笔误)","46","23"),
     ("Germany DE","Ongoing, recruitment ended","2023-12-07","2023-12-07","7","8"),
     ("Greece GR","Ongoing, recruitment ended","2024-02-09","2024-02-09","27","8"),
     ("Poland PL","Ongoing, recruitment ended","2024-03-11","2024-03-11","6","6"),
     ("Czechia CZ","Ongoing, recruitment ended","2024-04-09","2024-04-09","6","6"),
     ("Austria AT","Ongoing, recruitment ended","2024-04-15","2024-04-15","2","1"),
     ("Netherlands NL","Ongoing, recruitment ended","2024-04-22","2024-04-22","5","2"),
     ("Hungary HU","Ongoing, recruitment ended","2024-08-08","2024-08-08","4","3")],
   "note":"Transition trial=Yes，EudraCT 2022-002226-27；EU 9国59站点，计划入组 111+RoW 389=500（与 CTIS 完全吻合），初始决策日 2024-09-02。整体状态 **Ongoing, recruitment ended**：9 国双维度均已填齐，第三列日期 9 国统一为 2025-01-21 判为 Recruitment end（列归属待官方确认）。西班牙入组启动日 2024-10-26 与试验启动日相差整一年，疑为 CTIS 源数据笔误，待确认。监控价值已由「入组启动」转为「读出/终止节点」。"},
 "2024-516633-12-00": {
   "code":"HLX22-GC-301","nct":"NCT06532006","sponsor":"Shanghai Henlius Biotech Inc.","phase":"III",
   "title":"HLX22 + 曲妥珠单抗 + XELOX ± 帕博利珠单抗 vs 曲妥珠 + XELOX ± 帕博利珠 — HER2+ 局部晚期/转移性胃及胃食管交界癌一线",
   "indication":"HER2+ 局部晚期/转移性胃及胃食管交界癌（一线）","regimen":"HLX22 + 曲妥珠单抗 + XELOX ± 帕博利珠单抗 vs 曲妥珠 + XELOX ± 帕博利珠",
   "rows":[("Spain ES","Ongoing, recruiting","2025-06-30","2025-08-11","—","9"),
     ("Italy IT","Ongoing, recruiting","2025-06-30","2025-11-06","—","9"),
     ("Poland PL","Ongoing, recruiting","2025-07-07","2025-07-24","—","11"),
     ("Germany DE","Ongoing, recruiting","2025-07-08","2026-01-16","16","10"),
     ("Romania RO","Ongoing, recruiting","2025-08-13","2025-09-23","—","5"),
     ("Greece GR","Ongoing, recruiting","2025-12-18","2026-03-23","—","5"),
     ("Portugal PT","Ongoing, recruiting","2026-03-20","2026-03-24","—","4")],
   "note":"ES/IT Trial start 2025-06-30 == CTIS EU 整体启动日；**7 国双维度全部填齐（入组启动 7/7，无空白国）**，日期间隔 4 天~6 个月逻辑合理。🆕 **葡萄牙为 CTIS 独有**（CT.gov NCT06532006 国家列表不含 PT）→ CT.gov locations 滞后。⚠️ **站点数两源冲突**：ctis.eu 逐国合计 53 vs CTIS 官方 API trialCountries 显示 7 国各 4（=28），待官方页面核实（未达三证，暂按 53 记录）。计划入组仅德国 16 例可确认，其余待补。"},
 "2025-523803-31-00": {
   "code":"HLX43-NSCLC201","nct":"NCT06907615","sponsor":"Shanghai Henlius Biotech Inc.","phase":"II",
   "title":"HLX43（Anti-PD-L1 ADC）单药 — 晚期/转移性非小细胞肺癌(NSCLC) 全球II期",
   "indication":"晚期/转移性非小细胞肺癌 (NSCLC)","regimen":"HLX43（Anti-PD-L1 ADC）单药",
   "rows":[("Spain ES","Ongoing, recruiting","2026-04-16","2026-04-27","13","8"),
     ("Romania RO","Ongoing, recruiting","2026-04-23","2026-05-14","3","5"),
     ("Italy IT","Ongoing, recruiting","2026-04-24","2026-04-28","11","7"),
     ("France FR","Ongoing, recruiting","2026-05-07","2026-05-12","11","7"),
     ("Poland PL","Authorised, recruiting","🟢 2026-05-28","⚠️ 空白(待确认)","6","5")],
   "note":"🔴 **本轮最重要发现**：CTIS 已有 5 个 EU 国 32 站点、4 国已入组，但 **CT.gov 的 NCT06907615 国家字段只有 China + United States（0 个 EU 国）**——纯 CT.gov 监控会完全漏掉这次欧盟扩张。EU 计划入组 44 + RoW 299 = 343（与 CTIS 完全吻合），ES Trial start 2026-04-16 == CTIS EU 整体启动日。🔑 **波兰列互换判定**：抓取显示 Trial 空白 + Recruit 2026-05-28，但 2026-05-28 晚于波兰决策日 2026-05-15 且 PL 状态为 Authorised, recruiting（非 Ongoing）→ 判为 **Trial start=2026-05-28、Recruitment start 空白**，待官方确认。监控重点：波兰由 Authorised, recruiting → Ongoing, recruiting 的升级。"},
}

# ============ 单一数据源覆盖：从 monitor.md 权威表读取 indication/regimen ============
# 杜绝 build_report 硬编码与 monitor.md / CT.gov 双源不一致（2026-08-24 红框错配根因）。
EU_MASTER = parse_eu_master(MD)
if len(EU_MASTER) != 25:
    print(f"[warn] EU_MASTER 解析到 {len(EU_MASTER)} 项（预期 25），请检查 monitor.md 权威表")

for _d in (akeso_eu, db_eu, zai_eu, henlius_eu):
    for _ct, _info in _d.items():
        _m = EU_MASTER.get(norm_ctis(_ct))
        if _m:
            _info["indication"] = _m["indication"]
            _info["regimen"] = _m["regimen"]

# 亚盛按编号汇总表：覆盖适应症/用药方案（保留监控基线列 国家数/站点/日期/观察）
asp_eu_summary = [
    (r[0], r[1], r[2],
     EU_MASTER.get(norm_ctis(r[0]), {}).get("indication", r[3]),
     EU_MASTER.get(norm_ctis(r[0]), {}).get("regimen", r[4]),
     r[5], r[6], r[7], r[8], r[9], r[10])
    for r in asp_eu_summary
]

def _num(x):
    try: return int(x)
    except: return 0

BLANK = ("未提供","⚠️ 空白","—","","空白")

def is_blank(x):
    """空白判定：精确匹配 BLANK，或以「⚠️ 空白」/「空白」开头（如「⚠️ 空白(待确认)」）。"""
    v = (x or "").strip()
    if v in BLANK:
        return True
    return v.startswith("⚠️ 空白") or v.startswith("空白")

def eu_summary_rows(trials, order, kind):
    """kind: 'asp' 用汇总硬编码; 'akeso'/'db' 从 rows 计算。
    asp/db 行: (country,status,sites,planned,ts,rs)
    akeso   行: (country,status,ts,rs,plan,site)
    """
    out = []
    if kind == "asp":
        for r in order: out.append(r)
        return out
    for ct in order:
        info = trials[ct]
        rows = info["rows"]
        n = len(rows)
        if kind == "db":
            sites = sum(_num(c[2]) for c in rows)
            planned = sum(_num(c[3]) for c in rows)
            ts_filled = sum(1 for c in rows if not is_blank(c[4]))
            rs_filled = sum(1 for c in rows if not is_blank(c[5]))
        else:  # akeso
            sites = sum(_num(c[5]) for c in rows)
            planned = sum(_num(c[4]) for c in rows)
            ts_filled = sum(1 for c in rows if not is_blank(c[2]))
            rs_filled = sum(1 for c in rows if not is_blank(c[3]))
        rs_blank = n - rs_filled
        out.append((ct, info["code"], info["nct"], info.get("indication",""), info.get("regimen",""), str(n), str(sites), str(ts_filled), str(rs_filled), str(rs_blank), info.get("note","")))
    return out

def render_country_asp(rows):
    """rows=(country,status,sites,planned,ts,rs)"""
    L = ["| 国家 | 状态 | 站点数 | 计划入组 | 试验启动日 | 入组启动日 |",
         "|------|------|--------|---------|-----------|-----------|"]
    for (c,st,sites,planned,ts,rs) in rows:
        L.append(f"| {c} | {st} | {sites} | {planned} | {ts} | {rs} |")
    return L

def render_country_akeso(rows):
    """rows=(country,status,ts,rs,plan,site)"""
    L = ["| 国家 | 状态 | 试验启动日 | 入组启动日 | 计划入组 | 站点 |",
         "|------|------|----------|----------|---------|------|"]
    for (c,st,ts,rs,plan,site) in rows:
        L.append(f"| {c} | {st} | {ts} | {rs} | {plan} | {site} |")
    return L

def render_country_db(rows):
    """rows=(country,status,sites,planned,ts,rs) — DualityBio 数据格式与亚盛一致"""
    L = ["| 国家 | 状态 | 站点数 | 计划入组 | 试验启动日 | 入组启动日 |",
         "|------|------|--------|---------|-----------|-----------|"]
    for (c,st,sites,planned,ts,rs) in rows:
        L.append(f"| {c} | {st} | {sites} | {planned} | {ts} | {rs} |")
    return L

# ============ 公司分布 ============
from collections import Counter, OrderedDict
comp_counts = Counter()
comp_status = {}
comp_groups = OrderedDict()
for r in records:
    c = company_of(r["group"])
    comp_counts[c] += 1
    comp_status.setdefault(c, Counter())[r["cur_status"]] += 1
    comp_groups.setdefault(c, []).append(r["group"])

groups_order = []
for r in records:
    if r["group"] not in groups_order:
        groups_order.append(r["group"])

# 动态结论：状态变更文本
status_changes = [r for r in changes if any("状态变更" in f for f in r["flags"])]
if status_changes:
    sc_parts = []
    for r in status_changes:
        sc = next((f for f in r["flags"] if "状态变更" in f), None)
        if sc:
            sc_parts.append(f"{r['nct']}：{sc.split(': ',1)[1]}")
        else:
            sc_parts.append(f"{r['nct']}（见第一章🔔变化提醒）")
    status_change_txt = f"**{len(status_changes)} 项**（" + "；".join(sc_parts) + "）🔴"
else:
    status_change_txt = "**0 项**"

# ============ 生成报告 ============
L = []
L.append("# 临床试验监控详细报告（统一格式）— 2026-09-02\n")
L.append(f"> 生成时间：{gen}　|　数据源：ClinicalTrials.gov API v2（权威 overallStatus + Last Update Posted）+ ctis.eu（EU CTIS 双维度）")
L.append(f"> 监控列表：234 CT.gov 明细（亚盛43 + 康方135 + 再鼎11 + 映恩15 + 维立志博13 + 复宏汉霖17；2026-09-01 用户裁定新增 3 项） + EU CTIS 25 项（亚盛6 + 映恩4 + 康方9 + 再鼎3 + 复宏汉霖3）\n")

# 一、结论
L.append("## 一、本次运行结论\n")
L.append("| 维度 | 结果 |")
L.append("|------|------|")
L.append(f"| CT.gov 监控明细项 | **{d['total_ctgov_detail']}** 项（全部含逐行明细，含映恩15项） |")
lu_changes = [r for r in changes if any("Last Update" in f for f in r["flags"])]
if lu_changes:
    lu_txt = "**{0} 项** — ".format(len(lu_changes)) + "；".join(
        f"{r['nct']}: {next(f for f in r['flags'] if 'Last Update' in f)}" for r in lu_changes)
else:
    lu_txt = "**0 项**（全部当前日期 == 基线日期）"
L.append(f"| **Last Update Posted 更新** | {lu_txt} |")
L.append(f"| **状态变更** | {status_change_txt} |")
L.append("| EU CTIS 双维度 | 亚盛6 + 映恩4 + **康方9** + **再鼎3** + 复宏汉霖3，共 **25 项**（维持 2026-08-30 扩容后口径）；维立志博(Leads Biolabs) 无 EU CTIS 注册（CT.gov 13 项全活跃）。<br>**本周（2026-09-02）EU CTIS 无变化**：官方 API 标准 10 词扫描（Ascentage / Akeso / Zai Lab / DualityBio / Leads Biolabs / Henlius / ivonescimab / lisaftoclax / ZL-1310 / HLX43）共检得 **26 个唯一 CT 编号**，**基线外新登记 0 个**，**已剔除项命中 3 个（维持剔除）**：2023-504989-37-00（Not authorised）/ 2024-515654-25-00（用户剔除）/ 2022-503102-20-00（ZL-1218-001，非监控管线）。<br>🔎 **本周重点项复核（curl 直读 ctis.eu 原始 HTML，两套定位词均试过）**：① **亚盛 GLORA-4（2024-517247-31-00 ↔ NCT06641414）** —— **13 国 93 站点**（BE8/BG5/CZ4/FI3/FR13/DE9/GR7/HU1/IT13/NO4/PL6/ES19/SE1，逐国站点合计 93 与基线完全吻合）；**Trial start 13/13 全填齐**（最新三国：FI 2026-06-15 / NO 2026-08-11 / SE 2026-06-15）；**Recruitment start 10/13**（FI / NO / SE 三国仍空白，属 2026-08-30 已纠正的列互换口径）；EU 逐国计划入组合计 372 例 + RoW 131 例。三证吻合，基线维持不动。② **康方 AK104-22S（2025-524591-30-00 ↔ NCT06984718，AK104+Lenvatinib vs Lenvatinib，二线 HCC 全球注册 Ph2）** —— 该试验**尚未启动**，ctis.eu 页面不渲染 `Trial-start, recruitment-start` 表，改用 `By country` 定位确认：**4 国 17 站点**（FR 5 / IT 6 / PL 2 / ES 4），逐国计划入组 FR 15 / IT 7 / PL 7 / ES 8（**EU 合计 37**）+ RoW（中国、美国）**83** = **120 例，与 NCT06984718 的 n=120 完全吻合**（NCT↔CTIS 映射再次交叉验证成立）；四国状态均为 Authorised, recruitment pending，**Trial start / Recruitment start 双维度仍全部空白**。三证吻合，基线维持不动。<br>⚠️ **9 项有欧洲站点但无 EU CTIS 登记（待人工核对，本期无变化）**：康方 NCT07700979 / NCT06767514 / NCT07158489 / NCT07234877 / NCT07359456；再鼎 NCT07707895；复宏汉霖 NCT07160335 / NCT07477587 / NCT05346224。 |")
if changes:
    overall = f"监控列表有 {len(changes)} 项更新（变化明细见下方🔔提醒，并在明细表中以 🔴 高亮），其余稳定。"
else:
    overall = "监控列表稳定，无新发布。"
L.append(f"| 总体 | {overall} |")
L.append(f"| 🆕 本期新增/剔除监控项 | **0 项新增 / 0 项剔除**（本期无用户裁定增删，监控范围维持 **234 项**：亚盛43 / 康方135 / 再鼎11 / 映恩15 / 维立志博13 / 复宏汉霖17）。<br>📌 **上期（2026-09-01）用户裁定 +3 / −9 已落盘**：✅ 纳入 **NCT07796100**（再鼎 ZL-1310 + CPI vs SoC，一线 ES-SCLC 全球III期，n=530，暂入 C2 标「地域待确认」）、**NCT07791758**（维立志博 LBL-024 mCRC Ib/II，C4）、**NCT07795099**（亚盛管线 Lisaftoclax 兰州大学 IIT，C6）；❌ 拒绝 9 项入剔除清单（**NCT07680764**：BMS 申办 Pumitamig/BNT327——用户裁定 BNT327 为 BMS/BNT 权益管线与映恩监控无关；复宏汉霖 HLX10 相关 IIT 8 项），本期扫描命中即丢弃，不再重复列出。<br>当前基线比对：**0 状态变更 / 2 项 Last Update 更新**（NCT06340568：2026-07-21 → 2026-09-01；NCT07720193：2026-07-24 → 2026-09-01）。<br>EU CTIS 10 词扫描 26 个唯一编号、基线外新登记 0 个。<br>**六类分布（分类规则 v3.0，2026-09-01 修订后）**：C1 15 / C2 33 / C3 29 / C4 70 / C5 49 / C6 38（合计 234）。公司分布：亚盛 6/1/6/11/3/16、康方 2/21/4/47/40/21、再鼎 1/2/5/0/2/1、映恩 1/1/9/0/4/0、维立志博 0/1/0/12/0/0、复宏汉霖 5/7/5/0/0/0。<br>🔴 **剔除清单复核（本期命中 0 项）**：AK105/Penpulimab 系列、AK114 系列（含 NCT05200273）、NCT01042379、NCT04946864 / NCT07428486 / NCT06756126 / NCT05785728、**NCT03537482（2026-09-01 用户指定）**、**NCT07680764 及复宏汉霖 HLX10 IIT 8 项（2026-09-01 用户裁定拒绝）**，以及 EU CTIS 3 项。<br>🟢 **保留清单复核（4 项全部在位）**：NCT04964518 / NCT04942067 / NCT04674514 / NCT05415098（亚盛早期 UNKNOWN 试验，用户确认保留、继续监控）。 |")

# 🔔 本期变化提醒（2026-08-30 PM 结构改版：原「二、当前状态分布」「三、变化高亮」两章删除，
#     变化清单并入第一章；真实高亮在明细表行内以 🔴 标记呈现，HTML 版为行级高亮底色）
L.append("\n### 🔔 本期变化提醒\n")
if changes:
    L.append("| NCT | 药物 | 适应症 | 变化 |")
    L.append("|-----|------|--------|------|")
    for r in changes:
        L.append(f"| {r['nct']} | {r['drug']} | {r['indication']} | {'；'.join(r['flags'])} |")
    lu_ncts = "、".join(r["nct"] for r in lu_changes)
    if lu_changes:
        L.append("\n> 本周检测到 {0} 项 Last Update Posted 更新（{1}），已落盘至基线。".format(len(lu_changes), lu_ncts))
else:
    L.append("- 本期无变化（0 状态变更 / 0 Last Update 更新）。")
L.append("\n> 高亮说明：当期有变更的试验已在其所属明细表行中作 🔴 标记（HTML 版对应行有高亮底色），直接在明细表中定位即可，不再单列高亮章节。")
L.append("> 注：NCT07424833（APG-3288，复发难治血液肿瘤）基线状态已于 2026-08-17 回写为 RECRUITING，与 API 当前权威状态一致，故不再标记变更。其余基线状态均为中文标签/英文代码同义，已归一化比对，非真实变更。")

# 每个 group 内按当前 Last Update Posted 倒序排序
import datetime as _dt
def _to_date(s):
    if not s:
        return None
    for fmt in ("%Y-%m-%d", "%Y/%m/%d"):
        try:
            return _dt.datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None
group_records = {}
for r in records:
    group_records.setdefault(r["group"], []).append(r)
for g in group_records:
    group_records[g].sort(key=lambda r: (_to_date(r.get("cur_lu", "")) or _dt.date(1900, 1, 1)), reverse=True)

# 四、CT.gov 明细（按公司 → 六类分组；组内按当前LU倒序）。分类映射取自 taxonomy_v2（classify_v2 产出），
#     本报告不展示「统一分类规则」与「全样本分布」章节（用户 2026-08-30 明确）。
NCT_CAT = {}
for _t in json.load(open(TAX, encoding="utf-8")):
    NCT_CAT[_t["nct"]] = (_t["cat"], _t.get("company", ""))
CAT_LIST = [("C1", "全球三期/注册临床"), ("C2", "国内三期/注册临床"),
            ("C3", "全球早期临床（公司自主主导）"), ("C4", "国内早期临床（公司自主主导）"),
            ("C5", "全球 IIT / 合作方主导临床"), ("C6", "国内 IIT / 合作方主导临床")]
TAX_COMPANY = {"亚盛医药": "亚盛", "康方生物": "康方", "再鼎医药": "再鼎",
               "映恩生物": "映恩", "维立志博": "维立志博", "复宏汉霖": "复宏汉霖"}
class_records = {}   # (company_short, cat) -> [records]
unmatched = []
for r in records:
    hit = NCT_CAT.get(r["nct"])
    if hit:
        class_records.setdefault((hit[1], hit[0]), []).append(r)
    else:
        c_short = TAX_COMPANY.get(company_of(r["group"]), company_of(r["group"]))
        unmatched.append((c_short, r["nct"]))
for k in class_records:
    class_records[k].sort(key=lambda r: (_to_date(r.get("cur_lu", "")) or _dt.date(1900, 1, 1)), reverse=True)

# 🆕 近一月新增临床试验候选（2026-09-01 新增能力）—— 只列候选，不自动纳入，等用户确认
NEW_SCAN = r"<WORKDIR>\ctgov_new_candidates_2026-09-02.json"
try:
    _ns = json.load(open(NEW_SCAN, encoding="utf-8"))
    _cands = _ns.get("candidates", [])
    _win = _ns.get("window", {})
except Exception:
    _ns, _cands, _win = {}, [], {}

def fmt_phase(phases):
    if not phases:
        return "—"
    m = {"EARLY_PHASE1": "Early Ph1", "PHASE1": "Ph1", "PHASE2": "Ph2",
         "PHASE3": "Ph3", "PHASE4": "Ph4", "NA": "—"}
    return "/".join(m.get(p, p) for p in phases)

def cand_comparator(c):
    """候选试验对照组：先用干预串的 vs/versus，再用标题，最后用 armGroups。"""
    ivs = [i for i in c.get("interventions", []) if i]
    iv_full = " + ".join(ivs)
    iv = iv_full[:200]
    # 守卫：抽出的「对照」若与干预串本身相同，说明该试验的干预名是整段描述文本
    # （NCT07772557 实证："Standard Treatment Group: SOX regimen for up to..."），并非真对照 → 判为无
    for r in (_cmp_from_arms(c.get("arm_groups") or []), _cmp_from_text(iv), _cmp_from_text(c.get("title", ""))):
        if r and r.strip() != iv_full.strip():
            return _trunc(r, 46)
    return "—"

STATUS_BADGE = {
    "RECRUITING": "🟢 招募中", "NOT_YET_RECRUITING": "⚪ 尚未招募",
    "ENROLLING_BY_INVITATION": "🟡 邀请入组", "ACTIVE_NOT_RECRUITING": "🔵 活跃未招募",
}

if _cands:
    L.append(f"\n### 🆕 近一月新增临床试验候选（{len(_cands)} 项 · **待用户确认是否纳入监控**）\n")
    L.append("> **扫描口径**：CT.gov 官方 API v2；时间窗口 **{0} → {1}**（近 {2} 天）。命中维度 = **新登记**（`StudyFirstPostDate` 落在窗口内）或 **新启动**（`StartDate` 落在窗口内）。".format(
        _win.get("from", "?"), _win.get("to", "?"), _win.get("days", 30)))
    L.append("> **检索双维度**（缺一即漏）：① 申办方名（6 家）；② 药物代号 **含别名**（`BNT327 = pumitamig` 由 BMS 主导、`HLX10 = serplulimab` 由各医院 IIT 主导——只查代号会整组漏检）。")
    L.append("> **已剔除**：已在监控清单的 {0} 项、剔除清单（AK105 / AK114 / NCT03537482 等）、COMPLETED / TERMINATED / WITHDRAWN 状态。".format(_ns.get("monitored_count", 0)))
    L.append("> 🔴 **本报告不自动纳入任何新项**——下表仅供决策，确认后我再把选定项写入基线并重跑分类链。\n")
    by_comp = {}
    for c in _cands:
        by_comp.setdefault(c["company"], []).append(c)
    for comp in ["亚盛医药", "康方生物", "再鼎医药", "映恩生物", "维立志博", "复宏汉霖"]:
        if comp not in by_comp:
            continue
        rows = by_comp[comp]
        L.append(f"**{comp}（{len(rows)} 项）**\n")
        L.append("| NCT | 药物/干预 | 对照组 | 适应症 | 分期 | 状态 | 申办方 | 归属依据 | 首次发布 | 启动日期 | 预计入组 | 命中 |")
        L.append("|-----|----------|-------|--------|-----|------|--------|---------|---------|---------|---------|------|")
        for c in sorted(rows, key=lambda x: (x.get("first_post") or "", x["nct"])):
            ind = "、".join((c.get("conditions") or [])[:2]) or "—"
            if len(ind) > 40:
                ind = ind[:40] + "…"
            iv = " + ".join([i for i in (c.get("interventions") or []) if i]) or "—"
            if len(iv) > 46:
                iv = iv[:46] + "…"
            lead = c.get("lead_sponsor") or "—"
            colab = c.get("collaborators") or []
            spon = lead + (f"（合作：{'、'.join(colab[:2])}）" if colab else "")
            if len(spon) > 42:
                spon = spon[:42] + "…"
            st = STATUS_BADGE.get(c.get("status"), c.get("status") or "—")
            L.append("| {0} | {1} | {2} | {3} | {4} | {5} | {6} | {7} | {8} | {9} | {10} | {11} |".format(
                c["nct"], iv, cand_comparator(c), ind, fmt_phase(c.get("phases")), st, spon,
                c.get("attr_basis", "—"), c.get("first_post") or "—", c.get("start_date") or "—",
                fmt_enroll(c.get("enroll")), " / ".join(c.get("hit_dims", []))))
        L.append("")
    L.append("> **决策提示**：① `申办方/合作方` 归属项为公司主导或明确合作，建议纳入；② `药物代号` 归属项为 IIT / 第三方主导（如 BMS 的 pumitamig 联用、各医院 serplulimab IIT），按你的监控边界整组决定。\n")
else:
    L.append("\n### 🆕 近一月新增临床试验候选\n")
    L.append("- 近 30 天未发现监控清单外的新登记 / 新启动试验（申办方 + 药物代号双维度扫描）。")
    L.append("- 📋 **候选处置说明**：上期（2026-09-01）12 项候选已全部处置——**3 项纳入监控**（NCT07796100 → 再鼎 / NCT07791758 → 维立志博 / NCT07795099 → 亚盛，已落盘基线并重跑分类链，本期走「已在监控清单」过滤）；**9 项拒绝并加入扫描剔除清单**。本期（2026-09-02，窗口 2026-08-03 → 2026-09-02）双维度扫描共 28 条命中，扣除已在监控 19 条 + 剔除清单 9 条后候选为 0，过滤逻辑工作正常。\n")

L.append("\n## 二、CT.gov 监控明细 — 最新状态全表（{0} 项，按公司 × 六类分组，组内按 Last Update 倒序）\n".format(d['total_ctgov_detail']))
L.append("> 列：药物/治疗 / **对照组**（紧随其后，便于对照阅读）/ 适应症 / 基线状态（权威 · 英文）/ 当前 Last Update / 实际开始时间 / 预期读出时间（主要 completion；估=预计、实=实际）/ 预计招募（enrollmentCount）/ 主要临床终点 / 申办方（取 monitor.md 末列）/ 🔴 标记 = 当期有变更。")
L.append("> 对照组三级判据：① 药物/治疗字段含 `vs/versus` → 右侧方案；② 官方标题含 `vs/versus` → 右侧方案；③ CT.gov `armGroups.type` 为 ACTIVE/PLACEBO/SHAM_COMPARATOR 或 NO_INTERVENTION → 该臂用药（差集法剔除两臂共享骨干药）；单臂早期/IIT 无对照设计为 —。")
L.append("> 分类口径（仅此处一行带过，不展开）：C1 全球三期/注册 ｜ C2 国内三期/注册 ｜ C3 全球早期（公司自主）｜ C4 国内早期（公司自主）｜ C5 全球 IIT/合作方主导 ｜ C6 国内 IIT/合作方主导。\n")
for c in ["亚盛医药","康方生物","再鼎医药","映恩生物","维立志博","复宏汉霖"]:
    tc = TAX_COMPANY[c]
    L.append(f"### {c}（{comp_counts.get(c,0)} 项）\n")
    for code, cname in CAT_LIST:
        rows = class_records.get((tc, code), [])
        if not rows:
            continue
        L.append(f"#### {code} {cname}（{len(rows)} 项）\n")
        L.append("| NCT | 药物/治疗 | 对照组 | 适应症 | 基线状态 | 当前LU | 实际开始时间 | 预期读出时间 | 预计招募 | 主要临床终点 | 申办方 | 标记 |")
        L.append("|-----|----------|-------|--------|----------|-------|------------|------------|---------|------------|--------|------|")
        for r in rows:
            cols = r.get("cols", [])
            sponsor = cols[-1] if cols else ""  # 🔴 修正：monitor.md 8/9/10 列不同表最后一列才是 sponsor，避免读到 EU CTIS 编号
            flag = "；".join(r["flags"]) if r["flags"] else "—"
            base_s = r["base_status"]
            nct_cell = f"**🔴 {r['nct']}**" if r.get("changed") else r["nct"]
            st = fmt_start(r.get("start_date", ""), r.get("start_type", ""))
            pc = fmt_start(r.get("pc_date", ""), r.get("pc_type", ""))
            po = fmt_po(r.get("primary_outcome", ""))
            enr = fmt_enroll(ENROLL_MAP.get(r["nct"]))
            comp = extract_comparator(r.get("drug", ""), r.get("nct", ""))
            L.append(f"| {nct_cell} | {r['drug']} | {comp} | {r['indication']} | {base_s} | {r['cur_lu']} | {st} | {pc} | {enr} | {po} | {sponsor} | {flag} |")
    un = [n for cs, n in unmatched if cs == tc]
    if un:
        L.append(f"#### ⚠ 未匹配六类分类（{len(un)} 项，待核实）\n")
        L.append("、".join(un) + "\n")

# 五、EU CTIS 统一格式
L.append("\n## 三、EU CTIS 监控（统一格式：按公司）\n")
L.append("> 每家公司的监控均含两张表：**(a) 按 CTIS 编号汇总表**；**(b) 按国家明细表**（逐国：状态 / 试验启动日 / 入组启动日 / 站点 / 计划入组）。双维度监控逻辑：试验启动(Trial start)与入组启动(Recruitment start)从空白→填日期即信号。\n")
L.append("> 📌 EU CTIS「适应症 / 用药方案」两列统一取自 `clinical_trials_monitor.md` 第七章权威表（单一数据源），覆盖本脚本硬编码，避免双源不一致。\n")

def render_company(name, summary_rows, trials, order, kind):
    out = [f"### {name} EU CTIS（{len(order)} 项）\n"]
    out.append(f"#### (a) 按 CTIS 编号汇总表\n")
    out.append("| CTIS编号 | 代号 | NCT | 适应症 | 用药/方案 | 国家数 | 总站点 | 试验启动日已填 | 入组启动日已填 | 入组空白 | 关键观察 |")
    out.append("|----------|------|-----|--------|----------|--------|--------|-------------|------------|---------|---------|")
    for r in summary_rows:
        out.append("| " + " | ".join(r) + " |")
    out.append(f"\n#### (b) 按国家明细表\n")
    for ct in order:
        info = trials[ct]
        phase = info.get("phase", "")
        sponsor = info.get("sponsor", "Ascentage Pharma" if kind == "asp" else "")
        suffix = f"（{phase}，{sponsor}）" if phase else f"（{sponsor}）"
        out.append(f"##### {ct} — {info['code']} ↔ {info['nct']}{suffix}")
        if info.get("title"):
            out.append(f"> {info['title']}\n")
        if kind == "asp":
            out += render_country_asp(info["rows"])
        elif kind == "db":
            out += render_country_db(info["rows"])
        else:
            out += render_country_akeso(info["rows"])
        if info.get("note"):
            out.append(f"\n> {info['note']}\n")
    return out

# 亚盛
L += render_company("亚盛医药（Ascentage）", asp_eu_summary, asp_eu,
                    ["2023-508005-24-00","2024-514084-26-00","2024-516436-10-00","2024-517247-31-00","2024-511496-14-00","2024-511495-32-00"], "asp")
# 映恩
L += render_company("映恩生物（DualityBio）",
                    eu_summary_rows(db_eu, ["2023-507525-42-00","2024-517979-20-00","2025-523895-22-00","2023-507333-17-00"], "db"),
                    db_eu, ["2023-507525-42-00","2024-517979-20-00","2025-523895-22-00","2023-507333-17-00"], "db")
# 康方
L += render_company("康方生物（Akeso）",
                    eu_summary_rows(akeso_eu, ["2024-513087-26-00","2025-524623-50-00","2025-522996-27-00","2025-521587-35-00","2025-520694-39-00","2024-519052-82-00","2024-515875-36-00","2023-504434-22-00","🆕 2025-524591-30-00"], "akeso"),
                    akeso_eu, ["2024-513087-26-00","2025-524623-50-00","2025-522996-27-00","2025-521587-35-00","2025-520694-39-00","2024-519052-82-00","2024-515875-36-00","2023-504434-22-00","🆕 2025-524591-30-00"], "akeso")
# 再鼎
L += render_company("再鼎医药（Zai Lab）",
                    eu_summary_rows(zai_eu, ["2025-522888-15-00","2024-514446-36-00","2025-522818-23-00"], "zai"),
                    zai_eu, ["2025-522888-15-00","2024-514446-36-00","2025-522818-23-00"], "zai")
# 复宏汉霖（2026-08-29 新增，第三家纳入 EU CTIS 的公司之外的第六家 CT.gov 公司）
L += render_company("复宏汉霖（Henlius）",
                    eu_summary_rows(henlius_eu, ["2024-515047-31-00","2024-516633-12-00","2025-523803-31-00"], "akeso"),
                    henlius_eu, ["2024-515047-31-00","2024-516633-12-00","2025-523803-31-00"], "akeso")

# 四、建议
L.append("\n## 四、建议落地到基线（本期 2 项 LU 更新待回写；其余待确认项如下）\n")
L.append("1. **已完成**：NCT07424833 基线状态已回写为 RECRUITING，常驻高亮已消除（与 API 当前权威状态一致）。")
L.append("2. **EU CTIS 数据质量（本周新增 2 项待核实冲突）**：①🆕 **HARMONi-3 站点数两源冲突**：ctis.eu 详情页 EU 合计 **85 站点** vs CTIS 官方 API trialCountries 9 国各 5（=**45**），判 API 为早期快照，逐国分布待官方页面核实（未达三证，表中暂记 API 值）。②🆕 **DeLphi-313 站点数两源冲突**：详情页 5 国 **17 站点** vs API 5 国各 4（=**20**），已按详情页 17 记录。③既有待核实项：GORTEC 2024-04 法国 Recruitment start 空白、亚盛 GLORA-2 保加利亚疑似终止、复宏汉霖 HLX22-GC-301 站点数（53 vs 28）、HLX10-020-SCLC302 西班牙入组启动日 2024-10-26 疑笔误、HLX43-NSCLC201 波兰列互换判定（2026-05-28 判为 Trial start）。")
L.append("3. **方法论修正**：判定某公司「有无 EU CTIS 注册」不得只看 CT.gov 的国家字段（严重滞后）；应直接查 EU CTIS 官方 API（POST https://euclinicaltrials.eu/ctis-public-api/search，body `{\"pagination\":{\"page\":1,\"size\":50},\"searchCriteria\":{\"containAll\":\"<申办方名或药物代号>\"}}`），该 API 可返回 ctNumber / 状态 / 逐国站点 / EU 启动日 / 决策日，是比 ctis.eu 网页抓取更可靠的发现工具。")
L.append("4. **CT.gov 234 项本期 0 状态变更 / 2 项 Last Update 更新**：① **NCT06340568**（映恩 BNT323/DB-1303，HER2+ 复发子宫内膜癌 Ph3，BioNTech + DualityBio）LU **2026-07-21 → 2026-09-01**，状态维持 RECRUITING；② **NCT07720193**（维立志博 LBL-024 + EP 注册性 Ph3，晚期肺外神经内分泌癌）LU **2026-07-24 → 2026-09-01**，状态维持 NOT_YET_RECRUITING。两项均为记录刷新而非状态推进，建议回写基线 LU（已在下方 Step 5 落盘）。本期无用户裁定增删（上期 +3 / −9 已于 2026-09-01 落盘），监控范围维持 234 项。下一周期（2026-09-07）关注：NCT07796100 的 locations / CTIS 动态（当前「地域待确认」，若确认全球站点应移 C1）；NCT07720193 是否由 NOT_YET_RECRUITING 转入 RECRUITING（预计启动日 2026-08-22，已过，存在滞后）。")
L.append("5. **清理状态（2026-08-30 晚更新，当前无待清理项）**：SUSPENDED 0 / WITHDRAWN 0（原 NCT04946864、NCT07428486 已于 08-30 AM 按用户指令剔除）。✅ **UNKNOWN 4 项（均为亚盛早期试验）用户已确认保留、继续监控，不再作为清理候选**——NCT04964518（APG-2575+AZA，AML，LU 2023-10-25）、NCT04942067（APG-2575+新方案，R/R MM，LU 2023-10-25）、NCT04674514（APG-2575 单药/联用，R/R MM，LU 2023-03-07）、NCT05415098（APG-5918 EED 抑制剂，实体瘤/淋巴瘤，LU 2022-11-16）；该 4 项虽长期无更新，仍保留在监控列表内，若其状态/LU 出现变化仍会正常检出。EU CTIS 中 DYNASTY-Breast02(2023-507333-17-00, Ended) 维持监控不剔除。🔴 **唯一剔除清单**：AK105/Penpulimab 系列、**AK114 系列（含 NCT05200273）**、NCT01042379、NCT04946864 / NCT07428486 / NCT06756126 / NCT05785728，以及 EU CTIS 3 项（2023-504989-37-00 / 2024-515654-25-00 / 2022-503102-20-00）；命中即丢弃，其余一律保留监控。")

# 五、说明
L.append("\n## 五、数据质量与说明\n")
L.append("- CT.gov 状态比对已做中英文归一化（招募中=RECRUITING 等），避免标签语言差异误报。")
L.append("- Last Update Posted 字段取 API `statusModule.lastUpdatePostDateStruct.date`。")
L.append("- EU CTIS 双维度（Trial start / Recruitment start）为 ctis.eu 抓取，存在已知列混淆/截断风险，空白项已标注，金标准以 CTIS 官方页面为准。")
L.append("- 映恩生物 15 项 CT.gov 已纳入逐行明细与逐条 Last Update 比对（此前仅计数）。")
L.append("- **2026-08-29 排序统一**：monitor.md 全部含 Last Update 列的明细表已统一按 Last Update Posted 倒序（由近到远）排列，与本报告「组内按 LU 倒序」规则一致。")
L.append("- **2026-08-30 EU CTIS 扩容 22→25 项 + 误剔除纠正**：经 EU CTIS 官方 API 全公司扫描（Ascentage / Akeso / Zai Lab / DualityBio / Leads Biolabs / Henlius + ivonescimab / lisaftoclax / ZL-1310 / HLX43 共 10 个检索词）检出 26 个 CT 编号，其中 6 项在基线外；经 ctis.eu 详情页逐项三证交叉验证后，**3 项纳入**（康方 HARMONi-3、康方 AK112-301、再鼎 DeLphi-313），**3 项维持剔除/候选**（2023-504989-37-00 确为 Not authorised；2024-515654-25-00 用户 2026-05-26 明确剔除；2022-503102-20-00 ZL-1218-001 非当前监控管线）。🔴 **两起误剔除纠正**：HARMONi-3 与 AK112-301 曾在 2026-08-14 被判为「已结束」，实际均为 **Ongoing, recruitment ended**——**「recruitment ended」≠「Ended」**，剔除判定前必须查详情页状态原文。🔑 **检索教训**：再鼎 DeLphi-313 由 **Amgen 申办**（tarlatamab 为其产品），仅按「Zai Lab」申办方检索会漏掉，须同时以药物代号 ZL-1310 检索；已固化为本任务标准扫描词表。")
L.append("- **2026-08-29 复宏汉霖 EU CTIS 复核**：纠正 08-28 的「无 EU CTIS 注册」错误结论。经 EU CTIS 官方 API 确认 Henlius 有 3 项 CTIS 登记（HLX10-020-SCLC302 / HLX22-GC-301 / HLX43-NSCLC201），逐国双维度基线已建入 monitor.md 第七章-A。关键发现：CT.gov locations 严重滞后于 CTIS——NCT06907615 在 CTIS 已有 5 个 EU 国 32 站点而 CT.gov 仍列 0 个 EU 国；NCT06532006 的 Portugal 站点仅见于 CTIS。")

report = "\n".join(L) + "\n"
open(OUT, "w", encoding="utf-8").write(report)

# --- 附加产出：秒开 HTML（表格懒加载，避免 md 预览全表展开导致布局卡顿） ---
try:
    import sys, subprocess
    HTML_OUT = OUT[:-3] + ".html"
    subprocess.run([sys.executable, r"<WORKDIR>\md_to_html_fast.py",
                    OUT, HTML_OUT], check=False)
except Exception as _e:  # HTML 是增强产物，失败不影响 md 基线
    print("[warn] HTML 产出跳过：%s" % _e)

print(f"[done] 写出 {OUT} ({len(report)} 字符, {len(records)} 明细行, {len(changes)} 变化)")
print(f"[summary] 变化={len(changes)}, 状态分布={dict(dist)}")
