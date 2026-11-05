const tab='f23f330afa40ba2e@fcdb968b44ed42aea16e526ed94a0932';
await eda.dmt_EditorControl.activateDocument(tab);
if((await eda.dmt_SelectControl.getCurrentDocumentInfo()).uuid!=='f23f330afa40ba2e')throw Error('Wrong R4');
eda.sch_SelectControl.clearSelected();
if(!await eda.sch_Document.save())throw Error('Save failed');
const closed=await eda.dmt_EditorControl.closeDocument(tab);
await eda.dmt_EditorControl.openDocument('f23f330afa40ba2e');
await eda.dmt_EditorControl.activateDocument(tab);
return {closed,identity:await eda.dmt_SelectControl.getCurrentDocumentInfo()};
