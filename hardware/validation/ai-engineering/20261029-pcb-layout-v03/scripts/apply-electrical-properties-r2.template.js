const plan=__PLAN__;
const clone=x=>JSON.parse(JSON.stringify(x));
const project='fcdb968b44ed42aea16e526ed94a0932',pcb='fee77b071a08564b';
const pages=['84f6d612d3f054de','502319e8b5256f52'];
const before={pages:[],pcb:null},changed=[];
const select=async id=>{
 await eda.dmt_EditorControl.openDocument(id);
 await eda.dmt_EditorControl.activateDocument(id+'@'+project);
 const active=await eda.dmt_SelectControl.getCurrentDocumentInfo();
 if(active.uuid!==id||active.parentProjectUuid!==project)throw Error('Wrong document');
 return active;
};
const assertPart=(c,e)=>{
 for(const key of ['primitiveId','designator','manufacturerId','supplierId','name','x','y','rotation','uniqueId'])
  if(c[key]!==e[key])throw Error('Part drift '+e.designator+' '+key);
 if(c.footprint.uuid!==e.footprint.uuid)throw Error('Footprint drift');
};
// Read and validate every affected document before the first mutation.
for(const page of pages){
 await select(page);
 const all=clone(await eda.sch_PrimitiveComponent.getAll());
 if(all.filter(c=>c.designator).length!==(page===pages[0]?57:16))throw Error('Population drift');
 for(const p of plan.parts.filter(p=>p.page===page))assertPart(all.find(c=>c.primitiveId===p.sch_before.primitiveId),p.sch_before);
 before.pages.push({page,components:all,source:await eda.sys_FileManager.getDocumentSource()});
}
await select(pcb);
const all=clone(await eda.pcb_PrimitiveComponent.getAll());
if(all.length!==65)throw Error('PCB population drift');
for(const p of plan.parts)assertPart(all.find(c=>c.primitiveId===p.pcb_before.primitiveId),p.pcb_before);
before.pcb={components:all,source:await eda.sys_FileManager.getDocumentSource()};
const records=before.pcb.source.split('\n').filter(s=>s.includes('||')).map(s=>JSON.parse(s.split('||')[0]));
if(records.filter(r=>r.type==='LINE').length!==878||records.filter(r=>r.type==='VIA').length!==159||records.filter(r=>r.type==='REGION').length!==12)throw Error('PCB restore state drift');
for(const page of pages){
 await select(page);
 for(const p of plan.parts.filter(p=>p.page===page)){
  const live=(await eda.sch_PrimitiveComponent.getAll()).find(c=>c.getState_PrimitiveId()===p.sch_before.primitiveId); if(!live)throw Error('SCH target not loaded '+p.ref); const old=clone(live);
  const props={...p.updates,otherProperty:{...old.otherProperty,...p.other_updates}};
  if(!await eda.sch_PrimitiveComponent.modify(live,props))throw Error('SCH property update failed '+p.ref);
  const actual=clone((await eda.sch_PrimitiveComponent.getAll()).find(c=>c.getState_PrimitiveId()===old.primitiveId));
  for(const [k,v]of Object.entries(p.updates))if(actual[k]!==v)throw Error('SCH property readback failed '+p.ref+' '+k);
  changed.push({kind:'SCH',ref:p.ref,actual});
 }
 if(!await eda.sch_Document.save())throw Error('SCH save failed');
}
await select(pcb);
for(const p of plan.parts){
 const live=(await eda.pcb_PrimitiveComponent.getAll()).find(c=>c.getState_PrimitiveId()===p.pcb_before.primitiveId); if(!live)throw Error('PCB target not loaded '+p.ref); const old=clone(live);
 const props={...p.updates,otherProperty:{...old.otherProperty,...p.other_updates}};
 if(!await eda.pcb_PrimitiveComponent.modify(live,props))throw Error('PCB property update failed '+p.ref);
 const actual=clone((await eda.pcb_PrimitiveComponent.getAll()).find(c=>c.getState_PrimitiveId()===old.primitiveId));
 for(const [k,v]of Object.entries(p.updates))if(actual[k]!==v)throw Error('PCB property readback failed '+p.ref+' '+k);
 changed.push({kind:'PCB',ref:p.ref,actual});
}
if(!await eda.pcb_Document.save())throw Error('PCB save failed');
return {restore:plan.restore,restore_sha256:plan.restore_sha256,before,changed,source:await eda.sys_FileManager.getDocumentSource()};
