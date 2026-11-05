if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong PCB');
const before=await eda.sys_FileManager.getDocumentSource();
const records=before.split('\n').filter(s=>s.includes('||')).map(s=>{const [h,b]=s.split('||');return {h:JSON.parse(h),b:JSON.parse(b.replace(/\|$/,''))};});
if(records.filter(r=>r.h.type==='LINE').length!==184||records.filter(r=>r.h.type==='VIA').length!==25)throw Error('Unexpected route count; do not duplicate');
for(const expected of expectedRecords){
 const actual=records.find(r=>r.h.type===expected.h.type&&r.h.id===expected.h.id);
 if(!actual)throw Error('Missing old primitive '+expected.h.id);
 for(const key of Object.keys(expected.b))if(JSON.stringify(actual.b[key])!==JSON.stringify(expected.b[key]))throw Error('Changed old primitive '+expected.h.id+' field '+key);
}
const all=await eda.pcb_PrimitiveComponent.getAll();
if(all.length!==56)throw Error('Component count mismatch');
const selected=all.filter(c=>['U4','U5','U6'].includes(c.getState_Designator()));
if(selected.length!==3)throw Error('Missing selected IC');
for(const c0 of selected){const c=JSON.parse(JSON.stringify(c0));if(c.footprint.uuid!==footprints[c.designator].old)throw Error('Unexpected old footprint '+c.designator);}
for(const move of plan.component_moves){
 const c=JSON.parse(JSON.stringify(await eda.pcb_PrimitiveComponent.get(move.id)));
 if(c.designator!==move.ref||Math.abs(c.x-move.old_x_mil)>.0001||Math.abs(c.y-move.old_y_mil)>.0001)throw Error('Unexpected original placement');
}
const moved=[];
for(const move of plan.component_moves){
 const c=JSON.parse(JSON.stringify(await eda.pcb_PrimitiveComponent.get(move.id)));
 const result=await eda.pcb_PrimitiveComponent.modify(move.id,{x:move.new_x_mil,y:move.new_y_mil,layer:c.layer,rotation:c.rotation,primitiveLock:c.primitiveLock});
 if(!result)throw Error('Component move failed');moved.push(result);
}
// EDA-006: delete the verified old routes before adding overlapping replacements.
if(!await eda.pcb_PrimitiveLine.delete(plan.lines.map(r=>r.id)))throw Error('Old line deletion failed');
if(!await eda.pcb_PrimitiveVia.delete(plan.vias.map(r=>r.id)))throw Error('Old via deletion failed');
const remainingLines=await eda.pcb_PrimitiveLine.getAll(),remainingVias=await eda.pcb_PrimitiveVia.getAll();
if(remainingLines.some(r=>plan.remove_primitive_ids.includes(r.getState_PrimitiveId()))||remainingVias.some(r=>plan.remove_primitive_ids.includes(r.getState_PrimitiveId())))throw Error('Old route remnant remains');
const vias=[],lines=[];
for(const r of plan.vias){const v=await eda.pcb_PrimitiveVia.create(r.net,r.xy[0]/.0254,r.xy[1]/.0254,r.drill/.0254,r.diameter/.0254,undefined,null,{topSolderMask:-1000,bottomSolderMask:-1000},false);if(!v)throw Error('Via creation failed');vias.push(v);}
for(const r of plan.lines){const l=await eda.pcb_PrimitiveLine.create(r.net,r.layer,r.a[0]/.0254,r.a[1]/.0254,r.b[0]/.0254,r.b[1]/.0254,r.width/.0254,false);if(!l)throw Error('Line creation failed');lines.push(l);}
const ids=Object.fromEntries(selected.map(c=>[c.getState_PrimitiveId(),c.getState_Designator()]));
// Read AFTER route replacement so a source update cannot resurrect old routes.
const routedSource=await eda.sys_FileManager.getDocumentSource();let count=0;
const updated=routedSource.split('\n').map(line=>{
 if(!line.includes('||'))return line;
 const [h0,b0]=line.split('||'),h=JSON.parse(h0),b=JSON.parse(b0.replace(/\|$/,''));
 if(h.type==='ATTR'&&ids[b.parentId]&&b.key==='Footprint'){
  const f=footprints[ids[b.parentId]];if(b.value!==f.old)throw Error('Unexpected footprint attribute');
  b.value=f.new;count++;return h0+'||'+JSON.stringify(b)+'|';
 }
 return line;
}).join('\n');
if(count!==3)throw Error('Footprint attribute count mismatch');
if(!await eda.sys_FileManager.setDocumentSource(updated))throw Error('Source update failed');
const rebuilt=[];for(const q of await eda.pcb_PrimitivePour.getAll())rebuilt.push(await q.rebuildCopperRegion());
if(!await eda.pcb_Document.save())throw Error('Save failed');
return {identity,before,moved,lines,vias,footprints,count,rebuilt,restore:plan.restore};
