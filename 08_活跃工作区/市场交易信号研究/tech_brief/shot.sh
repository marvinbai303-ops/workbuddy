#!/bin/zsh
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
for V in A B C; do
  HTML="$DIR/out/v${V}_科技热点.html"
  PNG="$DIR/out/v${V}_科技热点.png"
  PROFILE="$(mktemp -d)/chrome-prof"
  rm -f "$PNG"
  "$CHROME" --headless=new --no-sandbox --disable-gpu --disable-dev-shm-usage \
    --user-data-dir="$PROFILE" --hide-scrollbars --force-device-scale-factor=1 \
    --window-size=1080,4200 --screenshot="$PNG" "file://$HTML" 2>/dev/null || true
  /usr/local/bin/python3 - "$PNG" <<'PY'
import sys
from PIL import Image
p=sys.argv[1]
im=Image.open(p).convert('RGB')
W,H=im.size
bg=im.getpixel((5,H-5))
y=H-1
while y>0:
    row=im.crop((0,y,W,y+1)).getcolors(maxcolors=200000)
    if not (len(row)==1 and row[0][1]==bg): break
    y-=1
bottom=min(H,y+64)
im.crop((0,0,W,bottom)).save(p)
print(p, '->', (W,bottom))
PY
done
