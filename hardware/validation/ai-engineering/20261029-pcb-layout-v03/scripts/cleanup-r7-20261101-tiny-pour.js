const plan={"source_snapshot":"main-r7-20261101-ground-usb-reopened.json","lines":[],"vias":[],"remove_primitive_ids":[],"scope":"Remove redundant tiny B-side poured lobe using COPPER-only keepout. Existing GND traces must remain exactly unchanged. The tiny pour overlaps those traces, so this is artwork cleanup, not an open-pad repair."};
const baseline={"snapshot":"main-r7-20261101-ground-usb-reopened.json","lines":878,"vias":159,"restore":"50-main-r7-native-drc-zero-20261101.epro2","restore_sha256":"0974a50450a24e9d13e72f258cfc0a76ee799e86cd87f89ccfb342053d69bf88","records_sha256":"80c360666f4ffebc41c82e48cfc0e9d73cdc4a2ad992bfd1c09c20fca513e5cf","components_sha256":"4b49222ee7cafcd993deab3a4090a83288e444f81ac756a51938db47e1a72318","components":65,"guard":"sha256-full-tuples-v1"};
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

if(records.filter(r=>r.h.type==='REGION').length!==11||records.filter(r=>r.h.type==='POUR').length!==2)throw Error('Unexpected region count');
const mm=v=>v/.0254;
const polygon=eda.pcb_MathPolygon.createPolygon([mm(5.85),mm(56.2),'L',mm(6.15),mm(56.2),mm(6.15),mm(56.4),mm(5.85),mm(56.4),mm(5.85),mm(56.2)]);
const relief=await eda.pcb_PrimitiveRegion.create(2,polygon,[7],'TINY_POUR_LOBE_CLEANUP',mm(.05),true);
if(!relief)throw Error('Copper-only relief creation failed');
const lines=[],vias=[];
for(const r of plan.lines){const l=await eda.pcb_PrimitiveLine.create(r.net,r.layer,r.a[0]/.0254,r.a[1]/.0254,r.b[0]/.0254,r.b[1]/.0254,r.width/.0254,false);if(!l)throw Error('Line creation failed');lines.push(l);}
for(const r of plan.vias){const v=await eda.pcb_PrimitiveVia.create(r.net,r.xy[0]/.0254,r.xy[1]/.0254,r.drill/.0254,r.diameter/.0254,undefined,null,{topSolderMask:-1000,bottomSolderMask:-1000},false);if(!v)throw Error('Via creation failed');vias.push(v);}
const rebuilt=[];for(const q of await eda.pcb_PrimitivePour.getAll())rebuilt.push(await q.rebuildCopperRegion());
if(!await eda.pcb_Document.save())throw Error('Save failed');
return {identity,before,lines,vias,relief,rebuilt,baseline,scope:plan.scope};
