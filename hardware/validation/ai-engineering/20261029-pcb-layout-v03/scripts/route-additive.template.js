const plan=__PLAN__,expectedRecords=__RECORDS__,expectedComponents=__COMPONENTS__;
const baseline=__BASELINE__;
if(identity.uuid!==__PCB_UUID__)throw Error('Wrong PCB');
const before=await eda.sys_FileManager.getDocumentSource();
const records=before.split('\n').filter(s=>s.includes('||')).map(s=>{const [h,b]=s.split('||');return {h:JSON.parse(h),b:JSON.parse(b.replace(/\|$/,''))};});
if(records.filter(r=>r.h.type==='LINE').length!==baseline.lines||records.filter(r=>r.h.type==='VIA').length!==baseline.vias)throw Error('Unexpected route count');
for(const expected of expectedRecords){
 const actual=records.find(r=>r.h.type===expected[1]&&r.h.id===expected[0]);
 if(!actual)throw Error('Missing old primitive '+expected[0]);
 const b=actual.b;
 const tuple=actual.h.type==='LINE'?[actual.h.id,'LINE',b.netName,b.layerId,b.startX,b.startY,b.endX,b.endY,b.width,b.locked]:[actual.h.id,'VIA',b.netName,b.centerX,b.centerY,b.holeDiameter,b.viaDiameter,b.topSolderExpansion,b.bottomSolderExpansion,b.locked];
 if(JSON.stringify(tuple)!==JSON.stringify(expected))throw Error('Changed old geometry '+expected[0]);
}
const components=JSON.parse(JSON.stringify(await eda.pcb_PrimitiveComponent.getAll()));
const pose=c=>[c.primitiveId,c.designator,c.x,c.y,c.layer,((c.rotation%360)+360)%360,c.footprint.uuid,c.pads.map(p=>[String(p.padNumber),p.net]).sort((a,b)=>a[0].localeCompare(b[0],'en',{numeric:false}))];
if(components.length!==expectedComponents.length)throw Error('Component count mismatch');
for(const expected of expectedComponents){
 const c=components.find(c=>c.primitiveId===expected[0]);
 if(!c||JSON.stringify(pose(c))!==JSON.stringify(expected))throw Error('Component or net changed '+expected[1]);
}
const lines=[],vias=[];
for(const r of plan.lines){const l=await eda.pcb_PrimitiveLine.create(r.net,r.layer,r.a[0]/.0254,r.a[1]/.0254,r.b[0]/.0254,r.b[1]/.0254,r.width/.0254,false);if(!l)throw Error('Line creation failed');lines.push(l);}
for(const r of plan.vias){const v=await eda.pcb_PrimitiveVia.create(r.net,r.xy[0]/.0254,r.xy[1]/.0254,r.drill/.0254,r.diameter/.0254,undefined,null,{topSolderMask:-1000,bottomSolderMask:-1000},false);if(!v)throw Error('Via creation failed');vias.push(v);}
const rebuilt=[];for(const q of await eda.pcb_PrimitivePour.getAll())rebuilt.push(await q.rebuildCopperRegion());
if(!await eda.pcb_Document.save())throw Error('Save failed');
return {identity,before,lines,vias,rebuilt,baseline,scope:plan.scope};
