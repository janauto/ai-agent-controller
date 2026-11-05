await eda.dmt_EditorControl.openDocument('f23f330afa40ba2e');
await eda.dmt_EditorControl.activateDocument('f23f330afa40ba2e@fcdb968b44ed42aea16e526ed94a0932');
const current=await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(current.uuid!=='f23f330afa40ba2e')throw Error('Wrong R4 schematic');
const before=await eda.dmt_Schematic.getSchematicInfo('88316c89b881a29c');
const result=await eda.dmt_Schematic.modifySchematicName('88316c89b881a29c','Schematic1_1');
if(!await eda.sch_Document.save())throw Error('Save failed');
return {identity:current,before,result,after:await eda.dmt_Schematic.getSchematicInfo('88316c89b881a29c'),pcbs:await eda.dmt_Pcb.getAllPcbsInfo()};
