const id=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(id.tabId!=='fee77b071a08564b@584e735356994bad95ca9e4e224750d0')throw Error('wrong PCB');
const before=await eda.sys_FileManager.getDocumentSource();const rows=before.split('\n').filter(x=>x.includes('||')).map(l=>{const i=l.indexOf('||');return {h:JSON.parse(l.slice(0,i)),b:JSON.parse(l.slice(i+2).replace(/\|$/,'')),l};});
const old='d30bdf0be0ce1667',neo='60a55394f791858d';const oc=rows.find(r=>r.h.type==='COMPONENT'&&r.h.id===old);const nc=rows.find(r=>r.h.type==='COMPONENT'&&r.h.id===neo);if(!oc||!nc)throw Error('missing part');
const origAttrs=rows.filter(r=>r.h.type==='ATTR'&&r.b.parentId===old);const out=[];let count=0;
for(const r of rows){let changed=false;if(r.h.id===old||r.b.parentId===old||(r.h.type==='PAD_NET'&&JSON.parse(r.h.id)[1]===old))continue;
if(r===nc){r.b.x=oc.b.x;r.b.y=oc.b.y;r.b.angle=oc.b.angle;r.b.layerId=oc.b.layerId;r.b.attrs={...oc.b.attrs,DeviceName:r.b.attrs.DeviceName};changed=true;}
if(r.h.type==='ATTR'&&r.b.parentId===neo){const original=origAttrs.find(a=>a.b.key===r.b.key);if(r.b.key==='Designator'){r.b={...original.b,parentId:neo};changed=true;}}
if(r.h.type==='PAD_NET'&&JSON.parse(r.h.id)[1]===neo){r.b.padNet=JSON.parse(r.h.id)[2]==='1'?'VBUS_FUSED':'GND';changed=true;}
if(changed)count++;out.push(changed?JSON.stringify(r.h)+'||'+JSON.stringify(r.b)+'|':r.l);}
const ok=await eda.sys_FileManager.setDocumentSource(out.join('\n'));if(!ok)throw Error('source false');await eda.pcb_Document.save();for(const p of await eda.pcb_PrimitivePour.getAll())await p.rebuildCopperRegion();await eda.pcb_Document.save();return{id,before,count,parts:await eda.pcb_PrimitiveComponent.getAll(),pins:await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(neo),source:await eda.sys_FileManager.getDocumentSource(),drc:await eda.pcb_Drc.check(true,false,true)};
