const project='fcdb968b44ed42aea16e526ed94a0932', page='502319e8b5256f52';
await eda.dmt_EditorControl.openDocument(page);
await eda.dmt_EditorControl.activateDocument(page+'@'+project);
const r5Identity=await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(r5Identity.uuid!==page || r5Identity.parentProjectUuid!==project)throw Error('Wrong R5 interface document');
const existing=await eda.sch_PrimitiveComponent.getAll();
if(existing.some(c=>c.getState_Designator()))throw Error('Interface page is no longer empty; inspect instead of duplicating');
const lib='97be4eb72ce146b1b2c83b2b56b91851';
const dev={H:'812394e85767490fbb36f3f2550fca70',V:'75a1191c40cf4cea8fe135eb02861211'};
const groups=[['J5','J9','KEY_LEFT','H',1000],['J6','J10','KEY_RIGHT','H',780],['J7','J11','KEY_VOICE','V',560],['J8','J12','KEY_DRAW','V',340]];
const created=[];
for(const [main,remote,net,axis,y] of groups){
 const entries=[];
 for(const [ref,x,mirror,d] of [[main,500,true,dev[axis]],[remote,1100,false,dev.H]]){
  const c=await eda.sch_PrimitiveComponent.create({libraryUuid:lib,uuid:d},x,y,undefined,0,mirror,false,true);
  if(!c)throw Error('Cannot place '+ref);
  const id=c.getState_PrimitiveId();
  await eda.sch_PrimitiveComponent.modify(id,{designator:ref,name:'WIRE_2_P3',uniqueId:'packv03_r5_'+ref.toLowerCase(),addIntoBom:false,addIntoPcb:true,
   otherProperty:{Value:'WIRE_2_P3','Harness Net':net,'Harness End':ref===main?'MAIN':'KEY','Pin 1':'SIGNAL','Pin 2':'GND'}});
  const pins=await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(id);
  if(pins.length!==2 || pins.some(p=>p.pinType!=='Passive'))throw Error('Wire connector pin model mismatch: '+ref);
  entries.push({ref,id,pins});
 }
 const a=entries[0],b=entries[1];
 for(const number of ['1','2']){
  const pa=a.pins.find(p=>String(p.pinNumber)===number),pb=b.pins.find(p=>String(p.pinNumber)===number);
  if(!pa || !pb || pa.x<=500 || pb.x>=1100 || pa.y!==pb.y)throw Error('Unexpected harness pin transform');
  await eda.sch_PrimitiveWire.create([pa.x,pa.y,800,pa.y]);
  await eda.sch_PrimitiveWire.create([800,pa.y,pb.x,pb.y]);
  const labelY=pa.y+Math.sign(pa.y-y)*40;
  await eda.sch_PrimitiveWire.create([800,pa.y,800,labelY]);
  await eda.sch_PrimitiveComponent.createNetPort('BI',number==='1'?net:'GND',800,labelY,number==='1'?180:0,false);
 }
 created.push({net,ends:entries});
}
await eda.sch_Document.save();
return {identity:r5Identity,created,components:await eda.sch_PrimitiveComponent.getAll(),source:await eda.sys_FileManager.getDocumentSource(),
 netlist:JSON.parse(await(await eda.sch_ManufactureData.getNetlistFile('r5-key-harnesses','JLCEDA')).text())};
