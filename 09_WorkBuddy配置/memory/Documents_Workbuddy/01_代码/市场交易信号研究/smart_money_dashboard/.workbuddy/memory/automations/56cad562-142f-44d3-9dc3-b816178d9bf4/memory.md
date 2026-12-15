# 自动化：扶摇 vs 主链路 收盘全量校验（条件切换）

## 2026-11-19 首次执行
- 结果：PASS，已按授权切源至 hithink；source_mode.json 写入完成，今日正式库用扶摇值覆盖并重建页面。
- 关键数字：Δp -0.0024pp、Δq -0.0032pp、逐股方向一致率 99.978%（4,581/4,582）、相关 0.99986、同池 Δp +0.019pp。
- 教训 1：`fetch_eod.py --allow-heavy` 会把 flag 当日期（fetch_noon.DATE=argv[1]），必须写成 `fetch_eod.py YYYY-MM-DD --allow-heavy`；否则全量返回 0 行并触发两轮无效补取（≈1,530 次调用）后崩溃。
- 教训 2：该错误会耗尽 iFinD 配额，导致 `universe()` 失败；逐股层可从 `raw_noon/YYYY-MM-DD/` 缓存零调用重放恢复（按批名 eod_*/eodr*/eodst_* 汇总，按 code+time 去重后走 collect/build_recs）。
- 教训 3：扶摇涨跌幅用未除权昨收，除息日会与 iFinD 方向相反（当日 600141.SH）。分红旺季复核时注意。
- 待办：fetch_eod.py 参数解析待修；raw_noon/--allow-heavy、raw_noon/--date 为无效缓存。
