#!/bin/zsh
# 用 Chrome 无头模式把走势图渲染成 PNG（供邮件附件使用）
# 用法: ./make_shot.sh
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
HTML="$DIR/out/科技温度计_近三年走势.html"
PNG="$DIR/out/科技温度计_近三年走势.png"
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
PROFILE="$(mktemp -d)/chrome-prof"

if [ ! -f "$HTML" ]; then
  echo "缺少 HTML: $HTML" >&2
  exit 1
fi
if [ ! -x "$CHROME" ]; then
  echo "未找到 Chrome: $CHROME" >&2
  exit 1
fi

rm -f "$PNG"
"$CHROME" \
  --headless=new --no-sandbox --disable-gpu --disable-dev-shm-usage \
  --user-data-dir="$PROFILE" \
  --hide-scrollbars \
  --window-size=1400,980 \
  --screenshot="$PNG" \
  "file://$HTML" 2>/dev/null || true

if [ -s "$PNG" ]; then
  echo "OK $(basename "$PNG") $(du -h "$PNG" | cut -f1)"
else
  echo "截图失败" >&2
  exit 1
fi
