# 数据源映射与优先级（取数前必读）

> 本 skill 的诊断需要两类输入：**结构化数据**（财务/估值/行情/资金/股东）+ **信源材料**（研报/路演/小作文/舆情）。
> 本文档规定 WorkBuddy 下实际可用的数据源、优先级与工具名映射。取数时按此表查，不要凭记忆编造工具名。

## 一、优先级（铁律）

| 优先级 | 数据源 | 定位 |
|---|---|---|
| ① | **Wind（wind-finance）** | 结构化财务/估值/行情/资金/股东/新闻公告，**首选**。工具均为自然语言入参 |
| ② | **iFinD（ifind-mcp 或 ifind-finance-data）** | Wind 取不到、口径需交叉、或需高频/实时行情时用 |
| ③ | **妙想 mx-ds** | 研报/评级/新闻、宏观行业量价（商品价格、开工率等） |
| ③ | **知识星球 zsxq** | 买方小作文、路演纪要、社群舆情（`zsxq-cli`） |
| ③ | **ima** | 个人知识库、历史纪要、沉淀资料检索 |
| ③ | **快查 kuaicha** | 企业工商/股权/对外投资/司法风险（公司端双链验证） |
| ③ | **通达信 tdx** | 行情/K线/技术指标兜底 |

**三条硬纪律：**
1. **结构化数据绝不靠新闻/公告兜底**（该用 Wind/iFinD 取数值时，不用妙想新闻/公告工具编数）。
2. **信源材料绝不靠结构化数据编造**（研报观点、小作文、纪要只能来自新闻/星球/ima/用户喂，不能自己臆造）。
3. **Wind 优先，取不到再降级 iFinD，再不行才用补充源**；关键结论（尤其"兑现度""资金性质"）尽量 Wind + iFinD 双源交叉。

## 二、结构化数据映射（Wind → iFinD）

> Wind 工具 = `wind-finance` MCP（自然语言 `question` 入参）。
> iFinD 两条入口：`ifind-mcp` MCP 工具，或 `ifind-finance-data` skill 的 `call("stock", tool, params)`。

| 诊断维度 | 要什么 | Wind 工具（首选） | iFinD 工具（次选） |
|---|---|---|---|
| 兑现度 | 营收/毛利/净利同比增速、毛利率方向、分产品收入 | `get_stock_fundamentals` | `get_security_indicators`(market=A股) / `get_stock_summary`；或 `call("stock","get_stock_financials")` |
| 位置/估值 | PE/PB/PS 及**历史分位**、市值 | `get_stock_fundamentals`（含分位）/ `get_stock_price_indicators` | `get_security_indicators` / `get_stock_summary` |
| 产业链定位 | 主营构成、行业分类、概念标签 | `get_stock_basicinfo` | `get_stock_summary` / `search_securities` |
| 资金性质 | 机构持股、持股基金数、前十大股东、股东户数 | `get_stock_equity_holders` | `call("stock","get_stock_shareholders")` |
| 产能兑现 | 在建工程、固定资产趋势 | `get_stock_fundamentals` | `get_security_indicators` |
| 公司事件 | 分红/增发/增减持/解禁/ST | `get_stock_events` | `call("stock","get_stock_events")` |

## 三、行情/量价数据映射（时序错位、杠杆拥挤、排序有序度）

| 诊断维度 | 要什么 | Wind 工具（首选） | iFinD 工具（次选） |
|---|---|---|---|
| 时序错位 | 近 20/60/120 日区间涨跌幅 | `get_stock_technicals` / `get_stock_kline` | `call("stock","get_stock_performance")`（日频）；`security_highfreq_quotes` 仅日内 |
| 杠杆/拥挤 | 换手率、量能、龙虎榜、**融资余额** | `get_stock_price_indicators`（换手率等）/ `get_stock_technicals`（两融+龙虎榜） | `call("stock","get_stock_performance")` |
| 排序有序度 | 同链头部 5-8 只的区间涨幅 + **主力资金净流入** | `get_stock_price_indicators`（`近N日主力净流入额`，多标的逗号分隔）/ `get_stock_technicals` | `call("stock","get_stock_performance")` |
| 实时快照 | 最新价/涨跌幅/换手/量比 | `get_stock_price_indicators` | `security_highfreq_quotes`(data_mode=real_time) |

## 四、信源/舆情数据映射（Step 1 信源闸门的输入）

| 材料类型 | 首选来源 | 工具 |
|---|---|---|
| 卖方研报/评级/目标价 | 妙想 / Wind | `mx_finance_search_news` / `get_financial_news` |
| 公司公告/定期报告 | Wind / iFinD / 妙想 | `get_company_announcements` / `search_notice` / `mx_finance_search_notice` |
| 财经新闻/行业动态 | Wind / 妙想 | `get_financial_news` / `mx_finance_search_news` |
| **买方小作文/路演纪要** | 知识星球 / ima / 用户喂 | `zsxq-cli topic +search` / ima 知识库检索 / 直接读用户给的材料 |
| 舆情温度（讨论量/情绪词） | 星球 / 妙想 | `zsxq-cli topic +search` / `mx_finance_search_news` |

> 关键提醒：**一手订单/吨数/交付期/认证进度，skill 拿不到，只能靠你喂（星球纪要、ima 库、路演材料）**。这是博主私有数据护城河，务必靠外部材料补齐，别用代理指标硬凑。

## 五、宏观/行业量价映射（双链交叉验证用）

| 验证目的 | 首选来源 | 工具 |
|---|---|---|
| 行业景气/商品价格（多晶硅、碳酸锂、DRAM/NAND、气体等） | Wind EDB / iFinD / 妙想 | `natural_language_get_edb_data` / `fetch_edb`+`search_edb` / `mx_macro_data` |
| 企业工商/股权关系/对外投资/司法风险 | 快查 | kuaicha-search 工具 |

## 六、数据源标识（验证清单里标注用）

- 🟢 结构化数据可查：Wind / iFinD
- 🟡 需信源/纪要/舆情/调研：妙想新闻、星球、ima、快查、或用户喂
