#!/usr/bin/env python3
"""
自选股日报构建脚本（模板 v1）
用法：python3 build.py
读取同目录 watchlist_meta.json（自选股快照 + 主题簇 + priority），
注入 template.html，输出工作区根目录下的 HTML。
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
META = HERE / "watchlist_meta.json"
TPL = HERE / "template.html"


def main():
    meta = json.loads(META.read_text(encoding="utf-8"))
    # 补齐 priority 字段：P0=核心持仓 / P1=重点跟踪 / P2=观察池
    for s in meta["stocks"]:
        s.setdefault("priority", "未标注")
    meta["date"] = meta.get("date", "")
    out_name = f"自选股日报模板_v1_{meta['date'].replace('-', '')}.html"
    html = TPL.read_text(encoding="utf-8").replace(
        "__PAYLOAD__", json.dumps(meta, ensure_ascii=False, separators=(",", ":"))
    )
    out = ROOT / out_name
    out.write_text(html, encoding="utf-8")
    print(f"written: {out} ({out.stat().st_size/1024:.1f} KB), stocks={len(meta['stocks'])}")


if __name__ == "__main__":
    main()
