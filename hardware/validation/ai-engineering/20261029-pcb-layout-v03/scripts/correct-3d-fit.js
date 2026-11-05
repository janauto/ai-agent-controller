if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong PCB');
const cs=await eda.pcb_PrimitiveComponent.getAll();const changes=[];
for(const [ref,dy] of [['C18',-.3],['R7',1],['R8',1]]){
 const c=cs.find(x=>x.getState_Designator()===ref);const before=JSON.parse(JSON.stringify(c));
 const expected=ref==='C18'?57.9:9.5;
 if(Math.abs(before.y*.0254-expected)>.002)throw Error('Unexpected pose '+ref);
 const after=await eda.pcb_PrimitiveComponent.modify(before.primitiveId,{x:before.x,y:before.y+dy/.0254,layer:before.layer,rotation:before.rotation,primitiveLock:false});
 if(!after)throw Error('Move failed '+ref);changes.push({ref,before,after});
}
if(!await eda.pcb_Document.save())throw Error('Save failed');return {changes,reason:'Clear conservative U8 body envelope and USB saddle interference; unchanged BOM/net/side'};
