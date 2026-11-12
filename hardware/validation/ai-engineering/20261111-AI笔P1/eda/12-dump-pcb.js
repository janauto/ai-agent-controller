const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!doc || doc.uuid !== '01508f7752c7066b') throw new Error('wrong doc');
const J = o => JSON.parse(JSON.stringify(o));
const comps = await eda.pcb_PrimitiveComponent.getAll();
const pads = [];
for (const c of comps) { const j = J(c); const ps = await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(j.primitiveId); for (const p of ps || []) { const q = J(p); pads.push({d: j.designator, n: q.padNumber, x: q.x, y: q.y, layer: q.layer, net: q.net, pad: q.pad, hole: q.hole, rot: q.rotation}); } }
const lines = (await eda.pcb_PrimitiveLine.getAll()).map(l => { const j = J(l); return {id: j.primitiveId, net: j.net, layer: j.layer, x1: j.startX, y1: j.startY, x2: j.endX, y2: j.endY, w: j.lineWidth}; });
const vias = (await eda.pcb_PrimitiveVia.getAll()).map(v => { const j = J(v); return {id: j.primitiveId, net: j.net, x: j.x, y: j.y, hole: j.holeDiameter, dia: j.diameter}; });
let arcs = []; try { arcs = (await eda.pcb_PrimitiveArc.getAll()).map(J); } catch (e) {}
return {pads, lines, vias, arcs: arcs.length, comps: comps.map(c => { const j = J(c); return {d: j.designator, x: j.x, y: j.y, rot: j.rotation, layer: j.layer}; })};
