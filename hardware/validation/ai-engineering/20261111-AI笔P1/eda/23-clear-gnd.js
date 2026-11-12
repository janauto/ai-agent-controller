// 撤掉地网络的缝合：GND 短线、20 mil 的 GND 过孔（主控散热焊盘上 24 mil 的 9 个保留）、全部铺铜。信号线不动。
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!doc || doc.uuid !== '01508f7752c7066b') throw new Error('wrong doc');
const pours = await eda.pcb_PrimitivePour.getAll();
if (pours.length) await eda.pcb_PrimitivePour.delete(pours.map(o => o.getState_PrimitiveId()));
const lines = await eda.pcb_PrimitiveLine.getAll('GND');
if (lines.length) await eda.pcb_PrimitiveLine.delete(lines.map(o => o.getState_PrimitiveId()));
const vias = (await eda.pcb_PrimitiveVia.getAll('GND')).filter(v => v.getState_Diameter() < 23);
if (vias.length) await eda.pcb_PrimitiveVia.delete(vias.map(o => o.getState_PrimitiveId()));
return { removedPours: pours.length, removedLines: lines.length, removedVias: vias.length,
         left: { lines: (await eda.pcb_PrimitiveLine.getAll()).length, vias: (await eda.pcb_PrimitiveVia.getAll()).length }, saved: await eda.pcb_Document.save() };
