if(identity.uuid!=='3b8c2b816491732f')throw Error('Wrong PCB');
if(!await eda.pcb_Document.save())throw Error('Save failed');
const closed=await eda.dmt_EditorControl.closeDocument(identity.tabId);
await eda.dmt_EditorControl.openDocument('3b8c2b816491732f');
await eda.dmt_EditorControl.activateDocument('3b8c2b816491732f@fcdb968b44ed42aea16e526ed94a0932');
return {closed,identity:await eda.dmt_SelectControl.getCurrentDocumentInfo()};
