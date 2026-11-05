if(identity.uuid!=='183eade16289b6d5')throw Error('Wrong PCB');
if(!await eda.pcb_Document.save())throw Error('Save failed');
const closed=await eda.dmt_EditorControl.closeDocument(identity.tabId);
await eda.dmt_EditorControl.openDocument('183eade16289b6d5');
await eda.dmt_EditorControl.activateDocument('183eade16289b6d5@fcdb968b44ed42aea16e526ed94a0932');
return {closed,identity:await eda.dmt_SelectControl.getCurrentDocumentInfo()};
