#!/bin/bash
# 新电脑一键恢复：把仓库内 08_活跃工作区/ 恢复回 ~/WorkBuddy
#
# 用法（在克隆好的仓库根目录执行）：
#   bash tools/restore_workbuddy_workspace.sh            # 仅补齐缺失文件，不覆盖本机已有文件
#   bash tools/restore_workbuddy_workspace.sh --force    # 覆盖本机已有同名文件
#   bash tools/restore_workbuddy_workspace.sh --target /path/to/WorkBuddy
#
# 说明：只恢复小体量活跃内容（约 25MB）。视频/抽帧/中间产物按设计不入库。

set -euo pipefail

REPO=$(cd "$(dirname "$0")/.." && pwd)
SRC="$REPO/08_活跃工作区"
TARGET="$HOME/WorkBuddy"
FORCE=0

while [ $# -gt 0 ]; do
  case "$1" in
    --force) FORCE=1; shift ;;
    --target) TARGET="$2"; shift 2 ;;
    -h|--help) sed -n '2,11p' "$0"; exit 0 ;;
    *) echo "未知参数：$1"; exit 1 ;;
  esac
done

if [ ! -d "$SRC" ]; then
  echo "!! 未找到 $SRC，请确认在 workbuddy 仓库根目录执行"
  exit 1
fi

mkdir -p "$TARGET"
echo "恢复源：$SRC"
echo "目标：  $TARGET"

if command -v rsync >/dev/null 2>&1; then
  if [ "$FORCE" = "1" ]; then
    rsync -a --exclude '_说明.md' "$SRC"/ "$TARGET"/
  else
    rsync -a --ignore-existing --exclude '_说明.md' "$SRC"/ "$TARGET"/
  fi
else
  # 无 rsync 时退化为 cp
  if [ "$FORCE" = "1" ]; then
    (cd "$SRC" && find . -type f ! -name '_说明.md' -print0 | while IFS= read -r -d '' f; do
        mkdir -p "$TARGET/$(dirname "$f")"; cp -p "$f" "$TARGET/$f"; done)
  else
    (cd "$SRC" && find . -type f ! -name '_说明.md' -print0 | while IFS= read -r -d '' f; do
        [ -e "$TARGET/$f" ] && continue
        mkdir -p "$TARGET/$(dirname "$f")"; cp -p "$f" "$TARGET/$f"; done)
  fi
fi

echo "完成。文件数：$(find "$TARGET" -type f | wc -l | tr -d ' ')"
