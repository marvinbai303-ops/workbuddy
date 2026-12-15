# [biotech-clinical-monitor 参考实现] 工作台/看板生成器参考实现
# 来源：2026-05-12-task-2 实战工作区迁移；日期/路径类硬编码需按部署环境调整。

#!/usr/bin/env python3
# Generate dashboard-style report for 2026-08-07 (no-change run).
# Board at top (0 changes) + EU CTIS dual-dimension summary + full baseline detail mirror.

BASE_PATH = "clinical_trials_monitor.md"
OUT_PATH = "clinical_trials_report_2026-08-07.md"

with open(BASE_PATH, encoding="utf-8") as f:
    lines = f.readlines()

board = []
board.append("# 🏥 临床试验周检看板 · 2026-08-07\n")
board.append("> 全量范围：**90 项 CT.gov**（亚盛29 + 康方43 + 再鼎2 + 映恩16*）+ **6 项 EU CTIS**（亚盛）。\n")
board.append("> *映恩生物 16 项仅计入总数，明细行尚未落地（既有遗留）。\n")
board.append("\n---\n")
board.append("## 📊 变化看板（本周有变化的临床，单独列出）\n")
board.append("**共 0 项更新** ✅ —— CT.gov 与 EU CTIS 双来源均无确认变化。\n")
board.append("")
board.append("> 距上次更新（08-06，NCT07397338 / NCT07531095 于 2026-08-03 发布）仅 4 天，本周期无新发布。")
board.append("")
board.append("### 🔎 EU CTIS 双维度复核（6 项亚盛，全部干净读取成功）\n")
board.append("| CTIS编号 | 代号 | 维度1 站点/状态 | 维度2 入组启动日 | 结论 |")
board.append("|----------|------|---------------|----------------|------|")
board.append("| 2023-508005 | GLORA | 11国无新增/状态变化 | DE/HU 仍空白 | ✅ 无变化 |")
board.append("| 2024-514084 | GLORA-2 | BG Ended / CZ recruiting / ES authorised | ES 空白、CZ=2026-04-14 | ✅ 无变化 |")
board.append("| 2024-516436 | GLORA-3 | IT/PL pending / ES recruiting | IT/PL 空白、ES=2026-06-29 | ✅ 无变化 |")
board.append("| 2024-517247 | GLORA-4 | NO 唯一 pending | NO 空白、FI/SE=2026-06-15(金标准) | ✅ 无变化 |")
board.append("| 2024-511496 | POLARIS-1 | 9国无新增 | FR=2026-05-15 **干净确认**⭐ / IT空白 / GR pending / BG Ended | ✅ 无变化（FR疑云解除） |")
board.append("| 2024-511495 | POLARIS-2 | 6国无新增 | DE 空白、FR=2026-06-01 | ✅ 无变化 |")
board.append("")
board.append("> ⭐ **本期唯一进展**：POLARIS-1 法国 Recruitment start 经 08-07 干净读取确认为 **2026-05-15**，彻底排除 08-03 WebFetch 误读（2026-06-04）之疑虑（三重确认：05-26 用户CTIS截图 + 07-30 整页复核 + 08-07 干净读取）。")
board.append("")
board.append("> ⚠️ **EU CTIS 数据质量提示**：GLORA-4 芬兰/瑞典 Country notifications 仅单列 Trial start=2026-06-15、Recruitment start 未单独列出（Locations 标 Authorised recruiting），按金标准维持 Recruit=2026-06-15；其余试验 Recruit 列读取清晰，无截断。")
board.append("")
board.append("---\n")
board.append("## 📋 全量明细（本周期无变更行，故无高亮）\n")

board = [b if b.endswith("\n") else b + "\n" for b in board]

start_idx = next(i for i, l in enumerate(lines) if l.startswith("## 一、"))
out_lines = ["# （明情节选自监控基线 clinical_trials_monitor.md）\n\n"] + board
for l in lines[start_idx:]:
    out_lines.append(l)

with open(OUT_PATH, "w", encoding="utf-8") as f:
    f.writelines(out_lines)

txt = "".join(out_lines)
print("written", OUT_PATH, "lines:", len(out_lines))
