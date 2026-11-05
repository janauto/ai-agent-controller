if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong PCB');
const c=(await eda.pcb_PrimitiveComponent.getAll()).find(x=>x.getState_Designator()==='U1');
const before=JSON.parse(JSON.stringify(c));
if(Math.abs(before.y*.0254-84.4050365)>.002)throw Error('Unexpected starting U1 coordinate; do not repeat delta');
const after=await eda.pcb_PrimitiveComponent.modify(before.primitiveId,{x:before.x,y:before.y+.5/.0254,layer:before.layer,rotation:before.rotation,primitiveLock:false});
if(!after)throw Error('Move failed');
if(!await eda.pcb_Document.save())throw Error('Save failed');
return {authorization:'User approved U1 +0.5mm, KEY_L/R/V width 9mm with mechanical review',before,after};
