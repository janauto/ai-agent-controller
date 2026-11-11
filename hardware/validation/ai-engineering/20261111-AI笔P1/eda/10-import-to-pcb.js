const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!doc || doc.uuid !== '01508f7752c7066b') throw new Error('wrong doc');
const r = await eda.pcb_Document.importChanges();
return {r, comps: (await eda.pcb_PrimitiveComponent.getAll()).length};
