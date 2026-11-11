#!/usr/bin/env python3
"""运行 PCB DRC 并汇总。用法：drc.py <标签>；结果存到 证据/pcb-DRC-<标签>.json"""
import json, subprocess, sys
from pathlib import Path
HERE = Path(__file__).parent
tag = sys.argv[1]
code = """const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!doc || doc.uuid !== '01508f7752c7066b') throw new Error('wrong doc');
return await eda.pcb_Drc.check(true, false, true);"""
r = json.loads(subprocess.run(["python3", str(HERE / "bridge.py"), "-"], input=code, capture_output=True, text=True).stdout)
(HERE.parent / "证据" / f"pcb-DRC-{tag}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1))
if not r.get("success"):
    print(r); sys.exit(2)
res = r["result"]
def leaves(node, path):
    if isinstance(node, dict):
        if "list" in node and isinstance(node["list"], list):
            for it in node["list"]:
                yield from leaves(it, path + [str(node.get("name") or node.get("title") or "")])
        elif "errorType" in node or "explanation" in node or "ruleName" in node:
            yield path, node
        else:
            for k, v in node.items():
                if isinstance(v, (dict, list)):
                    yield from leaves(v, path)
    elif isinstance(node, list):
        for it in node:
            yield from leaves(it, path)
print("顶层：", [(x.get("name"), x.get("count")) for x in res] if isinstance(res, list) else type(res))
def show(group):
    for sub in group.get("list", []):
        if "list" in sub:
            for e in sub["list"]:
                ex = e.get("explanation", {}).get("param", {})
                print("   ", sub.get("name"), "|", e.get("layer"), "|", e.get("obj1", {}).get("suffix"), "<->", e.get("obj2", {}).get("suffix"), "|", ex.get("minDistance"), ex.get("shouldBe"), "| @(%.2f,%.2f)mm" % (e.get("pos", {}).get("x", 0) * 0.254, e.get("pos", {}).get("y", 0) * 0.254))
if isinstance(res, list):
    for g in res:
        if g.get("name") != "Connection Error":
            print(g.get("name"), g.get("count")); show(g)
        else:
            nets = [(s.get("name"), len(s.get("list", []))) for s in g.get("list", [])]
            print("未连通网络数：", len(nets), "条目", g.get("count"))
            if "-n" in sys.argv: print("   ", nets)
verbose = "-v" in sys.argv
if verbose:
    print(json.dumps(res, ensure_ascii=False)[:6000])
