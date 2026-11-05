if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong board');
eda.pcb_SelectControl.clearSelected();
const cs=await eda.pcb_PrimitiveComponent.getAll();
await eda.pcb_SelectControl.doSelectPrimitives(cs.filter(x=>['U8','L1','C17','C18','C19','C20','R9'].includes(x.getState_Designator())).map(x=>x.getState_PrimitiveId()));
await eda.pcb_Layer.selectLayer(1);
return {identity};
