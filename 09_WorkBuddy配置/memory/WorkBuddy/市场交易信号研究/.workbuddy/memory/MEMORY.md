# 市场交易信号研究 · 项目长期笔记（2026-12-22 精简版；完整细节见 MEMORY_full_2026-12-22.md）

## 项目性质与原则
拆解抖音「布鲁斯的金融宝藏」交易信号（59 视频/57 逐字稿，58-59 号逐字稿待补）；公式复现 + 看板。公式证据分 ≠ 胜率，结论止于状态描述；结论须可追溯文件/行数；严格区分「复现公式 / 复现曲线 / 预测涨跌」。

## 同步与归档
- 每次在 douyin_research 新增视频/逐字稿/报告/CSV/截图/抽帧后，立即 `cd douyin_research && ./sync_all.sh`（=同步 Codex + 归档，无需再问）。
- Codex 目标：`/Users/yangguang/Documents/Codex/workspace/市场交易信号研究/douyin_research`；归档库 `/Users/yangguang/Documents/Workbuddy`（硬链接 7 大类，按 inode 幂等）。
- 坑：`du -sh` 中文绝对路径返回 0B（需 cd 后 `du -sh .`）；硬链接用 `rsync --link-dest`；编辑原子重写会脱链需按 inode 重链；归档是文件级快照，不随源目录新增自动更新。备份 `_整理备份_20261118` 可删。

## 数据源优先级
盈米（基金）→ iFinD → Wind → 妙想 → 通达信。iFinD MCP 2026-12-22 配额耗尽；Wind 可用（`~/.wind-alice/config.env` 的 WIND_API_KEY 作 Bearer，端点 `mcp.wind.com.cn/vserver_workbuddy/mcp/`）。iFinD 走 `~/.workbuddy/skills/ifind-finance-data/scripts/call-node.js`（临时目录注入 ~/.workbuddy/mcp.json 中 hexin-ifind-ds-index-mcp 的 Authorization，用完删除）。解析必须按证券代码、不按行序；iFinD 批量易截断，success 不等于完整。
股票池不可混：MCL 池含 ST 沪深A 5,217；宽度池剔 ST/北交所/停牌 5,027；博主三日复盘池=沪深京全 A 含 ST≈5,572。

## 核心公式（证据分）
MCL=EMA19(A−D)−EMA39(A−D)（α .10/.05，首值+200 预热）；TRIN_E=(A/D)/(E+/E−)；额价差 G=100(q−p) pp；TRIN_V=(A/D)/(V+/V−)；量价差=100(qv−p)；VW-MACD（VWMA 12/26/9，000001.SH）；三 ETF 510300+510050+588000 成交额/1e8 与 MA20（仅活跃度，非国家队）；换手>5% 占比=成交股数/流通A股；股债利差=1/PE_TTM(沪深300)−10Y 国债。不可复现：综合评分、PCR 底层、MA20/60/250 比例、市值/GDP。

## 行业温度计 000998.CSI（industry_thermometer/）
`thermo.py init/append/show`（纯标准库，全量约 30s）；`append /tmp/day_YYYYMMDD.json` → raw_factors.csv + thermometer.csv；失败需检 thermo 非空。口径：9 项分位等权（PE 权 1，PB/超额PB 权 0）；30 行滞后=30 交易日环比；换手=成交量(股)/371,020,000,000×100；iFinD 成交量单位亿股需 ×1e8。复刻中位误差 0.00043。每日流程：取数 4 路 → append → render_chart.py → make_shot.sh（1400×980）→ 上传 PNG 取 file_id → SendMessage（body="" 会 40001，退化单空格；skip_confirmation=true）。收件人 baixin/lansr/zhangjh@harvestwm.cn；主题「科技温度计日报 · <日期>」；正文留空。

## 三层交易系统 v1.2（2026-12-17 正式口径）
每层因子等权投票，严格 > 半数看多=层看多否则看空；有效票环境≥3/结构≥2/波动≥2。回测 2022-01-04~2026-06-12：仅环境层 T+120 胜率 61.9%（60–120 日有效）；结构/波动≈随机；分年 2026 环境仅 28% 需降置信。当前 12-14：环境 5/8 看多、结构 2/3、波动 2/4、三层 2/3。v1.1 连续分版已被替代（C_core=0.5B3+0.25B2+0.25E1，B3 T+120 IC 0.429/t2.50 唯一显著）。PCR 校正：IO（300）/HO（50）持仓量 PCR，2026-09-30 0.7491 精确对上，轨道差 1.2–1.4bp，破下轨≠见底（不交易）。

## 其他子项目与坑
- `smart_money_dashboard/`：compute.py → dashboard_data.json → render.py 纯 SVG HTML。
- `etf_rotation/`：5/9 降级温度计；「低买高卖」反向无效，热组超额属选择偏差；必须 `/usr/local/bin/python3`（系统 python3 无 numpy）。
- `tech_brief/`：科技温度计日报竖版图，规范见 FORMAT.md（build.py/refresh.py/daily.sh/shot.sh）。
- 波动层/结构层/B1-B7、A5 OMO、A8 HIBOR 数据源与实测结论见 `douyin_research/` 各报告与 `MEMORY_full_2026-12-22.md`。

## 用户偏好
结论可追溯；拒绝「接口成功即数据可用」；阈值类结论无回测须标注未验证；基金研究只从现任经理任职日起、基准须确认实际配置、优先查 IMA 知识库历史调研纪要（三年内重点参考，超三年核对风格漂移）。
