# 主动ETF 每日规模与调仓跟踪 · 更新手册

本目录是一套可重复运行的日报流水线：抓取 18 只主动 ETF 的 PCF、规模/份额/净值/行情数据，重算每日调仓，生成 HTML 日报与 Excel 数据包。

工作目录：`/Users/yangguang/WorkBuddy/2026-12-28-11-13-16`

## 产物

- `output/主动ETF规模与调仓日报_<YYYYMMDD>.html` —— 交互式日报（离线自包含，内嵌 ECharts 与数据）
- `output/主动ETF规模与调仓数据_<YYYYMMDD>.xlsx` —— 6 个数据表：最新规模与资金、每日规模资金、每日调仓汇总、基金调仓明细、个股调仓明细、最新持仓
- `data/processed/*.csv|json` —— 中间结果，供复核

> `<YYYYMMDD>` 取最新 PCF 披露日。规模/净值/行情口径为最新已完成交易日收盘（T 日盘后），持仓/调仓口径为下一交易日盘前 PCF（对应 T 日收盘组合）。

## 一键更新步骤（交易日 09:10 之后执行）

1. **更新 PCF（交易所 / 基金公司官网）**

```bash
cd /Users/yangguang/WorkBuddy/2026-12-28-11-13-16
python3 scripts/fetch_szse_pcf.py    # 深交所 9 只，自动补齐至今日（缺失的日期自动跳过）
python3 scripts/fetch_sse_pcf.py     # 沪市 7 只基金公司 PCF 历史 + 9 只上交所最新 PCF
```

2. **更新规模 / 份额 / 净值 / 行情（同花顺 iFinD MCP）**

用 iFinD MCP `get_security_indicators`（market=基金）分两批查询，**保持以下问句格式**（9 只一批，避免 CSV 截断）：

- 批 1（沪市）：`581000、581010、581020、581030、581050、581060、581070、581080、581090 在2026-11-21至<今天YYYY-MM-DD>每个交易日的基金规模、基金份额、单位净值、单位净值增长率、收盘价、成交额、换手率`
- 批 2（深市）：`158900、158901、158902、158903、158905、158906、158907、158908、158909 在2026-11-21至<今天YYYY-MM-DD>每个交易日的基金规模、基金份额、单位净值、单位净值增长率、收盘价、成交额、换手率`

在返回文本中找到「数据截断提示」里的 CSV 下载 URL（`http://o.thsi.cn/ifind-python-aime-tools-service.result-cache/query_result_*.csv`），分别下载保存为：

- 批 1 → `data/funds/daily_sh.csv`
- 批 2 → `data/funds/daily_sz.csv`

说明：iFinD 返回的 CSV 由「概览表 + 明细表」两段拼接，脚本按第二段的列顺序解析，因此不要改动查询字段顺序。

3. **重算并生成产物**

```bash
python3 scripts/parse_funds.py        # 解析 iFinD CSV，自动识别已完成交易日（当日盘中行会重复昨日数据，按成交额为空自动剔除）
python3 scripts/build_pcf.py          # 标准化全部 PCF -> data/pcf/<code>/<date>.json
python3 scripts/fetch_stock_prices_tx.py  # 补充新进入 PCF 的股票并刷新日线收盘价（腾讯行情）
python3 scripts/analytics.py          # 规模/资金拆解 + PCF 日度调仓（含申赎单位归一）
python3 scripts/build_dashboard.py    # 生成 HTML 日报
python3 scripts/export_excel.py       # 生成 Excel 数据包
```

4. **校验与汇报**

- 打开 HTML 预览，确认无 JS 报错；核对：
  - 18 只合计规模与最新交易日一致；上市首日（2026-11-23）应为 301.37 亿元 / 304.89 亿份（与公开报道核对）；
  - 最新一日调仓记录覆盖 16 只样本（581060、581080 暂无历史 PCF，仅最新持仓与规模）；
  - 每日调仓汇总表中新进/剔除/增持/减持/买入/卖出/净买入全部有值。
- 向用户简要汇报：最新合计规模、日变动拆解（申赎 vs 净值）、当日调仓净买入与广度、净买入/净卖出居前个股、数据覆盖说明。

## 口径要点

- 日度调仓 = 相邻两期 PCF（T 日盘前 vs T−1 日盘前）成份股数量差，对应 **T−1 交易日** 的调仓；金额 = 数量变化（按申赎单位变化归一）× 当日收盘价。
- 158901（富国）与 158908（天弘）曾调整最小申赎单位（200 万份 ↔ 300 万份），脚本以 PCF 显式 `creation_unit` 为准并做归一化，避免误判为大幅调仓。
- 估算仓位 = Σ(PCF 成份股数量 × 收盘价) ÷ 最小申赎单位净值，可能因现金差额略高于 100%。
- 估算申赎净流入 =（当日份额 − 前日份额）× 前日单位净值；净值贡献 = 当日份额 ×（当日净值 − 前日净值）；上市首日以发行 20 亿份、面值 1.00 元作为前值。

## 数据源与已知限制

- 规模/份额/净值/行情：同花顺 iFinD（T 日盘后更新；盘中查询当日日频数据不会更新）。
- PCF：深交所 `reportdocs.static.szse.cn/files/text/etf/ETF<code><yyyymmdd>.txt`；上交所 `query.sse.com.cn/etfDownload/downloadETF2Bulletin.do`（仅最新一日）；摩根/汇添富/华安/华夏/易方达/平安/华泰柏瑞基金官网历史 PCF 接口。
- 个股收盘价：腾讯行情日线（不复权）。
- **待接入**：永赢（581060）、招商（581080）历史 PCF 源。招商官网接口需要前端签名（SM3/SM4），永赢为 SPA 页面，暂未逆向；当前仅通过上交所最新清单纳入其最新持仓与规模，不参与历史调仓汇总。若后续拿到历史 PCF，将其标准化 JSON 放入 `data/pcf/<code>/<date>.json` 后依次运行 `analytics.py`、`build_dashboard.py`、`export_excel.py` 即可自动回溯。
