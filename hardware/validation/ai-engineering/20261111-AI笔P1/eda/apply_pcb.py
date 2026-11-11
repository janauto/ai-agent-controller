#!/usr/bin/env python3
"""把 pcb-plan.json 下发到嘉立创 PCB：place（摆件）| outline（板框）。写入前校验文档 UUID。"""
import json, sys, time, urllib.request, urllib.error
from pathlib import Path
HERE = Path(__file__).parent
PLAN = json.load(open(HERE / "pcb-plan.json"))
DOC = "01508f7752c7066b"
GUARD = f"const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo(); if (!doc || doc.uuid !== '{DOC}') throw new Error('wrong doc');\n"


def call(code, timeout=120):
    req = urllib.request.Request("http://localhost:49620/execute", data=json.dumps({"code": GUARD + code}).encode(), headers={"Content-Type": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=timeout).read().decode())
    except urllib.error.HTTPError as e:
        return {"success": False, "error": e.read().decode(errors="replace")[:600]}
    except Exception as e:
        return {"success": False, "error": str(e)}


def place():
    items = list(PLAN["parts"].items())
    for i in range(0, len(items), 12):
        chunk = dict(items[i:i + 12])
        code = """const want = %s; const out = [];
const comps = await eda.pcb_PrimitiveComponent.getAll();
for (const c of comps) { const d = c.getState_Designator(); const w = want[d]; if (!w) continue; const m = await eda.pcb_PrimitiveComponent.modify(c.getState_PrimitiveId(), {layer: w.layer, x: w.x, y: w.y, rotation: w.rot, primitiveLock: false}); out.push([d, !!m]); }
return out;""" % json.dumps(chunk)
        t = time.time(); r = call(code)
        print(f"place {i // 12}: {'OK' if r.get('success') else 'FAIL'} {time.time() - t:.1f}s", r.get("error", "") if not r.get("success") else "", flush=True)
        if not r.get("success"):
            sys.exit(1)


def outline():
    mil = lambda v: round(v / 0.0254, 3)
    pts = PLAN["outline"]
    flat = [mil(pts[0][0]), mil(pts[0][1]), "L"]
    for x, y in pts[1:] + [pts[0]]:
        flat += [mil(x), mil(y)]
    code = """const old = (await eda.pcb_PrimitivePolyline.getAll()).filter(o => o.getState_Layer() === 11);  // getAll('', 11) 实测取不到，会留下重复板框
if (old.length) await eda.pcb_PrimitivePolyline.delete(old.map(o => o.getState_PrimitiveId()));
const poly = eda.pcb_MathPolygon.createPolygon(%s);
const r = await eda.pcb_PrimitivePolyline.create('', 11, poly, 0.1 / 0.0254, false);
return {removed: old.length, created: !!r, z: await eda.pcb_Document.zoomToBoardOutline()};""" % json.dumps(flat)
    print(call(code))


{"place": place, "outline": outline}[sys.argv[1]]()
