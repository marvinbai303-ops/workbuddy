# 项目长期记忆

## 工作区架构（重要，勿混淆）

用户在本机上并行使用两个 AI 工作区，**刻意保持隔离**：

| | WorkBuddy 工作区 | Codex 工作区 |
|---|---|---|
| 本地路径 | `/Users/yangguang/Documents/Workbuddy` | `/Users/yangguang/Documents/Codex/workspace` |
| GitHub 仓库 | `marvinbai303-ops/workbuddy`（main 分支，SSH） | `marvinbai303-ops/workspace` |
| 其他远程 | Gitee `marvinbai/workbuddy`（私有，与 GitHub 并行的第二备份，2026-12-15 接入） | Gitee `marvinbai/workspace`（作为主远程） |
| 职责 | 只放 WorkBuddy 自己产出的内容 | 用户的既有研究资料与 Codex 产出 |

**约定**：两个工作区互不推送对方内容。WorkBuddy 侧不要往 `workspace` 仓库写入或同步。

## Git / 网络约定

- **直连 GitHub 极慢（约 20–30 KB/s）**，国内环境。大文件传输必须走加速镜像。
- 已验证可用的镜像：`https://gh-proxy.com/`（约 5.7 MB/s，首选）、`https://ghfast.top/`（约 2.4 MB/s）。`ghproxy.net`、`hub.gitmirror.com`、`gh.llkk.cc` 不可用。
- 镜像用法：`https://gh-proxy.com/https://github.com/<owner>/<repo>.git`，支持 git 协议且哈希可校验。**注意：镜像只代理 HTTPS，不代理 SSH**。
- 惯用配置模式：`remote.origin.url` 指向镜像（fetch 快），`remote.origin.pushurl` 指向直连（保留认证）。
- **WorkBuddy 工作区采用三远端同步**（2026-12-15 起）：
  - `origin` = `git@github.com:marvinbai303-ops/workbuddy.git`（SSH，GitHub 主通道）
  - `origin-https` = fetch 走 `gh-proxy.com` 镜像、push 走 GitHub 直连（GitHub 备用通道）
  - `gitee` = `https://gitee.com/marvinbai/workbuddy.git`（Gitee 私有仓，凭据在 macOS 钥匙串 `marvinbai`，无需 PAT；国内直连快）
  - 同步逻辑固化在仓库内 `tools/sync-all.sh`（`.workbuddy/sync-all.sh` 与旧名 `.workbuddy/sync-to-github.sh` 均为其入口），自动遍历全部 remote：镜像活跃工作区 → 提交 → 拉取（成功一个即止）→ 推送全部远端 → 回读校验。退出码 0=全部成功 / 1=拉取失败或全不可达 / 2=推送全失败 / 3=部分失败或校验不一致。任何情况不强推。
  - 活跃工作区镜像：`tools/sync_workbuddy_workspace.py` 把 `~/WorkBuddy`（排除 `市场交易信号研究/douyin_research`、`Worktrees`、`.workbuddy`、音视频、缓存、>30MB）硬链接到仓库 `08_活跃工作区/`；新电脑恢复用 `tools/restore_workbuddy_workspace.sh`。说明见仓库根 `README.md`。
  - 自动任务「WorkBuddy 工作区同步到 GitHub + Gitee」每日 12:00 执行 `./.workbuddy/sync-all.sh`。
  - 已实测：把 origin 指向不存在的仓库后，脚本能自动切到 `origin-https` 完成同步。
- **注意**：`gh-proxy.com` 会拒绝仓库名为 `-` 的仓库（返回 403「Web page content is not allowed」），该仓库只能用 SSH 直连。
- **SSH 密钥（重要）**：本机可用的 GitHub 密钥是 `~/.ssh/id_ed25519_codex_workspace_backup`（注释 `codex-workspace-backup-2026-07-16`，指纹 `SHA256:nVJBzajxL1OqYCPAC9IF+xsTz065kAihOpNGm7fzLkM`），认证账号 `marvinbai303-ops`。
  - 该文件名**不是默认路径**（不是 `id_ed25519`），所以 ssh 不会自动使用，必须在仓库本地配置 `core.sshCommand` 显式指定 `-i`。
  - 本机**没有** `~/.ssh/config`。
- **HTTPS 推送凭证**：本机已装 `gh` CLI 并认证为 `marvinbai303-ops`（scope：gist / read:org / repo / workflow）。走 HTTPS 时可在仓库本地设 `credential.helper = !gh auth git-credential` 免 PAT。
- `.workbuddy/` 是 WorkBuddy 本地专用数据目录，**默认不提交到 git**；唯一例外是 `09_WorkBuddy配置/` 下的跨机迁移镜像（账号 profile、实体 skills、各项目 `.workbuddy/memory`），已用 `.gitignore` 例外规则放行。凭据/会话/缓存仍永不提交。
  - 镜像脚本 `tools/sync_workbuddy_config.py`：profile（~/.workbuddy/user-*，排除 user-display）、skills（仅实体目录，跳过 hithink-finance-* 符号链接）、memory（Documents_Workbuddy 与 WorkBuddy 两工作区项目记忆，排除 Worktrees）。恢复脚本 `tools/restore_workbuddy_config.sh`。
  - 不同步：auth/keyblob/connectors/security/storage、binaries(1.4G)/app/plugins(270M)/extensions、cache/logs/traces/blobs/file-history、projects(388M) 与 workspace/sessions(147M) 会话记录、workbuddy.db。

## 用户业务背景

量化分析师，主攻「指数趋势动量轮动」策略的回测与组合管理。核心资料包括：玄驹竞速组合、样板间投顾组合、FOF 穿透、产业趋势研究、基金经理调研、选股素材、行业温度计等。
正在进行从本地 Excel 手动计算向同花顺 iFinD API 自动化的迁移，**数据保真验证是硬性验收标准**，不接受回测结果与原数据有任何精度差异。
