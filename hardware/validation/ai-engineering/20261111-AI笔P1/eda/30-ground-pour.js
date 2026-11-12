const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!doc || doc.uuid !== '01508f7752c7066b') throw new Error('wrong doc');
const mm = v => v / 0.0254;
const old = await eda.pcb_PrimitivePour.getAll();
if (old.length) await eda.pcb_PrimitivePour.delete(old.map(o => o.getState_PrimitiveId()));
const rect = (x0, y0, x1, y1) => eda.pcb_MathPolygon.createPolygon([mm(x0), mm(y0), 'L', mm(x1), mm(y0), mm(x1), mm(y1), mm(x0), mm(y1), mm(x0), mm(y0)]);
const made = [];
for (const [layer, name] of [[1, 'GND_TOP'], [2, 'GND_BOTTOM'], [15, 'GND_INNER1'], [16, 'GND_INNER2']]) { const p = await eda.pcb_PrimitivePour.create('GND', layer, rect(17.2, -5.6, 157.8, 5.6), 'solid', false, name, 5, mm(0.2), false); made.push(!!p); }
const rebuilt = [];
for (const q of await eda.pcb_PrimitivePour.getAll()) { const r = await q.rebuildCopperRegion(); rebuilt.push(!!r); }
return {removed: old.length, made, rebuilt, saved: await eda.pcb_Document.save()};
