const plan={"source_snapshot":"main-r7-hand-spacing-readback.json","scope":"Restore F1 clear of mounting keepout; shift U9 0.25mm for hand-solder clearance; original rules preserved","component_moves":[{"ref":"F1","id":"651824e8e0eaaf7b","from":{"x":9.499998779999999,"y":11.40000006,"rotation":90,"layer":1},"to":{"x":10,"y":11.4,"rotation":90,"layer":1}},{"ref":"U9","id":"d13527fc0d9adf57","from":{"x":14.000025339999999,"y":9.99997492,"rotation":0,"layer":1},"to":{"x":14.25,"y":10,"rotation":0,"layer":1}}],"lines":[],"vias":[]};
const baseline={"snapshot":"main-r7-hand-spacing-readback.json","lines":161,"vias":46,"restore":"40-main-r6-before-assembly-spacing-WIP.epro2","restore_sha256":"532709604ea3ff9a96541e3f8b7412c55fa6514ab650b99298de338d1c2eb43f","records_sha256":"b135215055c5700e9dfa5f6980c0bbff63c90ff5d9c0ebc8f73ece334784417c","components_sha256":"8a53a7ab501249b93450dd78389ac11ee02b069553093db2c7387ae80f4d1fbf","components":65,"guard":"sha256-full-tuples-v1"};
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
return {identity,before,lines,vias,rebuilt,baseline,scope:plan.scope};
