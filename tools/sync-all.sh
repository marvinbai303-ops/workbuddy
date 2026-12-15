#!/bin/bash
# WorkBuddy 工作区多端同步：GitHub + Gitee 双备份
#
# 流程：镜像活跃工作区(08_活跃工作区) -> 提交本地改动 -> 拉取(任一远端成功即可)
#       -> 推送全部已配置远端 -> 回读远程哈希校验
# 设计要点：
#   1. 遍历仓库已配置的全部 remote（本机为 origin / origin-https / gitee），不写死远端名
#   2. 任何异常都不强推（不用 -f / --force），本地提交始终保留
#   3. 部分远端失败会如实报告并返回非 0，不会假报成功
#
# 退出码：0=全部远端成功  1=拉取失败或所有远端不可达  2=所有远端推送失败
#         3=部分远端推送失败或回读校验不一致

set -uo pipefail
export GIT_TERMINAL_PROMPT=0

REPO=$(cd "$(dirname "$0")/.." && pwd) || exit 1
cd "$REPO" || exit 1
BRANCH="main"
LOG="/tmp/_wb_sync_$$.log"

echo "=== WorkBuddy 同步  $(date '+%Y-%m-%d %H:%M:%S') ==="
echo "仓库: $REPO"
echo

# ---------- 0. 镜像活跃工作区与个人配置 ----------
echo "--- 镜像活跃工作区（~/WorkBuddy -> 08_活跃工作区）---"
if [ -d "$HOME/WorkBuddy" ] && [ -f tools/sync_workbuddy_workspace.py ]; then
  python3 tools/sync_workbuddy_workspace.py 2>&1 | sed 's/^/    /'
else
  echo "    ~/WorkBuddy 或镜像脚本不存在，跳过"
fi
echo
echo "--- 镜像个人配置与记忆（~/.workbuddy + 两工作区 memory -> 09_WorkBuddy配置）---"
if [ -d "$HOME/.workbuddy" ] && [ -f tools/sync_workbuddy_config.py ]; then
  python3 tools/sync_workbuddy_config.py 2>&1 | sed 's/^/    /'
else
  echo "    ~/.workbuddy 或配置镜像脚本不存在，跳过"
fi
echo

# ---------- 收集远端 ----------
REMOTES=()
while IFS= read -r r; do
  [ -n "$r" ] && REMOTES+=("$r")
done < <(git remote)
if [ ${#REMOTES[@]} -eq 0 ]; then
  echo "!! 未配置任何 git 远端，无法同步"
  exit 1
fi
echo "远端列表: ${REMOTES[*]}"
echo

# ---------- 1. 提交本地改动 ----------
CHANGED_FILES=""
echo "--- 提交本地改动 ---"
if [ -n "$(git status --porcelain)" ]; then
  git add -A
  CHANGED_FILES=$(git diff --cached --name-only)
  CNT=$(git diff --cached --name-only | wc -l | tr -d ' ')
  git diff --cached --name-status | head -15 | sed 's/^/    /'
  [ "$CNT" -gt 15 ] && echo "    ... 共 ${CNT} 个文件"
  if git commit -q -m "同步：$(date '+%Y-%m-%d')"; then
    echo "    已提交 $(git rev-parse --short HEAD)（${CNT} 个文件）"
  else
    echo "    提交失败"
    exit 1
  fi
else
  echo "    工作区干净，无新内容需要提交"
fi

# ---------- 2. 拉取 ----------
echo
echo "--- 拉取（依次尝试，成功一个即止）---"
REACHABLE=0
PULLED=""
HAD_BRANCH=0
for R in "${REMOTES[@]}"; do
  if ! REFS=$(git ls-remote --heads "$R" "$BRANCH" 2>/dev/null); then
    echo "    [$R] 无法连接，跳过"
    continue
  fi
  REACHABLE=$((REACHABLE + 1))
  if [ -z "$REFS" ]; then
    echo "    [$R] 远端尚无 $BRANCH 分支（待首次推送）"
    continue
  fi
  HAD_BRANCH=1
  if git pull --rebase "$R" "$BRANCH" >"$LOG" 2>&1; then
    echo "    [$R] 成功"
    PULLED="$R"
    break
  else
    echo "    [$R] 失败：$(tail -2 "$LOG" | tr '\n' ' ')"
    git rebase --abort >/dev/null 2>&1
  fi
done

if [ "$REACHABLE" = "0" ]; then
  echo
  echo "!! 所有远端均不可达（网络或凭证问题），本次不推送；本地提交已保留"
  exit 1
fi
if [ "$HAD_BRANCH" = "1" ] && [ -z "$PULLED" ]; then
  echo
  echo "!! 所有含 $BRANCH 分支的远端均拉取失败（可能冲突），本次不推送；本地提交已保留"
  exit 1
fi

# ---------- 3. 敏感文件名提示 ----------
if [ -n "$CHANGED_FILES" ]; then
  SUSPECT=$(echo "$CHANGED_FILES" | grep -Ei 'secret|credential|\.env|token|cookie|\.pem$|id_rsa' | sort -u || true)
  if [ -n "$SUSPECT" ]; then
    echo
    echo "!! 本次涉及疑似敏感文件，请人工确认："
    echo "$SUSPECT" | sed 's/^/    /'
  fi
fi

# ---------- 4. 推送全部远端 ----------
echo
echo "--- 推送 ---"
LOCAL=$(git rev-parse HEAD)
PUSH_OK=()
PUSH_FAIL=()
for R in "${REMOTES[@]}"; do
  if git push "$R" "$BRANCH" >"$LOG" 2>&1; then
    echo "    [$R] 成功"
    PUSH_OK+=("$R")
  else
    echo "    [$R] 失败：$(tail -3 "$LOG" | tr '\n' ' ')"
    PUSH_FAIL+=("$R")
  fi
done

if [ ${#PUSH_OK[@]} -eq 0 ]; then
  echo
  echo "!! 所有远端推送失败（未使用强推）。本地提交已保留，问题通常是网络或凭证"
  exit 2
fi

# ---------- 5. 回读远程校验 ----------
echo
echo "--- 回读校验（远程 == 本地 ${LOCAL:0:7}）---"
VERIFY_FAIL=0
for R in "${PUSH_OK[@]}"; do
  RSHA=$(git ls-remote --heads "$R" "refs/heads/$BRANCH" 2>/dev/null | awk '{print $1}' | head -1)
  if [ "$RSHA" = "$LOCAL" ]; then
    echo "    [$R] 一致"
  else
    echo "    [$R] 不一致：远程=${RSHA:0:7}"
    VERIFY_FAIL=1
  fi
done

echo
if [ "$VERIFY_FAIL" = "0" ] && [ ${#PUSH_FAIL[@]} -eq 0 ]; then
  echo "=== 同步完成  成功远端=${PUSH_OK[*]}  提交=${LOCAL:0:7} ==="
  exit 0
else
  echo "=== 部分完成  成功=${PUSH_OK[*]}  失败=${PUSH_FAIL[*]:-无}  校验失败=${VERIFY_FAIL} ==="
  exit 3
fi
