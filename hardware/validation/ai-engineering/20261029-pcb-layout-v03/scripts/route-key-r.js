const plan={"source_snapshot":"key-r-layout-reopened-readback.json","scope":"Two-layer key PCB: both switch terminals routed; bottom manual solder pads; no via-in-pad","switch_ref":"SW2","wire_ref":"J10","lines":[{"net":"KEY_RIGHT","layer":1,"a":[1.39954,5.250179999999999],"b":[4.05,5.250179999999999],"width":0.25},{"net":"KEY_RIGHT","layer":1,"a":[4.05,5.250179999999999],"b":[7.599679999999999,5.250179999999999],"width":0.25},{"net":"KEY_RIGHT","layer":1,"a":[4.05,5.250179999999999],"b":[4.05,6.150000820000001],"width":0.25},{"net":"KEY_RIGHT","layer":2,"a":[4.05,6.150000820000001],"b":[2.9997399999999996,5.099740820000001],"width":0.3},{"net":"KEY_RIGHT","layer":2,"a":[2.9997399999999996,5.099740820000001],"b":[2.9997399999999996,3.40106],"width":0.3},{"net":"GND","layer":1,"a":[1.39954,1.5493999999999999],"b":[4.95,1.5493999999999999],"width":0.25},{"net":"GND","layer":1,"a":[4.95,1.5493999999999999],"b":[7.599679999999999,1.5493999999999999],"width":0.25},{"net":"GND","layer":1,"a":[4.95,1.5493999999999999],"b":[4.95,0.6500008200000003],"width":0.25},{"net":"GND","layer":2,"a":[4.95,0.6500008200000003],"b":[5.999479999999999,1.6994808199999993],"width":0.3},{"net":"GND","layer":2,"a":[5.999479999999999,1.6994808199999993],"b":[5.999479999999999,3.40106],"width":0.3}],"vias":[{"net":"KEY_RIGHT","xy":[4.05,6.150000820000001],"diameter":0.6,"drill":0.3},{"net":"GND","xy":[4.95,0.6500008200000003],"diameter":0.6,"drill":0.3}]},expectedRecords=[],expectedComponents=[["ba1bfcc3cf611c73","J10",177.16540000000003,133.8583,2,0,"652f1b3324a3593a",[["1","KEY_RIGHT"],["2","GND"]]],["a99d01bf3acdff7f","SW2",177.16540000000003,133.8583,1,0,"1b8e367c1bf5a038",[["1","KEY_RIGHT"],["2","KEY_RIGHT"],["3","GND"],["4","GND"]]]];
const baseline={"snapshot":"key-r-layout-reopened-readback.json","lines":0,"vias":0,"restore":"36-R5-trial-clearance-and-key-L-placement-WIP.epro2","restore_sha256":"24e14ee645f662ad4e4f2c433928959f65dfc73827f6b329ffd0fe4030b56265"};
if(identity.uuid!=="338629a58ca500cc")throw Error('Wrong PCB');
const before=await eda.sys_FileManager.getDocumentSource();
const records=before.split('\n').filter(s=>s.includes('||')).map(s=>{const [h,b]=s.split('||');return {h:JSON.parse(h),b:JSON.parse(b.replace(/\|$/,''))};});
if(records.filter(r=>r.h.type==='LINE').length!==baseline.lines||records.filter(r=>r.h.type==='VIA').length!==baseline.vias)throw Error('Unexpected route count');
for(const expected of expectedRecords){
 const actual=records.find(r=>r.h.type===expected[1]&&r.h.id===expected[0]);
 if(!actual)throw Error('Missing old primitive '+expected[0]);
 const b=actual.b;
 const tuple=actual.h.type==='LINE'?[actual.h.id,'LINE',b.netName,b.layerId,b.startX,b.startY,b.endX,b.endY,b.width,b.locked]:[actual.h.id,'VIA',b.netName,b.centerX,b.centerY,b.holeDiameter,b.viaDiameter,b.topSolderExpansion,b.bottomSolderExpansion,b.locked];
 if(JSON.stringify(tuple)!==JSON.stringify(expected))throw Error('Changed old geometry '+expected[0]);
}
const components=JSON.parse(JSON.stringify(await eda.pcb_PrimitiveComponent.getAll()));
const pose=c=>[c.primitiveId,c.designator,c.x,c.y,c.layer,((c.rotation%360)+360)%360,c.footprint.uuid,c.pads.map(p=>[String(p.padNumber),p.net]).sort((a,b)=>a[0]<b[0]?-1:a[0]>b[0]?1:0)];
if(components.length!==expectedComponents.length)throw Error('Component count mismatch');
for(const expected of expectedComponents){
 const c=components.find(c=>c.primitiveId===expected[0]);
 if(!c||JSON.stringify(pose(c))!==JSON.stringify(expected))throw Error('Component or net changed '+expected[1]);
}
const lines=[],vias=[];
for(const r of plan.lines){const l=await eda.pcb_PrimitiveLine.create(r.net,r.layer,r.a[0]/.0254,r.a[1]/.0254,r.b[0]/.0254,r.b[1]/.0254,r.width/.0254,false);if(!l)throw Error('Line creation failed');lines.push(l);}
for(const r of plan.vias){const v=await eda.pcb_PrimitiveVia.create(r.net,r.xy[0]/.0254,r.xy[1]/.0254,r.drill/.0254,r.diameter/.0254,undefined,null,{topSolderMask:-1000,bottomSolderMask:-1000},false);if(!v)throw Error('Via creation failed');vias.push(v);}
const rebuilt=[];for(const q of await eda.pcb_PrimitivePour.getAll())rebuilt.push(await q.rebuildCopperRegion());
if(!await eda.pcb_Document.save())throw Error('Save failed');
return {identity,before,lines,vias,rebuilt,baseline,scope:plan.scope};
