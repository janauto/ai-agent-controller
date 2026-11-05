if(identity.uuid!=='c6595887f8b8953c')throw Error('Wrong PCB');
if(!await eda.pcb_Document.save())throw Error('Save failed');
const closed=await eda.dmt_EditorControl.closeDocument(identity.tabId);
await eda.dmt_EditorControl.openDocument('c6595887f8b8953c');
await eda.dmt_EditorControl.activateDocument('c6595887f8b8953c@fcdb968b44ed42aea16e526ed94a0932');
return {closed,identity:await eda.dmt_SelectControl.getCurrentDocumentInfo()};
