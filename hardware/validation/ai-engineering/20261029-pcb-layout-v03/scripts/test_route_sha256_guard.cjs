// Offline negative controls for the exact native guard. No EDA writes.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const root=path.resolve(__dirname,'..');
const snap=JSON.parse(fs.readFileSync(path.join(root,'snapshots/main-usb-matched-reopened-readback.json'))).result;
const records=snap.source.split('\n').filter(s=>s.includes('||')).map(s=>{const [h,b]=s.split('||');return {h:JSON.parse(h),b:JSON.parse(b.replace(/\|$/,''))};});
const components=snap.devices.map(d=>d.component);
const tuple=({h,b})=>h.type==='LINE'?[h.id,'LINE',b.netName,b.layerId,b.startX,b.startY,b.endX,b.endY,b.width,b.locked]:[h.id,'VIA',b.netName,b.centerX,b.centerY,b.holeDiameter,b.viaDiameter,b.topSolderExpansion,b.bottomSolderExpansion,b.locked];
const pose=c=>[c.primitiveId,c.designator,c.x,c.y,c.layer,((c.rotation%360)+360)%360,c.footprint.uuid,c.pads.map(p=>[String(p.padNumber),p.net]).sort((a,b)=>a[0]<b[0]?-1:a[0]>b[0]?1:0)];
const hash=rows=>crypto.createHash('sha256').update(JSON.stringify(rows.sort((a,b)=>a[0]<b[0]?-1:a[0]>b[0]?1:0))).digest('hex');
const baseline={records_sha256:hash(records.filter(r=>['LINE','VIA'].includes(r.h.type)).map(tuple)),components_sha256:hash(components.map(pose)),components:components.length};
const guard=fs.readFileSync(path.join(__dirname,'route-sha256-guard.js'),'utf8');
const AsyncFunction=Object.getPrototypeOf(async function(){}).constructor;
const run=new AsyncFunction('records','baseline','eda','crypto',guard+'\nreturn true;');
const cases=[
 ['unchanged',()=>{},true],
 ['line-coordinate-with-same-count',r=>{r.find(x=>x.h.type==='LINE').b.startX+=.001;},false],
 ['line-net-with-same-count',r=>{r.find(x=>x.h.type==='LINE').b.netName='WRONG_NET';},false],
 ['line-width-with-same-count',r=>{r.find(x=>x.h.type==='LINE').b.width+=1;},false],
 ['via-hole-with-same-count',r=>{r.find(x=>x.h.type==='VIA').b.holeDiameter+=1;},false],
 ['via-mask-with-same-count',r=>{r.find(x=>x.h.type==='VIA').b.topSolderExpansion=1;},false],
 ['pad-net-with-same-count',(r,c)=>{c.find(x=>x.pads.length).pads[0].net='WRONG_NET';},false],
 ['component-position-with-same-count',(r,c)=>{c[0].x+=.001;},false],
 ['component-footprint-with-same-count',(r,c)=>{c[0].footprint.uuid='wrong';},false],
 ['component-removal',(r,c)=>{c.pop();},false],
 ['route-removal',r=>{r.splice(r.findIndex(x=>x.h.type==='LINE'),1);},false],
 ['record-order-invariant',(r,c)=>{r.reverse();c.reverse();},true]
];
(async()=>{
 const results=[];
 for(const[name,mutate,expected]of cases){
  const r=structuredClone(records),c=structuredClone(components);mutate(r,c);let accepted=false,error=null;
  try{accepted=await run(r,baseline,{pcb_PrimitiveComponent:{getAll:async()=>c}},crypto.webcrypto);}catch(e){error=e.message;}
  results.push({name,expected,accepted,pass:accepted===expected,error});
 }
 const report={pass:results.every(r=>r.pass),baseline,guard_sha256:crypto.createHash('sha256').update(guard).digest('hex'),cases:results,native_writes:0};
 fs.writeFileSync(path.join(root,'reports/route-sha256-guard-negative-controls.json'),JSON.stringify(report,null,2)+'\n');
 console.log(JSON.stringify({pass:report.pass,cases:results.length,native_writes:0}));if(!report.pass)process.exitCode=1;
})();
