#!/bin/bash
# 新电脑一键恢复：把仓库 09_WorkBuddy配置/ 恢复到本机 ~/.workbuddy 与两个工作区
#
# 用法（在克隆好的仓库根目录执行）：
#   bash tools/restore_workbuddy_config.sh            # 仅补齐缺失文件（不覆盖本机已有）
#   bash tools/restore_workbuddy_config.sh --force    # 覆盖本机已有同名文件
#
# 恢复内容：账号资料(user-*) -> ~/.workbuddy/；skills -> ~/.workbuddy/skills/；
#          各项目 .workbuddy/memory -> ~/Documents/Workbuddy 与 ~/WorkBuddy 对应项目目录。

set -euo pipefail

REPO=$(cd "$(dirname "$0")/.." && pwd)
CFG="$REPO/09_WorkBuddy配置"
WB="$HOME/.workbuddy"
FORCE=0
[ "${1:-}" = "--force" ] && FORCE=1

if [ ! -d "$CFG" ]; then
  echo "!! 未找到 $CFG，请确认在 workbuddy 仓库根目录执行"
  exit 1
fi

copy_dir() { # $1=src $2=dst
  local src="$1" dst="$2"
  mkdir -p "$dst"
  if command -v rsync >/dev/null 2>&1; then
    if [ "$FORCE" = "1" ]; then rsync -a "$src"/ "$dst"/; else rsync -a --ignore-existing "$src"/ "$dst"/; fi
  else
    if [ "$FORCE" = "1" ]; then cp -R "$src"/. "$dst"/; else cp -Rn "$src"/. "$dst"/ 2>/dev/null || true; fi
  fi
}

echo "仓库：$REPO"

# 1) 账号资料 profile/<user-id> -> ~/.workbuddy/<user-id>
if [ -d "$CFG/profile" ]; then
  for d in "$CFG"/profile/user-*; do
    [ -d "$d" ] || continue
    uid=$(basename "$d")
    echo "profile: $uid -> $WB/$uid"
    copy_dir "$d" "$WB/$uid"
  done
fi

# 2) 技能 skills/<name> -> ~/.workbuddy/skills/<name>
if [ -d "$CFG/skills" ]; then
  echo "skills:  -> $WB/skills/"
  copy_dir "$CFG/skills" "$WB/skills"
fi

# 3) 项目记忆
if [ -d "$CFG/memory/Documents_Workbuddy" ]; then
  echo "memory:  -> $REPO (Documents/Workbuddy)"
  copy_dir "$CFG/memory/Documents_Workbuddy" "$REPO"
fi
if [ -d "$CFG/memory/WorkBuddy" ]; then
  echo "memory:  -> $HOME/WorkBuddy"
  copy_dir "$CFG/memory/WorkBuddy" "$HOME/WorkBuddy"
fi

echo "完成。提示：连接器生成的技能符号链接（如 hithink-finance-*）由 WorkBuddy/插件在登录后自动重建。"
