const plan={"source_snapshot":"main-r7-spacing-reopened-readback.json","scope":"Improve capacitor supply-pin orientation while retaining manual solder clearance; remove the old VSYS segment that violates the unchanged 0.152mm clearance after C10 rotation","component_moves":[{"ref":"C10","id":"8464f12ee46f2453","from":{"x":5.29999956,"y":64.20000114,"rotation":0,"layer":1},"to":{"x":5.29999956,"y":64.20000114,"rotation":180,"layer":1}},{"ref":"C13","id":"b7b4cf408b61f648","from":{"x":16.999999019999997,"y":28.49999888,"rotation":0,"layer":1},"to":{"x":19,"y":28.49999888,"rotation":180,"layer":1}},{"ref":"C15","id":"44328d5abcfafbd0","from":{"x":5.00000016,"y":39.00000074,"rotation":0,"layer":1},"to":{"x":5.00000016,"y":39.00000074,"rotation":180,"layer":1}}],"lines":[],"vias":[],"remove_primitive_ids":["579624aa9d1eddcc"]};
const baseline={"snapshot":"main-r7-spacing-reopened-readback.json","lines":161,"vias":46,"restore":"40-main-r6-before-assembly-spacing-WIP.epro2","restore_sha256":"532709604ea3ff9a96541e3f8b7412c55fa6514ab650b99298de338d1c2eb43f","records_sha256":"b135215055c5700e9dfa5f6980c0bbff63c90ff5d9c0ebc8f73ece334784417c","components_sha256":"65f94ca014316b00d5c0c4216ad1b2cd2dbb62f6a72273ae393d5b45e3091a2a","components":65,"guard":"sha256-full-tuples-v1"};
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
