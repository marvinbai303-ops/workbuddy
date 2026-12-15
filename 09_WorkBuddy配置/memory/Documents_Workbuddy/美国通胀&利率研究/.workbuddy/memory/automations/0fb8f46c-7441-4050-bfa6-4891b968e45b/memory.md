# 自动化任务执行记录：美国通胀压力温度计月度更新

## 2026-10-16（第1次执行）
- 结果：综合指数 54.72（2026-09），中高压力区间，环比 +1.21（上月 53.51）。
- 四指标均更新到 2026-09，数据完整，正常推送。
- 数据源：WGT/粘性/灵活CPI 用亚特兰大联储官网 xlsx；通胀广度用 FRED（BLS 8大类，CPIFABSL/CPIHOSSL/CPIAPPSL/CPITRNSL/CPIMEDSL/CPIRECSL/CPIEDUSL/CPIOGSSL）计算同比>3%大类占比。
- 已更新 CSV（追加 2026-09 行）和 HTML 看板（读数/分指标/图表数据）。

## 2026-11-16（第2次执行）
- 结果：综合指数 60.12（2026-10），中高压力区间，环比大幅上行 +5.40（上月 54.72）。
- 数据完整性：粘性CPI/灵活CPI/通胀广度均已更新到 2026-10；但 WGT 仅到 2026-09（官网发布约滞后一个月，10月值未出），已在推送中明确标注。
- 四指标最新值：WGT 3.9%（2026-09）、粘性CPI 3.09%、灵活CPI 6.20%、广度 62.5%（均为 2026-10）。
- 已更新 CSV（追加 2026-10 行）和 HTML 看板。

## 关键经验（务必沿用）
- ⚠️ 亚特兰大联储官网 xlsx 下载 URL 已变更（2026-11 生效）：
  - WGT 新路径：https://www.atlantafed.org/-/media/Project/Atlanta/FRBA/Documents/research-and-data/data/wage-growth-tracker/wage-growth-data.xlsx
  - 粘性/灵活CPI 新路径：https://www.atlantafed.org/-/media/Project/Atlanta/FRBA/Documents/research-and-data/data/sticky-price/sticky-price-data.xlsx
  - 旧路径（datafiles/chcs/...、datafiles/research/inflationproject/...）已 404，需从页面 HTML 用 `grep -oiE 'href="[^"]*\.xlsx"'` 重新抓取当前链接。
- ⚠️ WGT 发布滞后：每月官网 xlsx 中 WGT 数据比 CPI 滞后一个月（例如 11 月 16 日执行时，粘性/灵活CPI已到 2026-10，但 WGT 仍为 2026-09）。这属于正常数据滞后，非缺失，按任务规则标注即可，不得假设补齐。
- 通胀广度同比基准：因 2025-10 缺月（美国政府停摆），计算 2026-10 同比时用 2025-09 作基准替代。FRED 8 大类 CPI 数据存在 2025-10 空档，需注意。
- 通胀广度 = 8 大类同比>3% 个数占比（值必为 12.5% 的整数倍）。
- BLS 官网仍被 IP 墙（403）；FRED fredgraph.csv 可直接 curl 获取 8 大类指数水平值。
- Wind/iFinD connector 会话未连接，官网 xlsx + FRED 是主路径。
