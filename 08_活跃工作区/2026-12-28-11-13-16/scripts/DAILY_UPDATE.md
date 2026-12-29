# 主动ETF 规模与调仓周报 · 更新手册

本目录是一套可重复运行的流水线：抓取 18 只主动 ETF 的 PCF、规模/份额/净值/行情数据，重算日度与周度调仓，生成 HTML 周报与 Excel 数据包。

> 2026-12-29 起产物改为**周度口径**（自然周，周一至周五）：全部指标按周聚合，并与上一周对比展示周度边际变化；进行中周（未到周五）单列展示、不参与周环比。日度明细保留在 data/processed 与 Excel 附表。

工作目录：`/Users/yangguang/WorkBuddy/2026-12-28-11-13-16`

## 产物

- `output/主动ETF规模与调仓周报_<YYYYMMDD>.html` —— 交互式周报（离线自包含，内嵌 ECharts 与数据）
- `output/主动ETF规模与调仓数据_<YYYYMMDD>.xlsx` —— 周度数据包：周报总表、基金周度规模资金、基金周度调仓、个股周度调仓、最新持仓，以及附_每日规模资金、附_每日调仓汇总
- `data/processed/weekly_market.csv`、`weekly_fund.csv`、`weekly_stock.json`、`weekly_fund_stock.json`、`weeks.json` —— 周度聚合结果（由 `analytics.py` 在日度输出之后自动生成）
- `data/processed/*.csv|json` —— 中间结果，供复核

> `<YYYYMMDD>` 取最新 PCF 披露日。规模/净值/行情口径为最新已完成交易日收盘（T 日盘后），持仓/调仓口径为下一交易日盘前 PCF（对应 T 日收盘组合）。

## 一键更新步骤（交易日 09:10 之后执行）

1. **更新 PCF（交易所 / 基金公司官网）**

```bash
cd /Users/yangguang/WorkBuddy/2026-12-28-11-13-16
python3 scripts/fetch_szse_pcf.py    # 深交所 9 只，自动补齐至今日（缺失的日期自动跳过）
python3 scripts/fetch_sse_pcf.py     # 沪市 9 只基金公司 PCF 历史（含永赢/招商）+ 上交所最新 PCF（交叉校验）
```

2. **更新规模 / 份额 / 净值 / 行情（仅使用 iFinD MCP，增量查询）**

每日只做 **2 次** iFinD MCP 调用（`get_security_indicators`，market=基金），查询窗口为**最近 5 个交易日**（如 `2026-12-22` 至今天），不要拉全历史：

- 批 1（沪市 9 只）：`581000、581010、581020、581030、581050、581060、581070、581080、581090 在<近5个交易日>每个交易日的基金规模、基金份额、单位净值、单位净值增长率、收盘价、成交额、换手率`
- 批 2（深市 9 只）：`158900、158901、158902、158903、158905、158906、158907、158908、158909 在<近5个交易日>每个交易日的基金规模、基金份额、单位净值、单位净值增长率、收盘价、成交额、换手率`

小窗口返回的是内联 markdown 表格（几十行，token 很少）。将两次返回中**列名含“日期”的明细表**原样写入：

- 批 1 → `data/funds/incr_sh.md`
- 批 2 → `data/funds/incr_sz.md`

然后运行 `python3 scripts/import_ifind_markdown.py`，按列名解析、统一单位，并合并进 `data/funds/daily_funds.csv`（只保留已完成交易日，自动剔除盘中重复行）。

> 备选（仅当内联表格导入校验失败时）：把查询起点放宽到 `2026-11-21`，从返回的「数据截断提示」下载 CSV，保存为 `data/funds/daily_sh.csv`（沪市）/ `daily_sz.csv`（深市），再运行 `python3 scripts/parse_funds.py` 做全量重建。全量重建只在首次或数据修正时使用。

**MCP 使用约束：** 自动化过程中除上述 2 次 iFinD 调用外，不调用盈米、妙想、Wind、NeoData 等其他 MCP，也不做联网检索；PCF 与个股收盘价全部走官方/公开 HTTP 接口（见下）。

3. **重算并生成产物**

```bash
python3 scripts/import_ifind_markdown.py  # 增量合并近5日 iFinD 内联表格（已写入 incr_sh.md / incr_sz.md）
python3 scripts/build_pcf.py          # 标准化全部 PCF -> data/pcf/<code>/<date>.json
python3 scripts/fetch_stock_prices_tx.py  # 补充新进入 PCF 的股票并刷新日线收盘价（腾讯行情）
python3 scripts/analytics.py          # 规模/资金拆解 + PCF 日度调仓（含申赎单位归一）+ 自动追加周度聚合 weekly_*
python3 scripts/build_dashboard.py    # 生成 HTML 周报（周度趋势 / 周度调仓 / 周度边际变化）
python3 scripts/export_excel.py       # 生成周度 Excel 数据包（周报总表等 7 个表）
```

4. **校验与汇报**

- 打开 HTML 预览，确认无 JS 报错；核对：
  - 周度总表与日度数据勾稽：最新完整周的周末规模应等于该周最后交易日 18 只合计规模；周度规模变化 ≈ 周申赎净流入 + 周净值贡献（±0.01 亿元尾差）；周度成交额 = 周内日成交额之和；周度调仓买入/卖出 = 周内日度调仓之和；
  - 若最新周与运行日同处一个 ISO 周且运行日为工作日，自动标记“进行中”并单列，不参与周环比；进入下一周（或周末）后自动转为完整周；节假日提前收官的周（如周五休市、周四为最后交易日）下周运行时会正确判为完整周；
  - 调仓记录覆盖全部 18 只样本（581060、581080 历史 PCF 已补齐，任意周均为 18 只全样本）。
- 向用户简要汇报：最新完整周的周末规模、周变动（申赎 vs 净值）、周度成交与换手、周度调仓净买入与广度、周度边际变化（较上周）、进行中周最新交易日数据，以及数据覆盖说明。

## 云端发布（每日自动更新，查看者始终看到最新数据）

- 发布目录：`site/`（单页静态站：`index.html` + `active-etf-data.xlsx`）。`build_dashboard.py` 会自动把周报镜像到 `site/index.html`，`export_excel.py` 会自动把 Excel 复制为 `site/active-etf-data.xlsx`。
- 每日数据重算完成后，调用内置发布工具覆盖同一目录即可（链接保持不变，内容替换为当日最新）：

```
workbuddy_sites_deploy(
  directory="/Users/yangguang/WorkBuddy/2026-12-28-11-13-16/site",
  language="static", entryHtml="index.html", action="deploy", userAskedToPublish=true
)
```

- 当前分享链接：`https://active-etf-dashboard-17087.app.workbuddy.host/?sharecode=7JSCRB4CJE`（同一目录重复发布保持该链接不变）。
- 发布后核对返回 `verified=true`，并可 `curl` 该链接确认页面标题日期与最新 PCF 日期为当日、且首屏保留「制作人：🤍」署名；不要新建应用或更换目录。
- 应用管理入口：WorkBuddy「设置—数据管理—应用」。

## 周度口径要点

- 周度划分：自然周（周一至周五）；首个区间 2026-11-23（上市首日）至 11-27。进行中周判定：最新一周与运行日同处一个 ISO 周且运行日为工作日（`partial=1`），单列、不参与周环比；周一运行时上一自然周恒为完整周，节假日提前收官的周也不会被误标。
- 周度规模变化 = 周末规模 − 上周末规模（首周以发行 360 亿元/360 亿份为基准）；周度申赎净流入 = 周内日度估算之和；周度净值贡献 = 周内日度净值贡献之和；周收益率 = 按周末份额加权的净值周涨幅。
- 周度成交额 = 周内日成交额之和；周日均成交额 = 周成交额 ÷ 交易日数；周换手率 = 周成交额 ÷ 周内日均规模。
- 周度调仓 = 周内各交易日 PCF 差异估算金额与广度加总；周度新进/剔除/增持/减持为周内基金-个股对计数（个股次）；周度估算单边换手率 = 周内估算双边金额 ÷ 2 ÷ 周内日均规模。
- 周度边际变化 = 本周值 − 上周值（仅完整周）；边际解读按指标方向自动生成（收窄/扩大/回落等）。

## 口径要点

- 日度调仓 = 相邻两期 PCF（T 日盘前 vs T−1 日盘前）成份股数量差，对应 **T−1 交易日** 的调仓；金额 = 数量变化（按申赎单位变化归一）× 当日收盘价。
- 158901（富国）与 158908（天弘）曾调整最小申赎单位（200 万份 ↔ 300 万份），脚本以 PCF 显式 `creation_unit` 为准并做归一化，避免误判为大幅调仓。
- 估算仓位 = Σ(PCF 成份股数量 × 收盘价) ÷ 最小申赎单位净值，可能因现金差额略高于 100%。
- 估算申赎净流入 =（当日份额 − 前日份额）× 前日单位净值；净值贡献 = 当日份额 ×（当日净值 − 前日净值）；上市首日以发行 20 亿份、面值 1.00 元作为前值。

## 为什么 PCF 不走 MCP，而走交易所/基金公司官网

- **PCF（申购赎回清单，Portfolio Composition File）** 不是普通行情指标，而是每只 ETF 每日盘前的申赎对价文件（成份股代码、数量、现金替代标志、溢价/折价比例、现金差额、申赎上限等），通常以 XML/文本文件发布。
- iFinD MCP 的指标库**不提供** PCF 成份明细（实测 `get_security_indicators` 查询“ETF申赎清单/组合证券/成份股数量”只返回基金代码，无数据）。
- 东方财富妙想 MCP 有“ETF申购赎回及成分股信息明细表”，但属于妙想（非 iFinD）且积分消耗高、额度已用完；Wind、盈米、NeoData 亦未提供 PCF 明细接口。
- 因此 PCF 以**交易所与基金公司官网的官方披露**为唯一来源：免费、权威、T 日盘前 8:30 更新，且已脚本化（`fetch_szse_pcf.py`、`fetch_sse_pcf.py`），不消耗 MCP 积分。

## 数据源与已知限制

- 规模/份额/净值/行情：同花顺 iFinD（T 日盘后更新；盘中查询当日日频数据不会更新）。
- PCF：深交所 `reportdocs.static.szse.cn/files/text/etf/ETF<code><yyyymmdd>.txt`；上交所 `query.sse.com.cn/etfDownload/downloadETF2Bulletin.do`（仅最新一日，作交叉校验）；摩根/汇添富/华安/华夏/易方达/永赢/平安/招商/华泰柏瑞基金官网历史 PCF 接口。
- 个股收盘价：腾讯行情日线（不复权）。
- **永赢（581060）**：官网 ETF 文件信息接口 `https://owa.maxwealthfund.com/gateway/aresoft-product/etfFile/etfInfo?prdCode=581060&date=<yyyymmdd>`，请求头 `channel: pc_service`、`token: 1`，返回基本信息 + 成分股清单（含历史各交易日）。
- **招商（581080）**：官网 `ws-business-server` 的 `fund/getEtfSgshqd` + `fund/getEtfStockList` 接口，复刻前端同款 SM3/SM4 签名（`scripts/cmf_api.py`，依赖 `gmssl`；业务参数日期格式 `YYYY-MM-DD`，返回 `YYYY-MM-DD`）。
- **依赖**：`python3 -m pip install gmssl`（招商官网接口 SM3/SM4 签名所需；本机已安装）。
- 两只基金 2026-11-23 起 27 期历史 PCF 已全部接入并与上交所官方最新清单逐字段核对一致；历史补齐后需重跑 `fetch_stock_prices_tx.py` 以补抓仅在历史持仓中出现的个股收盘价。
