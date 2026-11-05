if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong PCB');
const c=(await eda.pcb_PrimitiveComponent.getAll()).find(x=>x.getState_Designator()==='U1');
const before=JSON.parse(JSON.stringify(c));
if(Math.abs(before.y*.0254-84.9050365)>.002)throw Error('Unexpected starting U1 coordinate');
const after=await eda.pcb_PrimitiveComponent.modify(before.primitiveId,{x:before.x,y:before.y-.1/.0254,layer:before.layer,rotation:before.rotation,primitiveLock:false});
if(!after || !await eda.pcb_Document.save())throw Error('Move/save failed');
return {reason:'Refine approved +0.5mm to +0.4mm to retain existing 0.3mm copper-to-board edge rule',before,after};
