#!/usr/bin/env python3
"""把 schematic-plan.json 分批下发到嘉立创 EDA。

用法：apply_plan.py parts|ops [起始批号]
每批写入前校验文档 UUID；每批结果追加到 证据/apply-log.jsonl。
请求超时不代表没执行：先用 readback 回读，再决定是否续跑。
"""
import json, sys, time, urllib.request, urllib.error
from pathlib import Path

HERE = Path(__file__).parent
PLAN = json.load(open(HERE / "schematic-plan.json"))
LOG = HERE.parent / "证据" / "apply-log.jsonl"
DOC = "05ff7007846e7ce6"

JS_PARTS = r"""
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!doc || doc.uuid !== '__DOC__') throw new Error('wrong doc');
const items = __ITEMS__;
const out = [];
const have = new Set((await eda.sch_PrimitiveComponent.getAll()).map(c => c.getState_Designator()));
for (const p of items) {
  if (have.has(p.ref)) { out.push([p.ref, 'exists']); continue; }
  let dev = p.dev ? {libraryUuid: p.dev.lib, uuid: p.dev.uuid} : null;
  if (!dev) throw new Error('device not locked ' + p.ref);
  const c = await eda.sch_PrimitiveComponent.create(dev, p.x, p.y, '', p.rot, false, p.bom, true);
  if (!c) throw new Error('create failed ' + p.ref);
  const m = await eda.sch_PrimitiveComponent.modify(c.getState_PrimitiveId(), {designator: p.ref});
  out.push([p.ref, c.getState_PrimitiveId(), !!m]);
}
return out;
"""

JS_OPS = r"""
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!doc || doc.uuid !== '__DOC__') throw new Error('wrong doc');
const items = __ITEMS__;
const need = new Set(items.filter(o => o.ref).map(o => o.ref));
const pinmap = {};
if (need.size) {
  const all = await eda.sch_PrimitiveComponent.getAll();
  for (const c of all) { const d = c.getState_Designator(); if (!need.has(d)) continue; const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId()); pinmap[d] = {}; for (const p of pins) pinmap[d][p.pinNumber] = p; }
}
const V = {0: [1, 0], 180: [-1, 0], 90: [0, 1], 270: [0, -1]};
const r = v => Math.round(v * 100) / 100;
const pinOf = o => { const m = pinmap[o.ref]; if (!m) throw new Error('missing ref ' + o.ref); const p = m[o.pin]; if (!p) throw new Error('missing pin ' + o.ref + '.' + o.pin); return p; };
const flag = async (kind, net, x, y) => { const f = await eda.sch_PrimitiveComponent.createNetFlag(kind === 'gnd' ? 'Ground' : 'Power', net, x, y, 0, false); if (!f) throw new Error('flag failed ' + net); };
const out = [];
for (const o of items) {
  if (o.op === 'stub') {
    const p = pinOf(o); const v = V[((Math.round(p.rotation) % 360) + 360) % 360]; if (!v) throw new Error('rot ' + p.rotation);
    let len = o.len; if (v[0] < 0 && !o.flag) len = Math.max(len, Math.ceil((7.5 * o.net.length + 12) / 5) * 5);
    const x2 = r(p.x + v[0] * len), y2 = r(p.y + v[1] * len);
    const w = await eda.sch_PrimitiveWire.create([r(p.x), r(p.y), x2, y2], o.flag ? undefined : o.net); if (!w) throw new Error('wire failed ' + o.ref + '.' + o.pin);
    if (o.flag) await flag(o.flag, o.net, x2, y2);
    out.push('stub ' + o.ref + '.' + o.pin);
  } else if (o.op === 'pinwire') {
    const p = pinOf(o); const px = r(p.x), py = r(p.y); const [x, y] = o.to;
    const d2 = q => (q.x - x) ** 2 + (q.y - y) ** 2;
    for (const q of Object.values(pinmap[o.ref])) if (q !== p && d2(q) < d2(p)) throw new Error('pinwire: ' + o.ref + '.' + o.pin + ' 不是离主干最近的脚，器件朝向与设计不符');
    const line = (px === x || py === y) ? [px, py, x, y] : [px, py, px, y, x, y];
    const w = await eda.sch_PrimitiveWire.create(line); if (!w) throw new Error('pinwire failed ' + o.ref + '.' + o.pin);
    out.push('pinwire ' + o.ref + '.' + o.pin + ' ' + JSON.stringify(line));
  } else if (o.op === 'wire') {
    const w = await eda.sch_PrimitiveWire.create(o.pts.flat(), o.hide ? undefined : o.net); if (!w) throw new Error('wire failed ' + o.net);
    out.push('wire ' + o.net);
  } else if (o.op === 'flag') {
    await flag(o.kind, o.net, o.x, o.y); out.push('flag ' + o.net);
  } else if (o.op === 'text') {
    const t = await eda.sch_PrimitiveText.create(o.x, o.y, o.s, 0, null, null, o.size || null, !!o.bold, false, false, o.center ? 6 : 3);
    if (!t) throw new Error('text failed'); out.push('text');
  } else if (o.op === 'rect') {
    const q = await eda.sch_PrimitiveRectangle.create(o.x, o.y, o.w, o.h, 0, 0, '#49687C', null, 2); if (!q) throw new Error('rect failed'); out.push('rect');
  } else throw new Error('unknown op ' + o.op);
}
return out;
"""


def call(code, timeout=120):
    req = urllib.request.Request("http://localhost:49620/execute", data=json.dumps({"code": code}).encode(), headers={"Content-Type": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=timeout).read().decode())
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        try:
            return {"success": False, "error": json.loads(body)}
        except Exception:
            return {"success": False, "error": f"HTTP {e.code}: {body[:500]}"}
    except Exception as e:
        return {"success": False, "error": f"transport: {e}"}


def main():
    kind = sys.argv[1]
    start = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    only = int(sys.argv[3]) if len(sys.argv) > 3 else None
    # parts-lib：库器件；parts-pad：工程库焊线焊盘（会弹“工程库存在其他版本”对话框，需在界面选“使用工程库”）
    if kind.startswith("parts"):
        items = [p for p in PLAN["parts"] if bool(p.get("pad")) == (kind == "parts-pad")]
    elif kind == "wires":
        items = [o for o in PLAN["ops"] if o["op"] in ("stub", "pinwire", "wire", "flag")]
    elif kind == "rects":
        items = [o for o in PLAN["ops"] if o["op"] == "rect"]
    elif kind == "texts":
        items = [o for o in PLAN["ops"] if o["op"] == "text"]
    else:
        raise SystemExit("kind: parts-lib | parts-pad | wires | rects | texts")
    size = 6 if kind.startswith("parts") else 14
    tmpl = JS_PARTS if kind.startswith("parts") else JS_OPS
    batches = [items[i:i + size] for i in range(0, len(items), size)]
    for n, b in enumerate(batches):
        if n < start or (only is not None and n >= start + only):
            continue
        code = tmpl.replace("__DOC__", DOC).replace("__ITEMS__", json.dumps(b, ensure_ascii=False))
        t = time.time()
        res = call(code)
        ok = res.get("success")
        with open(LOG, "a") as f:
            f.write(json.dumps({"t": time.strftime("%F %T"), "kind": kind, "batch": n, "ok": ok, "res": res.get("result") or res.get("error")}, ensure_ascii=False) + "\n")
        print(f"{kind} 批 {n}/{len(batches) - 1}: {'OK' if ok else 'FAIL'} {time.time() - t:.1f}s", flush=True)
        if not ok:
            print(json.dumps(res, ensure_ascii=False)[:600])
            sys.exit(1)


main()
