const d=await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(d?.parentProjectUuid!=='da0f3deddf6b4ffa81a00b0b085918dd')throw Error('工程不匹配');
try {
 await eda.dmt_EditorControl.openDocument('9ad23b749a0c2b40');
 const doc=await eda.dmt_SelectControl.getCurrentDocumentInfo();
 if(doc?.uuid!=='9ad23b749a0c2b40')throw Error('产品PCB不匹配');
 const ids=await eda.pcb_PrimitiveComponent.getAllPrimitiveId();
 return {doc,componentIds:ids,timestamp:new Date().toISOString()};
} finally { await eda.dmt_EditorControl.openDocument('8c7883d2e7a5118d'); }
