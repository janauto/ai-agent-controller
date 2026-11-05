const plan={"source_snapshot":"main-r7-hand-placement-reopened-readback.json","scope":"Move U8 COPPER-only relief to the new left pin row and add matching right-row relief; preserve routes and native clearance rules","lines":[],"vias":[]};
const baseline={"snapshot":"main-r7-hand-placement-reopened-readback.json","lines":160,"vias":46,"restore":"41-main-r7-hand-solder-placement-WIP.epro2","restore_sha256":"2138bb21ae48b41c7e1199f7cc63d85692d64bdf508957db47de7705accca668","records_sha256":"2dac1b965cadb34ac8481610963bb9d4de26228bda8b3deca3f20c53a667e8eb","components_sha256":"23016ccded9a0914c4178fb90c5901ef4b6905dd13e6b120182310aff954c9e2","components":65,"guard":"sha256-full-tuples-v1"};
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

const oldRelief=records.find(r=>r.h.id==='8646dfeba101528b');
if(!oldRelief||JSON.stringify(oldRelief.b)!==JSON.stringify({"partitionId":"","groupId":0,"layerId":1,"width":0.2,"prohibitType":["COPPER"],"path":[[394.4882,2322.8346,"L",394.4882,2440.9449,439.7638,2440.9449,439.7638,2322.8346,394.4882,2322.8346]],"locked":true,"name":"PROHIBIT","regionType":"PROHIBIT"}))throw Error('Relief baseline changed');
if(records.filter(r=>r.h.type==='REGION').length!==10)throw Error('Unexpected region count');
const polyRect=(x1,y1,x2,y2)=>eda.pcb_MathPolygon.createPolygon([x1/.0254,y1/.0254,'L',x2/.0254,y1/.0254,x2/.0254,y2/.0254,x1/.0254,y2/.0254,x1/.0254,y1/.0254]);
const left=await eda.pcb_PrimitiveRegion.modify('8646dfeba101528b',{complexPolygon:polyRect(13.02,62.5,14.17,65.5)});
if(!left)throw Error('Left pour relief update failed');
const right=await eda.pcb_PrimitiveRegion.create(1,polyRect(15.83,62.5,16.98,65.5),[7],'U8_RIGHT_PIN_POUR_RELIEF',.05/.0254,true);
if(!right)throw Error('Right pour relief create failed');
const lines=[],vias=[];
for(const r of plan.lines){const l=await eda.pcb_PrimitiveLine.create(r.net,r.layer,r.a[0]/.0254,r.a[1]/.0254,r.b[0]/.0254,r.b[1]/.0254,r.width/.0254,false);if(!l)throw Error('Line creation failed');lines.push(l);}
for(const r of plan.vias){const v=await eda.pcb_PrimitiveVia.create(r.net,r.xy[0]/.0254,r.xy[1]/.0254,r.drill/.0254,r.diameter/.0254,undefined,null,{topSolderMask:-1000,bottomSolderMask:-1000},false);if(!v)throw Error('Via creation failed');vias.push(v);}
const rebuilt=[];for(const q of await eda.pcb_PrimitivePour.getAll())rebuilt.push(await q.rebuildCopperRegion());
if(!await eda.pcb_Document.save())throw Error('Save failed');
return {identity,before,left,right,lines,vias,rebuilt,baseline,scope:plan.scope};
