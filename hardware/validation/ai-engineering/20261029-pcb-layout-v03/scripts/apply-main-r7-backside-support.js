const plan={"source_snapshot":"main-r7-pour-relief-readback.json","scope":"Improve backside wire-joint access and support-rail/band clearance; no circuit changes","component_moves":[{"ref":"J5","id":"492d3a044e1baca8","from":{"x":19.4999991,"y":75.09999966,"rotation":0,"layer":2},"to":{"x":19.5,"y":75.3,"rotation":0,"layer":2}},{"ref":"J6","id":"de867db6b9548e6a","from":{"x":21.000001179999998,"y":68.99999916,"rotation":0,"layer":2},"to":{"x":21.1,"y":68.1,"rotation":90,"layer":2}},{"ref":"J7","id":"9c65bf8c20ab0b1f","from":{"x":22.50000072,"y":58.20000044,"rotation":0,"layer":2},"to":{"x":21.2,"y":58.2,"rotation":0,"layer":2}},{"ref":"C22","id":"ccf8993d9c6fdf97","from":{"x":7.999999239999999,"y":70.70000083999999,"rotation":0,"layer":2},"to":{"x":8,"y":70.3,"rotation":0,"layer":2}},{"ref":"R4","id":"eb0928d98f7244c6","from":{"x":6.7999991,"y":74.50000086,"rotation":180,"layer":2},"to":{"x":6.8,"y":74.7,"rotation":180,"layer":2}},{"ref":"R14","id":"52bf0ac61c8cedbf","from":{"x":21.000001179999998,"y":78.30000088,"rotation":90,"layer":2},"to":{"x":21,"y":78.6,"rotation":90,"layer":2}}],"lines":[],"vias":[]};
const baseline={"snapshot":"main-r7-pour-relief-readback.json","lines":160,"vias":46,"restore":"41-main-r7-hand-solder-placement-WIP.epro2","restore_sha256":"2138bb21ae48b41c7e1199f7cc63d85692d64bdf508957db47de7705accca668","records_sha256":"2dac1b965cadb34ac8481610963bb9d4de26228bda8b3deca3f20c53a667e8eb","components_sha256":"23016ccded9a0914c4178fb90c5901ef4b6905dd13e6b120182310aff954c9e2","components":65,"guard":"sha256-full-tuples-v1"};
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
