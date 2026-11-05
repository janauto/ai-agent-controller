const plan={"source_snapshot":"main-r7-backside-support-readback-r2.json","scope":"Apply independently checked Claude R3 capacitor orientation and amplifier gain-resistor placement recommendations","component_moves":[{"ref":"C9","id":"b46eeceb5cb4882e","from":{"x":3.4000008200000003,"y":60.80000032,"rotation":90,"layer":1},"to":{"x":3.4000008200000003,"y":60.80000032,"rotation":270,"layer":1}},{"ref":"C17","id":"dc7a9adb3e9144c7","from":{"x":17.30000096,"y":67.69999922,"rotation":0,"layer":1},"to":{"x":17.30000096,"y":67.69999922,"rotation":180,"layer":1}},{"ref":"C18","id":"c76ce2f9e65237c0","from":{"x":18.7000007,"y":59.20000098,"rotation":0,"layer":1},"to":{"x":18.7000007,"y":59.20000098,"rotation":180,"layer":1}},{"ref":"R5","id":"0ab02da9ab83ac4a","from":{"x":12.300000800000001,"y":44.000000899999996,"rotation":90,"layer":1},"to":{"x":8.5,"y":46.5,"rotation":0,"layer":1}}],"lines":[{"net":"GND","layer":1,"width":0.25,"a":[3.4,59.8],"b":[4.5,58.7]}],"vias":[{"net":"GND","xy":[4.5,58.7],"diameter":0.6,"drill":0.3}],"remove_primitive_ids":["ba2815ce698290e7","a820db7700cca354"]};
const baseline={"snapshot":"main-r7-backside-support-readback-r2.json","lines":160,"vias":46,"restore":"41-main-r7-hand-solder-placement-WIP.epro2","restore_sha256":"2138bb21ae48b41c7e1199f7cc63d85692d64bdf508957db47de7705accca668","records_sha256":"2dac1b965cadb34ac8481610963bb9d4de26228bda8b3deca3f20c53a667e8eb","components_sha256":"bf52f0d4df043d3f854a4e31c3c0caf44af98669396aeafd4063e5d199b67f6b","components":65,"guard":"sha256-full-tuples-v1"};
if(identity.uuid!=="fee77b071a08564b")throw Error('Wrong PCB');
const before=await eda.sys_FileManager.getDocumentSource();
const records=before.split('\n').filter(s=>s.includes('||')).map(s=>{const [h,b]=s.split('||');return {h:JSON.parse(h),b:JSON.parse(b.replace(/\|$/,''))};});
if(records.filter(r=>r.h.type==='LINE').length!==baseline.lines||records.filter(r=>r.h.type==='VIA').length!==baseline.vias)throw Error('Unexpected route count');
// This guard changes transport size, not the set of protected geometry fields.
// Missing Web Crypto is a hard failure before any native write.
if(typeof crypto==='undefined'||!crypto.subtle)throw Error('SHA-256 unavailable; no mutation permitted');
const sha256Rows=async rows=>{
 rows.sort((a,b)=>a[0]<b[0]?-1:a[0]>b[0]?1:0);
 const bytes=new TextEncoder().encode(JSON.stringify(rows));
 return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),b=>b.toString(16).padStart(2,'0')).join('');
};
const routeTuples=records.filter(r=>r.h.type==='LINE'||r.h.type==='VIA').map(({h,b})=>h.type==='LINE'?[h.id,'LINE',b.netName,b.layerId,b.startX,b.startY,b.endX,b.endY,b.width,b.locked]:[h.id,'VIA',b.netName,b.centerX,b.centerY,b.holeDiameter,b.viaDiameter,b.topSolderExpansion,b.bottomSolderExpansion,b.locked]);
if(await sha256Rows(routeTuples)!==baseline.records_sha256)throw Error('Original route geometry changed; no mutation permitted');
const components=JSON.parse(JSON.stringify(await eda.pcb_PrimitiveComponent.getAll()));
const pose=c=>[c.primitiveId,c.designator,c.x,c.y,c.layer,((c.rotation%360)+360)%360,c.footprint.uuid,c.pads.map(p=>[String(p.padNumber),p.net]).sort((a,b)=>a[0]<b[0]?-1:a[0]>b[0]?1:0)];
if(components.length!==baseline.components||await sha256Rows(components.map(pose))!==baseline.components_sha256)throw Error('Component geometry or pad net changed; no mutation permitted');

const removed=records.filter(r=>plan.remove_primitive_ids.includes(r.h.id));
for(const type of ['LINE','VIA']){
 const ids=removed.filter(r=>r.h.type===type).map(r=>r.h.id);
 if(ids.length&&!await (type==='LINE'?eda.pcb_PrimitiveLine:eda.pcb_PrimitiveVia).delete(ids))throw Error('Explicit removal failed '+type);
}
const afterRemoval=await eda.sys_FileManager.getDocumentSource();
const remainingIds=afterRemoval.split('\n').filter(s=>s.includes('||')).map(s=>JSON.parse(s.split('||')[0]).id);
if(plan.remove_primitive_ids.some(id=>remainingIds.includes(id)))throw Error('Deleted primitive still exists');
for(const m of plan.component_moves){
 const pose={x:m.to.x/.0254,y:m.to.y/.0254,rotation:m.to.rotation};
 if(m.to.layer!==undefined)pose.layer=m.to.layer;
 if(!await eda.pcb_PrimitiveComponent.modify(m.id,pose))throw Error('Planned component move failed '+m.ref);
}
const lines=[],vias=[];
for(const r of plan.lines){const l=await eda.pcb_PrimitiveLine.create(r.net,r.layer,r.a[0]/.0254,r.a[1]/.0254,r.b[0]/.0254,r.b[1]/.0254,r.width/.0254,false);if(!l)throw Error('Line creation failed');lines.push(l);}
for(const r of plan.vias){const v=await eda.pcb_PrimitiveVia.create(r.net,r.xy[0]/.0254,r.xy[1]/.0254,r.drill/.0254,r.diameter/.0254,undefined,null,{topSolderMask:-1000,bottomSolderMask:-1000},false);if(!v)throw Error('Via creation failed');vias.push(v);}
const rebuilt=[];for(const q of await eda.pcb_PrimitivePour.getAll())rebuilt.push(await q.rebuildCopperRegion());
if(!await eda.pcb_Document.save())throw Error('Save failed');
return {identity,before,removed,afterRemoval,lines,vias,rebuilt,baseline,scope:plan.scope};
