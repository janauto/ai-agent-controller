if(identity.uuid!=='3b8c2b816491732f')throw Error('Wrong R6');const baseline={"records_sha256": "9ecdd0d167dc3f8bb98201a6655c2df1cde9eba4ab1246a45c42d908b87abdf7", "components_sha256": "63cd3dd0aef1144b231092e5f1d294eb31e1692f73b1690195aed6ea1c5e4b83", "components": 65};const before=await eda.sys_FileManager.getDocumentSource();const records=before.split('\n').filter(l=>l.includes('||')).map(l=>{const[h,b]=l.split('||');return{h:JSON.parse(h),b:JSON.parse(b.replace(/\|$/,''))};});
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
const plan={"lines": [{"net": "AMP_SD", "layer": 1, "width": 0.16, "a": [11.24997242, 68.92500058], "b": [10.8, 69.375]}, {"net": "AMP_SD", "layer": 1, "width": 0.16, "a": [10.8, 69.375], "b": [9.2, 69.375]}, {"net": "AMP_SD", "layer": 1, "width": 0.16, "a": [9.2, 69.375], "b": [8.8, 69.775]}, {"net": "AMP_SD", "layer": 1, "width": 0.16, "a": [8.8, 69.775], "b": [8.8, 70.5]}, {"net": "AMP_SD", "layer": 1, "width": 0.16, "a": [8.8, 70.5], "b": [8.553364, 70.746636]}, {"net": "AMP_SD", "layer": 1, "width": 0.16, "a": [8.553364, 70.746636], "b": [8.553364, 71.2]}], "vias": []};

const cs=await eda.pcb_PrimitiveComponent.getAll();const r=cs.find(x=>x.getState_Designator()==='R20');
if(cs.length!==65||!r)throw Error('R20 import incomplete');
if(!await eda.pcb_PrimitiveComponent.modify(r.getState_PrimitiveId(),{x:7.8/.0254,y:71.2/.0254,rotation:0,layer:1}))throw Error('R20 placement failed');
const added=[];for(const l of plan.lines){const v=await eda.pcb_PrimitiveLine.create(l.net,l.layer,l.a[0]/.0254,l.a[1]/.0254,l.b[0]/.0254,l.b[1]/.0254,l.width/.0254,false);if(!v)throw Error('AMP_SD route failed');added.push(v);}
const rebuilt=[];for(const q of await eda.pcb_PrimitivePour.getAll())rebuilt.push(await q.rebuildCopperRegion());
if(!await eda.pcb_Document.save())throw Error('Save failed');
return {identity,R20:r.getState_PrimitiveId(),added,rebuilt,source:await eda.sys_FileManager.getDocumentSource(),drc:await eda.pcb_Drc.check(true,false,true)};