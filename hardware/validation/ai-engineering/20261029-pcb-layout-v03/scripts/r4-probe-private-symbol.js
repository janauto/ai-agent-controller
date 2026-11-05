await eda.dmt_EditorControl.activateDocument('f23f330afa40ba2e@fcdb968b44ed42aea16e526ed94a0932');
if((await eda.dmt_SelectControl.getCurrentDocumentInfo()).uuid!=='f23f330afa40ba2e')throw Error('Wrong R4');
const component=await eda.sch_PrimitiveComponent.create({libraryType:'2',libraryUuid:'97be4eb72ce146b1b2c83b2b56b91851',uuid:'b8102689d17c4fb9b4f6a960d384fba3'},2500,2500,undefined,270,false,false,false);
if(!component)throw Error('Cannot instantiate private symbol');
return {component,pins:await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(component.getState_PrimitiveId())};
