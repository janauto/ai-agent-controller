const plan=__PLAN__;
const expectedRecords=__RECORDS__;
if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong PCB');
const before=await eda.sys_FileManager.getDocumentSource();
const records=before.split('\n').filter(s=>s.includes('||')).map(s=>{const [h,b]=s.split('||');return {h:JSON.parse(h),b:JSON.parse(b.replace(/\|$/,''))};});
if(records.filter(r=>r.h.type==='LINE').length!==184||records.filter(r=>r.h.type==='VIA').length!==25)throw Error('Unexpected route count; do not duplicate');
for(const expected of expectedRecords){
 const actual=records.find(r=>r.h.type===expected[1]&&r.h.id===expected[0]);
 if(!actual)throw Error('Missing old primitive '+expected[0]);
 const b=actual.b;
 const actualTuple=actual.h.type==='LINE'?[actual.h.id,'LINE',b.netName,b.layerId,b.startX,b.startY,b.endX,b.endY,b.width,b.locked]:[actual.h.id,'VIA',b.netName,b.centerX,b.centerY,b.holeDiameter,b.viaDiameter,b.topSolderExpansion,b.bottomSolderExpansion,b.locked];
 if(JSON.stringify(actualTuple)!==JSON.stringify(expected))throw Error('Changed old geometry '+expected[0]);
}
if((await eda.pcb_PrimitiveComponent.getAll()).length!==56)throw Error('Component count mismatch');
const move=plan.component_moves[0];
const c=JSON.parse(JSON.stringify(await eda.pcb_PrimitiveComponent.get(move.id)));
if(c.designator!==move.ref||Math.abs(c.x-move.old_x_mil)>.0001||Math.abs(c.y-move.old_y_mil)>.0001||c.rotation%360!==move.old_rotation)throw Error('Unexpected C11 pose');
const moved=await eda.pcb_PrimitiveComponent.modify(move.id,{x:move.new_x_mil,y:move.new_y_mil,layer:c.layer,rotation:move.new_rotation,primitiveLock:c.primitiveLock});
if(!moved)throw Error('C11 rotation failed');
const lines=[],vias=[];
for(const r of plan.lines){const l=await eda.pcb_PrimitiveLine.create(r.net,r.layer,r.a[0]/.0254,r.a[1]/.0254,r.b[0]/.0254,r.b[1]/.0254,r.width/.0254,false);if(!l)throw Error('Line creation failed');lines.push(l);}
for(const r of plan.vias){const v=await eda.pcb_PrimitiveVia.create(r.net,r.xy[0]/.0254,r.xy[1]/.0254,r.drill/.0254,r.diameter/.0254,undefined,null,{topSolderMask:-1000,bottomSolderMask:-1000},false);if(!v)throw Error('Via creation failed');vias.push(v);}
const rebuilt=[];for(const q of await eda.pcb_PrimitivePour.getAll())rebuilt.push(await q.rebuildCopperRegion());
if(!await eda.pcb_Document.save())throw Error('Save failed');
return {identity,before,moved,lines,vias,rebuilt,restore:'22-power-footprints-radius-R2.epro2',scope:plan.scope};
