const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!doc || doc.uuid !== '01508f7752c7066b') throw new Error('wrong doc');
const comps = await eda.pcb_PrimitiveComponent.getAll();
const out = [];
for (const c of comps) {
  const j = JSON.parse(JSON.stringify(c));
  const pads = await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(j.primitiveId);
  out.push({id: j.primitiveId, d: j.designator, x: j.x, y: j.y, rot: j.rotation, layer: j.layer, fp: j.footprint && j.footprint.name, pads: (pads || []).map(p => { const q = JSON.parse(JSON.stringify(p)); return {n: q.padNumber, x: q.x, y: q.y, net: q.net, layer: q.layer, pad: q.pad, hole: q.hole, rot: q.rotation}; })});
}
return out;
