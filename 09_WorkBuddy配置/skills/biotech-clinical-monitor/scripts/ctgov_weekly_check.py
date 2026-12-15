# [biotech-clinical-monitor 参考实现] 周检引擎（CT.gov API 分批查询）
# 来源：2026-05-12-task-2 实战工作区迁移；日期/路径类硬编码需按部署环境调整。

import urllib.request, json, time

BASE = "https://clinicaltrials.gov/api/v2/studies"

ncts = [
    # G1 Ascentage P3
    "NCT06104566", "NCT06319456", "NCT06389292", "NCT06641414", "NCT06051409", "NCT06423911",
    # G2 Ascentage P1/2
    "NCT03537482", "NCT03913949", "NCT04215809", "NCT05701306", "NCT04496349", "NCT04275518",
    "NCT04785196", "NCT03594422", "NCT05415098", "NCT06182969", "NCT07424833", "NCT07178912",
    "NCT04501120", "NCT05773586",
    # G3 IIT
    "NCT07255963", "NCT07398638", "NCT07459608", "NCT07552324", "NCT07597941", "NCT07601607",
    "NCT05495035", "NCT07159906", "NCT07508982",
    # G4 Akeso + Zai Lab
    "NCT06767514", "NCT07228832", "NCT07264075", "NCT07397338", "NCT07218146", "NCT07531095",
    # NEW Akeso gastric P3
    "NCT07700979",
]

baseline = {
    "NCT06104566": "2026-06-18", "NCT06319456": "2024-05-29", "NCT06389292": "2025-11-25",
    "NCT06641414": "2025-11-20", "NCT06051409": "2026-04-30", "NCT06423911": "2025-06-03",
    "NCT03537482": "2024-08-19", "NCT03913949": "2026-05-01", "NCT04215809": "2025-04-10",
    "NCT05701306": "2025-02-25", "NCT04496349": "2025-11-04", "NCT04275518": "2024-10-15",
    "NCT04785196": "2025-02-26", "NCT03594422": "2026-04-09", "NCT05415098": "2022-11-16",
    "NCT06182969": "2025-12-16", "NCT07424833": "2026-02-20", "NCT07178912": "2026-05-05",
    "NCT04501120": "2026-04-29", "NCT05773586": "2026-04-15",
    "NCT07255963": "2025-12-01", "NCT07398638": "2026-02-10", "NCT07459608": "2026-03-13",
    "NCT07552324": "2026-04-27", "NCT07597941": "2026-06-30", "NCT07601607": "2026-05-22",
    "NCT05495035": "2023-03-02", "NCT07159906": "2025-09-08", "NCT07508982": "2026-06-02",
    "NCT06767514": "2026-02-24", "NCT07228832": "2026-07-06", "NCT07264075": "2026-05-20",
    "NCT07397338": "2026-06-29", "NCT07218146": "2026-06-23", "NCT07531095": "2026-05-29",
    "NCT07700979": "2026-07-14",  # NEW - baseline = registration date, no prior
}

results = {}
for n in ncts:
    try:
        url = f"{BASE}/{n}?format=json"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=60) as r:
            d = json.load(r)
        p = d["protocolSection"]
        upd = p.get("statusModule", {}).get("lastUpdatePostDateStruct", {}).get("date", "")
        results[n] = upd
    except Exception as e:
        results[n] = f"ERROR:{e}"
    time.sleep(0.15)

print("=== CT.gov COMPARISON (36 trials) ===")
changes = []
errs = []
for n in ncts:
    base = baseline.get(n, "?")
    cur = results.get(n, "MISSING")
    if str(cur).startswith("ERROR"):
        errs.append((n, cur))
    flag = ""
    if str(cur) != str(base):
        flag = "  <<< CHANGED"
        changes.append((n, base, cur))
    print(f"{n}: base={base} | current={cur}{flag}")

print(f"\nFetched OK: {len([k for k,v in results.items() if not str(v).startswith('ERROR')])}/{len(ncts)}")
print(f"Changes: {len(changes)}")
for n, b, c in changes:
    print(f"  CHANGE {n}: {b} -> {c}")
if errs:
    print("ERRORS:")
    for n, e in errs:
        print(f"  {n}: {e}")

out = []
for n in ncts:
    out.append({"nct": n, "baseline": baseline.get(n), "current": results.get(n),
                "changed": str(results.get(n)) != str(baseline.get(n))})
with open("ctgov_check_v2.json", "w") as f:
    json.dump(out, f, indent=2)
print("\nWrote ctgov_check_v2.json")
