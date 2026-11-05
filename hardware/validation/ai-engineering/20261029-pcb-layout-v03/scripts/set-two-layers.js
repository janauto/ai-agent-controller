if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong layout');
const before=await eda.pcb_Layer.getAllLayers();
const result=await eda.pcb_Layer.setTheNumberOfCopperLayers(2);
return {before,result,after:await eda.pcb_Layer.getAllLayers()};
