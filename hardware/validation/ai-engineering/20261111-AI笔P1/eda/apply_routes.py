#!/usr/bin/env python3
"""把 maze_router 的结果画到嘉立创 PCB 上：apply_routes.py <结果.json>
分批创建线段和过孔，每批回读数量；写入前校验文档 UUID。"""
import json, subprocess, sys
from pathlib import Path
HERE = Path(__file__).parent
res = json.load(open(sys.argv[1]))
results = res["results"] if isinstance(res, dict) else res
lines = [l for r in results if r.get("ok") for l in r["lines"]]
vias = list({(r["net"], v["x"], v["y"]): v for r in results if r.get("ok") for v in r["vias"]}.values())      # 几个地焊盘可以共用一个过孔
GUARD = "const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo(); if (!doc || doc.uuid !== '01508f7752c7066b') throw new Error('wrong doc');\nconst mm = v => v / 0.0254;\n"


def run(code):
    r = subprocess.run(["python3", str(HERE / "bridge.py"), "-"], input=GUARD + code, capture_output=True, text=True).stdout
    try:
        return json.loads(r)
    except Exception:
        return {"success": False, "error": r[:400]}


made = 0
for i in range(0, len(lines), 80):
    chunk = [[l["net"], {1: 1, 2: 2, 3: 15, 4: 16}[l["layer"]], l["x1"], l["y1"], l["x2"], l["y2"], l["w"]] for l in lines[i:i + 80]]
    r = run("const items = %s; let n = 0; for (const [net, layer, x1, y1, x2, y2, w] of items) { const o = await eda.pcb_PrimitiveLine.create(net, layer, mm(x1), mm(y1), mm(x2), mm(y2), Math.round(mm(w) * 10) / 10, false); if (!o) throw new Error('line failed ' + net); n++; } return n;" % json.dumps(chunk))
    if not r.get("success"):
        print("线段批次失败", i, r); sys.exit(1)
    made += r["result"]
vm = 0
for i in range(0, len(vias), 60):
    chunk = [[v["net"], v["x"], v["y"]] for v in vias[i:i + 60]]
    r = run("const items = %s; let n = 0; for (const [net, x, y] of items) { const o = await eda.pcb_PrimitiveVia.create(net, mm(x), mm(y), 12, 20) /* 孔 12 mil、外径 20 mil */; if (!o) throw new Error('via failed ' + net); await eda.pcb_PrimitiveVia.modify(o.getState_PrimitiveId(), {holeDiameter: 12, diameter: 20}) /* 本机实测：接口新建的过孔要再改写一次，连通性检查才认它 */; n++; } return n;" % json.dumps(chunk))
    if not r.get("success"):
        print("过孔批次失败", i, r); sys.exit(1)
    vm += r["result"]
after = run("return {lines: (await eda.pcb_PrimitiveLine.getAll()).length, vias: (await eda.pcb_PrimitiveVia.getAll()).length, saved: await eda.pcb_Document.save()};")
print(f"创建线段 {made}/{len(lines)}，过孔 {vm}/{len(vias)}；板上现有", after.get("result"))
