if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong PCB');
if(!await eda.pcb_Document.save())throw Error('Save failed');
const closed=await eda.dmt_EditorControl.closeDocument(identity.tabId);
await eda.dmt_EditorControl.openDocument('0133d0f8cb5cbe71');
await eda.dmt_EditorControl.activateDocument('0133d0f8cb5cbe71@fcdb968b44ed42aea16e526ed94a0932');
return {closed,identity:await eda.dmt_SelectControl.getCurrentDocumentInfo()};
