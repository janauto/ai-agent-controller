const plan={"source_snapshot":"main-r7-usb-ground-readback.json","scope":"Claude R4 corrective plan: restore isolated VBAT feed, complete U2 3V3 link and increase U6 ground clearance margin; remove unused VSYS end stub at (3.3,58.3), preserving its upstream copper","remove_primitive_ids":["30eacc7505fd02e8","50331e8e85e52ea8","445fe9c2f515cab3","917ed1fc5dd6a6b3","35861bff1b3e9a6a","b2c1cdc62976d7f6"],"lines":[{"net":"3V3","layer":2,"width":0.2,"a":[17.2,42.6],"b":[16.7005,42.1005]},{"net":"GND","layer":1,"width":0.25,"a":[19.0000001,30.000000959999998],"b":[18.29998118,29.2999795]},{"net":"VBAT","layer":1,"width":0.5,"a":[3.49988,56.94997],"b":[3.49988,57.50012]},{"net":"VBAT","layer":1,"width":0.5,"a":[3.49988,57.50012],"b":[3.1,57.9]},{"net":"VBAT","layer":1,"width":0.5,"a":[3.1,57.9],"b":[2.7,57.9]},{"net":"VBAT","layer":2,"width":0.5,"a":[2.7,57.9],"b":[3.1,57.9]},{"net":"VBAT","layer":2,"width":0.5,"a":[3.1,57.9],"b":[3.49988,58.29988]},{"net":"VBAT","layer":2,"width":0.5,"a":[3.49988,58.29988],"b":[3.49988,59.09988]},{"net":"VBAT","layer":2,"width":0.5,"a":[3.49988,59.09988],"b":[5.3,60.9]},{"net":"VBAT","layer":2,"width":0.5,"a":[5.3,60.9],"b":[5.3,62.25]},{"net":"VBAT","layer":2,"width":0.5,"a":[5.3,62.25],"b":[6.05,63]},{"net":"VBAT","layer":2,"width":0.5,"a":[6.05,63],"b":[7.6,63]},{"net":"VBAT","layer":1,"width":0.5,"a":[6.8,63],"b":[7,62.8]},{"net":"VBAT","layer":1,"width":0.5,"a":[7.6,63],"b":[7.6,62.8]},{"net":"VBAT","layer":1,"width":0.5,"a":[3.1,57.9],"b":[3.49988,58.29988]}],"vias":[{"net":"VBAT","xy":[2.7,57.9],"diameter":0.6,"drill":0.3},{"net":"VBAT","xy":[3.49988,58.29988],"diameter":0.6,"drill":0.3},{"net":"VBAT","xy":[6.8,63],"diameter":0.6,"drill":0.3},{"net":"VBAT","xy":[7.6,63],"diameter":0.6,"drill":0.3}]};
const baseline={"snapshot":"main-r7-usb-ground-readback.json","lines":253,"vias":57,"restore":"43-main-r7-hand-solder-local-routes-WIP.epro2","restore_sha256":"0900b41aef0378e1662ee1f621f8631fd26d41c9151340abec5a9e4cf76ce7a9","records_sha256":"ef26b1f0fc1dcc71303556ed3c71021c158d25adf0d4d03f612849ffaf91627e","components_sha256":"4b49222ee7cafcd993deab3a4090a83288e444f81ac756a51938db47e1a72318","components":65,"guard":"sha256-full-tuples-v1"};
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
const lines=[],vias=[];
for(const r of plan.lines){const l=await eda.pcb_PrimitiveLine.create(r.net,r.layer,r.a[0]/.0254,r.a[1]/.0254,r.b[0]/.0254,r.b[1]/.0254,r.width/.0254,false);if(!l)throw Error('Line creation failed');lines.push(l);}
for(const r of plan.vias){const v=await eda.pcb_PrimitiveVia.create(r.net,r.xy[0]/.0254,r.xy[1]/.0254,r.drill/.0254,r.diameter/.0254,undefined,null,{topSolderMask:-1000,bottomSolderMask:-1000},false);if(!v)throw Error('Via creation failed');vias.push(v);}
const rebuilt=[];for(const q of await eda.pcb_PrimitivePour.getAll())rebuilt.push(await q.rebuildCopperRegion());
if(!await eda.pcb_Document.save())throw Error('Save failed');
return {identity,before,removed,afterRemoval,lines,vias,rebuilt,baseline,scope:plan.scope};
