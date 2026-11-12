#!/usr/bin/env python3
"""分批自动布线：autoroute_stage.py <批名> <网络1,网络2,…> [最长等待秒数]

嘉立创的自动布线整板跑完若没全通会把结果全部丢弃（本机实测跑了 28 分钟后 0 条线），
所以改成每批只布少量网络、保留已有走线。布线在编辑器里异步执行，这里轮询它的结果。
"""
import json, subprocess, sys, time
from pathlib import Path
HERE = Path(__file__).parent
name, nets = sys.argv[1], sys.argv[2].split(",")
limit = int(sys.argv[3]) if len(sys.argv) > 3 else 420
GUARD = "const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo(); if (!doc || doc.uuid !== '01508f7752c7066b') throw new Error('wrong doc');\n"


def run(code):
    r = subprocess.run(["python3", str(HERE / "bridge.py"), "-"], input=GUARD + code, capture_output=True, text=True).stdout
    try:
        return json.loads(r)
    except Exception:
        return {"success": False, "error": r[:300]}


# 上一批还在跑就不能再发（实测：重叠启动会让前一批整批作废）
prev = run("return globalThis.__ar || null;")
if ((prev.get("result") or {}).get("state")) == "running":
    print("上一批还在运行，先等它结束：", prev["result"].get("stage")); sys.exit(3)
start = run("""const stage = %s; const t0 = Date.now(); globalThis.__ar = {state: 'running', stage, t0};
eda.pcb_Document.autoRouting({layers: [1, 2], RoutingNets: %s, existingPrimitiveMode: 'keep'}).then(r => { globalThis.__ar = {state: 'done', stage, result: r, ms: Date.now() - t0}; }).catch(e => { globalThis.__ar = {state: 'error', stage, error: String(e && e.message || e)}; });
return {started: true, lines: (await eda.pcb_PrimitiveLine.getAll()).length};""" % (json.dumps(name), json.dumps(nets)))
print(name, "开始", start.get("result") or start.get("error"), flush=True)
t0 = time.time()
res = None
while time.time() - t0 < limit:
    time.sleep(6)
    r = run("return globalThis.__ar;")
    st = (r.get("result") or {}).get("state")
    if st in ("done", "error") and r["result"].get("stage") == name:
        res = r["result"]; break
if res is None:
    print(name, "超过等待时间仍在运行，不保存、不继续；稍后用 autoroute_wait.py 查看"); sys.exit(4)
after = run("return {lines: (await eda.pcb_PrimitiveLine.getAll()).length, vias: (await eda.pcb_PrimitiveVia.getAll()).length, saved: await eda.pcb_Document.save()};")
out = {"stage": name, "nets": nets, "result": res, "after": after.get("result"), "wall_s": round(time.time() - t0, 1)}
with open(HERE.parent / "证据" / "autoroute-stages.jsonl", "a") as f:
    f.write(json.dumps(out, ensure_ascii=False) + "\n")
print(json.dumps(out, ensure_ascii=False))
