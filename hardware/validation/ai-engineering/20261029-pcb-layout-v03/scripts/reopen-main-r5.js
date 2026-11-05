if(identity.uuid!=='8d568d130b8828f8')throw Error('Wrong PCB');
if(!await eda.pcb_Document.save())throw Error('Save failed');
const closed=await eda.dmt_EditorControl.closeDocument(identity.tabId);
await eda.dmt_EditorControl.openDocument('8d568d130b8828f8');
await eda.dmt_EditorControl.activateDocument('8d568d130b8828f8@fcdb968b44ed42aea16e526ed94a0932');
return {closed,identity:await eda.dmt_SelectControl.getCurrentDocumentInfo()};
