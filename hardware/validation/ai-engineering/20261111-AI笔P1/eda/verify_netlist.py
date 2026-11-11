#!/usr/bin/env python3
"""回读嘉立创原理图网表，与 schematic-plan.json 的期望逐脚比对。"""
import json, subprocess, sys, time
from pathlib import Path
HERE = Path(__file__).parent
plan = json.load(open(HERE / "schematic-plan.json"))
code = """const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!doc || doc.uuid !== '05ff7007846e7ce6') throw new Error('wrong doc');
const file = await eda.sch_ManufactureData.getNetlistFile('aipen', 'JLCEDA');
return await file.text();"""
r = json.loads(subprocess.run(["python3", str(HERE / "bridge.py"), "-"], input=code, capture_output=True, text=True).stdout)
if not r.get("success"):
    print(r); sys.exit(2)
n = json.loads(r["result"])
tag = sys.argv[1] if len(sys.argv) > 1 else time.strftime("%Y%m%d-%H%M%S")
(HERE.parent / "证据" / f"网表回读-{tag}.json").write_text(json.dumps(n, ensure_ascii=False, indent=1))
actual = {}
for c in n["components"].values():
    d = c["props"].get("Designator")
    for k, v in c["pinInfoMap"].items():
        actual[f"{d}.{k}"] = v.get("net") or ""
exp = plan["expect"]
# 未连接脚在网表里可能带自动网络名（$1Nxx），只要不与其它脚同网即视为悬空
count = {}
for v in actual.values():
    count[v] = count.get(v, 0) + 1
diff = []
for k, want in exp.items():
    got = actual.get(k)
    if got is None:
        diff.append((k, want, "缺失")); continue
    if want == "":
        if got and count[got] > 1:
            diff.append((k, "(悬空)", got))
    elif got != want:
        diff.append((k, want, got))
extra = sorted(set(actual) - set(exp))
nets = sorted(set(v for v in actual.values() if v and count[v] > 1))
print(f"器件 {len(n['components'])}，引脚 {len(actual)}，多脚网络 {len(nets)}")
print("差异：", diff if diff else "0")
print("多出的引脚：", extra if extra else "0")
sys.exit(1 if diff or extra else 0)
