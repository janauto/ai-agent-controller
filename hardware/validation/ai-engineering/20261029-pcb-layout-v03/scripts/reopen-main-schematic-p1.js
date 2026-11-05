if(identity.uuid!=='84f6d612d3f054de')throw Error('Wrong R5 P1');
if(!await eda.sch_Document.save())throw Error('Save failed');
const closed=await eda.dmt_EditorControl.closeDocument(identity.tabId);
await eda.dmt_EditorControl.openDocument('84f6d612d3f054de');
await eda.dmt_EditorControl.activateDocument('84f6d612d3f054de@fcdb968b44ed42aea16e526ed94a0932');
return {closed,identity:await eda.dmt_SelectControl.getCurrentDocumentInfo()};
