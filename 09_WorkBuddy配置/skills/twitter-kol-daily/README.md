# 推特科技大佬每日跟踪 —— 技能包

整理指定时间窗内科技/AI 领域关键人物在 Twitter/X 上的公开发言，核验后输出带投资映射的日报。

## 目录结构

```
推特科技大佬每日跟踪/
├── SKILL.md              # 完整流程说明（操作手册，先读它）
├── README.md             # 本文件
├── references/
│   └── handles.tsv       # 默认追踪名单（A/B/C 三组，27 个账号，含备注）
└── scripts/
    └── x_fetch.py        # 取数 + 核验脚本（仅依赖 Python 3 标准库）
```

## 快速上手

依赖：Python 3（脚本只用标准库，无需安装第三方包），网络可访问 `api.fxtwitter.com`。

1. 确定时间窗（北京时间，格式 `YYYY-MM-DD HH:MM`）。

2. 拉取名单内账号的时间线：

```bash
python scripts/x_fetch.py timeline \
  --handles references/handles.tsv \
  --start "2026-12-24 09:00" --end "2026-12-25 09:00" \
  --out "tmp/twitter_kol_接口取数_20261225_0900"
```

输出：`{前缀}.json`、`{前缀}.md`（全量帖文）、`{前缀}_{A|B|C}组摘要.md`（分组摘要）。

3. 核验要写进日报的帖子 ID（`x.com/<账号>/status/<数字>` 里的数字）：

```bash
python scripts/x_fetch.py status --ids 2001234567890123456 \
  --start "2026-12-24 09:00" --end "2026-12-25 09:00" \
  --out "tmp/twitter_kol_核验_20261225_0900"
```

4. 纯离线核对帖子 ID 对应的时间（不联网，永不失败）：

```bash
python scripts/x_fetch.py decode --ids 2001234567890123456
```

## 脚本要点

- 时间参数一律按北京时间（UTC+8）输入。
- `timeline` 默认 4 并发、0.6 秒随机抖动、最多翻 6 页、失败账号冷却 20 秒补跑 2 轮。
- 账号状态：`confirmed_posts`（窗内完整）、`confirmed_none`（确认无发言）、`partial`（部分覆盖）、`failed`（接口失败，需媒体检索兜底）。
- 任何异常都不抛出，退出码恒为 0，逐账号/逐帖记录状态。
- 接口域名可用环境变量 `X_FETCH_API` 覆盖。
- 已知局限：时间线不含"回复他人"的帖子；转推只给被转原帖时间。这两部分须靠媒体检索补齐。

完整方法（三层通道、分工、置信度分层、日报格式、注意事项）见 `SKILL.md`。
