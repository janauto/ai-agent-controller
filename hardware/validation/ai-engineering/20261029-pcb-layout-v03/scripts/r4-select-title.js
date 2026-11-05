await eda.dmt_EditorControl.activateDocument('f23f330afa40ba2e@fcdb968b44ed42aea16e526ed94a0932');
if((await eda.dmt_SelectControl.getCurrentDocumentInfo()).uuid!=='f23f330afa40ba2e')throw Error('Wrong R4');
await eda.sch_SelectControl.doSelectPrimitives('a058c42edb353530');
return await eda.sch_SelectControl.getAllSelectedPrimitives_PrimitiveId();
