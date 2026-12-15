# WorkBuddy 工作区（多端同步备份库）

本仓库是 WorkBuddy AI 工作区产出内容的**总归档库**，同时充当**新电脑恢复源**。
所有文本、代码、报告、表格都在 git 里；视频、抽帧等大体积派生内容按设计不入库。

## 远端

| 远端名 | 地址 | 说明 |
|---|---|---|
| `gitee` | `https://gitee.com/marvinbai/workbuddy.git` | Gitee 私有仓（国内直连） |
| `origin` | `git@github.com:marvinbai303-ops/workbuddy.git` | GitHub（SSH） |
| `origin-https` | `https://github.com/marvinbai303-ops/workbuddy.git` | GitHub HTTPS 备用通道（fetch 走 gh-proxy 镜像） |

三个远端内容保持完全一致（同一提交哈希），任意一个都能完整恢复。

## 目录结构

| 目录 | 内容 |
|---|---|
| `00_索引/` | 归档总索引与操作日志 |
| `01_代码/` | 研究、回测、出图脚本 |
| `02_说明文档/` | 报告、方法论文档、说明 |
| `03_数据源/` | CSV/JSON 数据快照与原始数据 |
| `04_视频/`（不入库） | 抖音视频源文件，3.0GB，本地保留 |
| `05_转写稿/` | 视频逐字稿 |
| `06_报告与图表/` | 最终 HTML/PNG/Excel 成果 |
| `07_中间产物/`（不入库） | 抽帧、拼图等派生物，2.1GB，本地保留 |
| `08_活跃工作区/` | `~/WorkBuddy` 活跃工作区的硬链接镜像（`spaces/`、`2026-xx-xx-*` 会话目录、`etf_rotation`、`industry_thermometer`、`tech_brief` 等） |
| `09_WorkBuddy配置/` | `~/.workbuddy` 可迁移配置的硬链接镜像：`profile/`（账号资料）、`skills/`（实体技能）、`memory/`（两个工作区各项目 `.workbuddy/memory` 项目记忆） |
| `tools/` | 同步与恢复脚本 |

### 不入库的内容（git 无法承载或按约定本地保留）

- `04_视频/`：视频素材，单文件与总量均超出托管限制
- `07_中间产物/`：视频抽帧、总览拼图等可再生成的派生数据
- `03_数据源/douyin_research/formula_audit/`：抽帧与 OCR 派生数据
- `~/.workbuddy` 中的账号凭据与运行数据（`auth/`、`keyblob`、`connectors/`、`security/`、
  `binaries/`、`app/`、`plugins/`、`cache/`、`logs/`、`traces/`、`projects/` 会话记录、
  `workspace/sessions/`、`workbuddy.db` 等）不随仓库同步；只需同步的 `profile` / `skills` / `memory`
  已镜像到 `09_WorkBuddy配置/`（详见该目录 `_说明.md`）
- `.DS_Store`、`__pycache__`、`*.pyc`、Office 临时锁文件

## 日常同步（当前电脑）

自动：WorkBuddy 每日 12:00 的定时任务会执行 `./.workbuddy/sync-all.sh`，一次推送 GitHub + Gitee 并回读校验。

手动（等价）：

```bash
cd ~/Documents/Workbuddy
bash tools/sync-all.sh
```

脚本流程：镜像 `~/WorkBuddy` → `08_活跃工作区/`、镜像 `~/.workbuddy` 配置/技能/项目记忆 → `09_WorkBuddy配置/`（均为硬链接，不占额外磁盘）→ 提交本地改动 →
拉取（任一远端成功即可）→ 推送全部远端 → 回读远程哈希校验。**任何情况都不强推**。

退出码：`0` 全部成功；`1` 拉取失败或所有远端不可达；`2` 所有远端推送失败；`3` 部分远端失败或校验不一致。
无论退出码如何，本地提交都已保留，不会丢数据。

## 新电脑恢复步骤（换机 / 第二台 PC）

前提：已安装 WorkBuddy 并登录同一账号。

```bash
# 1. 克隆仓库到 WorkBuddy 归档库的标准位置
mkdir -p ~/Documents
git clone https://gitee.com/marvinbai/workbuddy.git ~/Documents/Workbuddy
#    GitHub 备用：git clone git@github.com:marvinbai303-ops/workbuddy.git ~/Documents/Workbuddy

# 2. 把活跃工作区内容恢复到 ~/WorkBuddy
cd ~/Documents/Workbuddy
bash tools/restore_workbuddy_workspace.sh          # 只补齐缺失文件
# bash tools/restore_workbuddy_workspace.sh --force  # 强制覆盖同名文件

# 2b. 恢复个人配置：账号资料、技能、两个工作区的项目记忆
bash tools/restore_workbuddy_config.sh
# bash tools/restore_workbuddy_config.sh --force  # 强制覆盖同名文件

# 3. 配置第二云端（推荐：Gitee 为 origin，再加 GitHub 为 github 远端）
git remote rename origin gitee
git remote add github git@github.com:marvinbai303-ops/workbuddy.git

# 4. 之后每次开工/收工
bash tools/sync-all.sh
```

> 说明：`tools/sync-all.sh` 会自动遍历仓库的全部 remote，不写死远端名，
> 因此新电脑上无论是 `origin=gitee` 还是 `origin=github` 都能正常工作。
> Windows 可用 Git Bash / WSL 执行同样命令。

## 双机协同注意

- **开工前先拉取**：`git pull --rebase`（或直接 `bash tools/sync-all.sh`，它先拉后推）。
- 两台电脑改同一文件会触发 rebase 冲突，脚本会中止 rebase 并保留本地提交，按提示手工解决后再同步。
- 仓库含研究数据，请保持 Gitee 仓库为**私有**；GitHub 侧当前为 public，建议在 GitHub 仓库设置中改为 Private。
- Gitee 免费仓库有容量上限（约 1GB），当前仓库约 100–200MB，正常使用可支撑较长时间；若持续增长需升级或定期清理旧快照。
