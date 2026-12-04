# -*- coding: utf-8 -*-
"""从同花顺扶摇 CLI 批量拉取基金复权净值，落盘 raw/ths_fund_<code>.json。

用法：python3 取数.py [--skip-existing]
      默认每次全量重取（夜间跑批必须拿最新净值）；--skip-existing 只补缺
"""
import json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "raw")

CODES = """
000216 000917 001170 007044 007045 007817 007818 009993 013840 013841
014201 014202 015453 015454 016370 017488 017489 017612 019632 019633
019923 019924 161119 162214 003376 008015 008779 006594 017954 019919
070019 000884 090013 121010 007466 008114 016581 016371 017745
""".split()


def main():
    skip_existing = "--skip-existing" in sys.argv
    os.makedirs(RAW, exist_ok=True)
    ok, skip, fail = 0, 0, []
    for code in CODES:
        dst = os.path.join(RAW, "ths_fund_%s.json" % code)
        if skip_existing and os.path.exists(dst) and os.path.getsize(dst) > 200:
            skip += 1
            continue
        d = None
        # LOF/场内基金在扶摇里挂在 .SZ/.SH 下，场外基金走 .OF，逐个尝试
        for suf in (".OF", ".SZ", ".SH"):
            r = subprocess.run(["hithink-finance", "fund", "nav", "--thscode", code + suf,
                                "--range", "tyear", "--format", "json"],
                               capture_output=True, text=True, timeout=180)
            try:
                cand = json.loads(r.stdout)
                if cand.get("ok") and cand["data"]["item"]:
                    d = cand
                    break
            except Exception:
                continue
        if d is None:
            fail.append(code)
            continue
        with open(dst, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        ok += 1
    print("fetched=%d skipped=%d failed=%s" % (ok, skip, fail))


if __name__ == "__main__":
    main()
