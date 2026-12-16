# 美国通胀压力温度计 · 月度自动化执行记录

## 2026-11-19（首次记录，补跑；本期无新增数据）
- 最新可得月份仍为 2026-10，综合指数 60.12（中高压力），与 2026-11-16 已入库读数一致，未追加重复行。
- 本轮定位为「数据完整性复核」：四指标逐一回源核验，结论为 WGT 缺 2026-10、其余三项均已到 2026-10。

### 数据源变更（重要）
- 亚特兰大联储官网数据文件下载路径已迁移，任务书里的旧链接（`/-/media/Project/Atlanta/FRBA/Documents/datafiles/...`）现返回 404。
  - WGT 新链接：`https://www.atlantafed.org/-/media/Project/Atlanta/FRBA/Documents/research-and-data/data/wage-growth-tracker/wage-growth-data.xlsx`（读 `data_overall` 第2列 Overall）
  - 粘性价格新链接：`https://www.atlantafed.org/-/media/Project/Atlanta/FRBA/Documents/research-and-data/data/sticky-price/sticky-price-data.xlsx`（读 `Data` 表第13列 Sticky 12mo、第5列 Flexible 12mo）

### 口径执行要点
- WGT 官网文件 last-modified 2026-11-04，但序列仍止于 2026-09（3.9）；Wind G1168643、iFinD G012341449 同步止于 2026-09。故 2026-10 的 WGT 属「用最新可得值代入」，CSV 中该格为 2026-09 值的承接，非真实 10 月观测。
- Wind G1168643 实为「加权」口径 3MA，与基准「未加权」不一致（2026-09：Wind 4.2 vs 官方 3.9），仅作兜底，不可直接替换。
- BLS `api.bls.gov` 仍 403（Akamai 地域拦截）。通胀广度改用 FRED 非季调 8 大类指数（CPIFABNS/CPIHOSNS/CPIAPPNS/CPITRNNS/CPIMEDNS/CPIRECNS/CPIEDUNS + CPIOGSSL）自行计算同比。
- 2025-10 美国 CPI 因政府停摆整月缺失，算 2026-10 同比时以 2025-09 与 2025-11 几何均值插补基期；据此得广度 5/8 = 62.5%，与既有库内值吻合，验证通过。

### 待办
- WGT 2026-10 实际值公布后，需回填 CSV 该格并重算 2026-10 综合指数（当前 60.12 系按 3.90 代入）。
- 若后续能取到 BLS 200+ 细项，广度口径应切换为精确口径（基准 77），届时需重算全历史并换基准，不可与 8 大类混算。

## 2026-12-16（例行更新：推送 2026-11 读数）
- 综合指数 63.97（前值 60.12，+3.85），中高压力区间，2023-08 以来最高，1997 年以来约 93% 分位；已追加 CSV 2026-11 行并刷新看板（校验日 2026-12-16）。
- 数据完整性：四指标未同月。WGT 2026-11=3.90（官网 12-10 更新；源表 2026-10 为占位符 "." 缺失）；粘性/灵活 CPI 仍截至 2026-10（3.0944 / 6.2010，官网文件 last-modified 2026-11-10，尚未出 11 月）；广度 2026-11=75.0%（6/8，FRED 8 大类，食品饮料新超 3%，医疗服务/教育通信仍低于 3%）。
- 待办：粘性/灵活 CPI 的 2026-11 发布后需回溯重算 2026-11 综合指数（当前为混合月份拼接读数）；WGT 2026-10 缺失待官网说明。
