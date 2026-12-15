#!/bin/zsh
# 一键出图：刷新温度数据 → 生成 HTML → 截图 → 归档当日成品
# 用法： ./daily.sh
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"
PY=/usr/local/bin/python3

$PY refresh.py
$PY build.py
./shot.sh

DATE=$(date +%Y-%m-%d)
OUT="out/科技要闻与温度计_${DATE}.png"
cp "out/vC_科技热点.png" "$OUT"
mkdir -p data/news_archive
[ -f data/news.json ] && cp data/news.json "data/news_archive/${DATE}.json"
echo "DONE $DIR/$OUT"
