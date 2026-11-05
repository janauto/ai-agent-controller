await eda.dmt_EditorControl.activateDocument('f23f330afa40ba2e@fcdb968b44ed42aea16e526ed94a0932');
if((await eda.dmt_SelectControl.getCurrentDocumentInfo()).uuid!=='f23f330afa40ba2e')throw Error('Wrong R4');
eda.sch_SelectControl.clearSelected();
await eda.sch_SelectControl.doSelectPrimitives('33b0706977e442c3');
return await eda.sch_SelectControl.getAllSelectedPrimitives_PrimitiveId();
