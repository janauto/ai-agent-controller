#!/usr/bin/env python3
"""把图上器件移动到 schematic-plan.json 里的坐标（只改坐标，不删不重放）。"""
import json, subprocess
from pathlib import Path
HERE = Path(__file__).parent
plan = json.load(open(HERE / "schematic-plan.json"))
want = {p["ref"]: [p["x"], p["y"]] for p in plan["parts"]}
code = """const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!doc || doc.uuid !== '05ff7007846e7ce6') throw new Error('wrong doc');
const want = %s; const moved = [];
for (const c of await eda.sch_PrimitiveComponent.getAll()) { const d = c.getState_Designator(); const w = want[d]; if (!w) continue; if (Math.abs(c.getState_X() - w[0]) > 0.01 || Math.abs(c.getState_Y() - w[1]) > 0.01) { const m = await eda.sch_PrimitiveComponent.modify(c.getState_PrimitiveId(), {x: w[0], y: w[1]}); moved.push([d, !!m]); } }
const after = {}; for (const c of await eda.sch_PrimitiveComponent.getAll()) { const d = c.getState_Designator(); if (want[d]) after[d] = [c.getState_X(), c.getState_Y()]; }
const off = Object.keys(want).filter(d => !after[d] || Math.abs(after[d][0] - want[d][0]) > 0.01 || Math.abs(after[d][1] - want[d][1]) > 0.01);
return {moved, off};""" % json.dumps(want)
print(subprocess.run(["python3", str(HERE / "bridge.py"), "-"], input=code, capture_output=True, text=True).stdout)
