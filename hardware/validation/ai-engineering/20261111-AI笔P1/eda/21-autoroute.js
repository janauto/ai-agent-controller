const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!doc || doc.uuid !== '01508f7752c7066b') throw new Error('wrong doc');
await eda.pcb_Document.save();
const r = await eda.pcb_Document.autoRouting({layers: [1, 2], ignoreNets: ['GND', 'RF_IN', 'ANT_FEED']});
return r;
