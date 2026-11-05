const plan=__PLAN__;
const expectedRecords=__RECORDS__;
if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong PCB');
const parse=source=>source.split('\n').filter(s=>s.includes('||')).map(s=>{const [h,b]=s.split('||');return {h:JSON.parse(h),b:JSON.parse(b.replace(/\|$/,''))};});
const before=await eda.sys_FileManager.getDocumentSource(),records=parse(before);
if(records.filter(r=>r.h.type==='LINE').length!==204||records.filter(r=>r.h.type==='VIA').length!==28)throw Error('Unexpected existing route count');
for(const expected of expectedRecords){
 const actual=records.find(r=>r.h.type===expected[1]&&r.h.id===expected[0]);
 if(!actual)throw Error('Missing old primitive '+expected[0]);
 const b=actual.b;
 const tuple=actual.h.type==='LINE'?[actual.h.id,'LINE',b.netName,b.layerId,b.startX,b.startY,b.endX,b.endY,b.width,b.locked]:[actual.h.id,'VIA',b.netName,b.centerX,b.centerY,b.holeDiameter,b.viaDiameter,b.topSolderExpansion,b.bottomSolderExpansion,b.locked];
 if(JSON.stringify(tuple)!==JSON.stringify(expected))throw Error('Changed old geometry '+expected[0]);
}
const components=JSON.parse(JSON.stringify(await eda.pcb_PrimitiveComponent.getAll()));
if(components.length!==56||components.find(c=>c.designator==='U6')?.footprint.uuid!=='8a56f9ba59db6df1')throw Error('Component baseline changed');
const controlNets=new Set(['I2C_SDA','I2C_SCL','CHG_INT','IMU_INT','MCU_EN','BOOT_N']);
const removed=records.filter(r=>['LINE','VIA'].includes(r.h.type)&&controlNets.has(r.b.netName));
if(removed.length!==131||removed.some(r=>!plan.remove_primitive_ids.includes(r.h.id)))throw Error('Control reroute scope mismatch');
if(!await eda.pcb_PrimitiveLine.delete(removed.filter(r=>r.h.type==='LINE').map(r=>r.h.id)))throw Error('Control line removal failed');
if(!await eda.pcb_PrimitiveVia.delete(removed.filter(r=>r.h.type==='VIA').map(r=>r.h.id)))throw Error('Control via removal failed');
if(parse(await eda.sys_FileManager.getDocumentSource()).some(r=>['LINE','VIA'].includes(r.h.type)&&controlNets.has(r.b.netName)))throw Error('Control route remnant remains; inspect before continuing');
const lines=[],vias=[];
for(const r of plan.lines){const l=await eda.pcb_PrimitiveLine.create(r.net,r.layer,r.a[0]/.0254,r.a[1]/.0254,r.b[0]/.0254,r.b[1]/.0254,r.width/.0254,false);if(!l)throw Error('Line creation failed');lines.push(l);}
for(const r of plan.vias){const v=await eda.pcb_PrimitiveVia.create(r.net,r.xy[0]/.0254,r.xy[1]/.0254,r.drill/.0254,r.diameter/.0254,undefined,null,{topSolderMask:-1000,bottomSolderMask:-1000},false);if(!v)throw Error('Via creation failed');vias.push(v);}
const rebuilt=[];for(const q of await eda.pcb_PrimitivePour.getAll())rebuilt.push(await q.rebuildCopperRegion());
if(!await eda.pcb_Document.save())throw Error('Save failed');
return {identity,before,components,removed,lines,vias,rebuilt,restore:plan.restore,scope:plan.scope};
