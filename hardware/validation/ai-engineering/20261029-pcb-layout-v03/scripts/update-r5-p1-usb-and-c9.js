await eda.dmt_EditorControl.openDocument('84f6d612d3f054de');
const active=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(active.uuid!=='84f6d612d3f054de'||active.parentProjectUuid!=='fcdb968b44ed42aea16e526ed94a0932')throw Error('Wrong R5 P1');
const beforeSource=await eda.sys_FileManager.getDocumentSource();
const all=JSON.parse(JSON.stringify(await eda.sch_PrimitiveComponent.getAll()));
const old=all.find(c=>c.primitiveId==='24e80a5e22b82467'&&c.designator==='C9'&&c.uniqueId==='gge19');
if(!old||all.filter(c=>c.designator).length!==56)throw Error('Unexpected C9 or population');
const oldPins=JSON.parse(JSON.stringify(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(old.primitiveId)));
const c=await eda.sch_PrimitiveComponent.create({uuid:'0a47c79baacd43f7acc3b52d574f6643',libraryUuid:'97be4eb72ce146b1b2c83b2b56b91851'},old.x,old.y,undefined,old.rotation,old.mirror,true,true);
if(!c)throw Error('Cannot instantiate new C9');
const cid=c.getState_PrimitiveId();let newPins=JSON.parse(JSON.stringify(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(cid)));
if(newPins.length===2 && newPins.every(p=>{const q=oldPins.find(o=>o.pinNumber!==p.pinNumber);return q&&Math.abs(q.x-p.x)<1e-6&&Math.abs(q.y-p.y)<1e-6;})){
 await eda.sch_PrimitiveComponent.modify(cid,{rotation:(old.rotation+180)%360});
 newPins=JSON.parse(JSON.stringify(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(cid)));
}
if(newPins.length!==2||newPins.some(p=>{const q=oldPins.find(o=>o.pinNumber===p.pinNumber);return !q||Math.abs(q.x-p.x)>1e-6||Math.abs(q.y-p.y)>1e-6||p.pinType!=='Passive';})){
 await eda.sch_PrimitiveComponent.delete(cid);throw Error('C9 replacement pin geometry mismatch '+JSON.stringify({oldPins,newPins}));
}
if(!await eda.sch_PrimitiveComponent.delete(old.primitiveId))throw Error('Cannot replace old C9');
await eda.sch_PrimitiveComponent.modify(cid,{designator:'C9',name:'2.2uF/25V',uniqueId:'gge19',otherProperty:{Value:'2.2uF','Voltage Rating':'25V','Temperature Coefficient':'X7R','USB Input Capacitance':'Effective >=1uF; total upper design budget 2.85uF'}});
const ports=[];
for(const [id,net,y]of [['21cd9c52a1b2f217','USB_D_MINUS',1560],['c098d62697424f9a','USB_D_PLUS',1550]]){
 const q=all.find(c=>c.primitiveId===id);if(!q||q.net!==net||q.x!==300||q.y!==y)throw Error('MCU USB port drift');
 if(!await eda.sch_PrimitiveComponent.delete(id))throw Error('Port deletion failed');
 const p=await eda.sch_PrimitiveComponent.createNetPort('BI',net+'_MCU',300,y,180,false);if(!p)throw Error('MCU USB port creation failed');ports.push(p);
}
const u=all.find(c=>c.designator==='U1');const pins=await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(u.primitiveId);const gpio=pins.find(p=>p.getState_PinNumber()==='8');
const g=JSON.parse(JSON.stringify(gpio));if(!gpio||!g.noConnected||g.x!==320||g.y!==1610||g.pinName!=='IO15')throw Error('GPIO15 availability changed');
if(!await eda.sch_PrimitivePin.modify(gpio,{noConnected:false}))throw Error('GPIO15 NC clear failed');
if(!await eda.sch_PrimitiveWire.create([320,1610,300,1610]))throw Error('GPIO15 wire failed');
if(!await eda.sch_PrimitiveComponent.createNetPort('BI','USB_VBUS_PRESENT',300,1610,180,false))throw Error('GPIO15 port failed');
if(!await eda.sch_Document.save())throw Error('R5 P1 save failed');
return {active,beforeSource,C9:{before:old,oldPins,newId:cid,newPins},ports,GPIO15_before:g,source:await eda.sys_FileManager.getDocumentSource(),components:await eda.sch_PrimitiveComponent.getAll()};
