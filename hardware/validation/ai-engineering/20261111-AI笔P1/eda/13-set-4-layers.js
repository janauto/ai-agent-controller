// 把主板改成四层：内层一整层做地，内层二走线。只改层数，不动器件。
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!doc || doc.uuid !== '01508f7752c7066b') throw new Error('wrong doc');
const before = (await eda.pcb_Layer.getAllLayers()).filter(l => [1, 2, 15, 16, 17].includes(l.id)).map(l => [l.id, l.name, l.type, l.layerStatus]);
const ok = await eda.pcb_Layer.setTheNumberOfCopperLayers(4);
const after = (await eda.pcb_Layer.getAllLayers()).filter(l => [1, 2, 15, 16, 17].includes(l.id)).map(l => [l.id, l.name, l.type, l.layerStatus]);
const saved = await eda.pcb_Document.save();
return { ok, before, after, saved };
