# 君君成长景气研究 · 项目长期笔记

## 核心资产：方法论 skill

- **stock-prosperity-diagnosis**（触发词「君君/军军/君总」）：个股景气度诊断 = 景气vs主题判别 + 景气度打分（底子分 vs 位置分）+ 双链交叉验证。
  - 位置：`~/.workbuddy/skills/stock-prosperity-diagnosis/`（2026-10-11 安装）。
  - 完整说明：`15_君君skill_完整说明书.md`。
  - 来源：从买方博主「君君/军军」147 条视频、158 万字转写蒸馏出的产业拓扑研究方法论。
- **serenity-skill**（触发词「白毛」）：供应链卡点猎手，与上面互斥路由。仍在 `~/.claude/skills/`，未装到 WorkBuddy。
- 铁律（skill 核心纪律）：①「有没有景气 ≠ 现在涨的是不是景气」；② 价量永远只进主题分、绝不进景气分；③ 研究观点先过信源闸门再用；④ 验证=拆可证伪硬变量+上下游双链交叉；⑤ 用数据拆不用叙事拆。

## 数据源约定

- **优先级：Wind > iFinD > 妙想/星球/ima/快查/通达信（按需）**。skill 内已做双源映射，见 `references/data-sources.md`。
- Wind（wind-finance）：自然语言工具，结构化财务/估值/行情/资金/股东首选。
- iFinD：两条入口 —— `ifind-mcp` MCP 工具（get_security_indicators / get_stock_summary / security_highfreq_quotes / search_securities）+ `ifind-finance-data` skill（call.py/call-node.js 封装 HTTP API）。
- 信源/舆情：妙想 mx-ds（研报/新闻/宏观量价）、知识星球 zsxq（买方小作文）、ima（个人知识库）、快查 kuaicha（工商股权）。

## 用户偏好

- 详尽、分步骤；参数可灵活配置；代码/数据必须严格对标验证，不接受精度损失。
