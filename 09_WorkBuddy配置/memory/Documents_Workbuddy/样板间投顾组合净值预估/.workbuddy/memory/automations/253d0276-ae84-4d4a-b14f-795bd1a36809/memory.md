# 守正&指增基金观察池 周报 · 执行记录

## 2026-12-14（区间 261207–261211）
- 结果：成功出图并发送 baixin@harvestwm.cn（主题「守正&指增基金观察池 周报（261207-261211）」，file_refs 附件）。
- 扶摇 CLI 已恢复正常（auth.status connected），全程走扶摇，无需 iFinD shim。
- prep 打印的 iFinD 清单：000510.CSI / 000905.SH / 000985.CSI / 701013.TI / 932000.CSI（表中 000905 仍标 iFinD）；
  5 码一次查询即得 CSV（curl -L --compressed 首次即成功），405 行/码，含周末自然日填充。
- 校验：POOL 42/7 子池、NAV 42/42、IDX 8/8、ALIGN lag=0、COVERAGE 42/42；遮蔽 10 格（006532、025312、070017、026757、026258 的 YTD+近1年）。
- 关键结论：全池 16/42 跑赢（38.1%），等权超额 +0.05pp、中位 -0.15pp；中证全指 +0.58%。
- Wind 复核：单只基金查询才准（多只批量问区间收益率会返回错误区间，本次 6 只批量结果全错，逐只重查后偏差 ≤0.01pp）。
  指数 000300 -0.40 / 000905 +1.12 / 000852 +1.09 / 000510 -0.12 / 000985 +0.58 全部对得上。

## 2026-12-07（区间 261130–261204）
- 结果：成功出图并发送 baixin@harvestwm.cn（主题「守正&指增基金观察池 周报（261130-261204）」，file_refs 附件）。
- 池子：7 子池 42 只（沪深300 5 / 中证500 5 / 中证1000 10 / 中证2000 3 / 微盘 6 / A500 7 / 偏股 6）。
- 校验：NAV 42/42、IDX 8/8、ALIGN lag=0、COVERAGE 42/42；遮蔽 6 格（006532、025312、070017 的 YTD+近1年，任职日不满区间）。
- 关键结论：全池 30/42 跑赢，等权超额 +0.31pp、中位 +0.27pp；中证全指 -0.13%。

### 本次遇到的故障（后续重用）
1. **扶摇 CLI OAuth 失效**：`hithink-finance` 报 `AUTH_REFRESH_UNCERTAIN`（retryable=false，需 `auth login` 重新扫码）。
   `reconnect_plugin` 在无人值守下被拒。恢复办法：本机执行 `hithink-finance auth login`。
2. **应急取数路径**（本次采用，可复用）：全部改走 iFinD MCP。
   - 指数：`get_security_indicators(market=指数)`，5 码/次；基金：`market=基金` + 「复权单位净值」，5 码/次。
   - 返回体文字被截断，必须 `curl -L --compressed -A curl/8.4.0` 下载 CSV（**首次 GET 常返回 HTML Error，需重试 2–3 次**）。
   - iFinD 的净值序列按自然日填充（周末=前一交易日值），对 `ret()` 的「前一交易日」取法无影响。
   - 写 `/tmp/shim/bin/hithink-finance` 适配层（读 /tmp/ic/cache.json 回放 CLI 的 JSON 契约），
     用 `PATH=/tmp/shim/bin:$PATH python3 指增周更.py run` 跑原脚本，**不改脚本、不改 PDF/PNG**。
   - 适配层需实现 `fund nav`、`index history`、`fund profile` 三个子命令；`size.json` 7 天内有效故 profile 实际未触发。
3. Wind 复核口径：`get_index_kline` 取 2026-11-27 收盘为基点（脚本用的就是上周五前一交易日），与本脚本 bench 一致。
