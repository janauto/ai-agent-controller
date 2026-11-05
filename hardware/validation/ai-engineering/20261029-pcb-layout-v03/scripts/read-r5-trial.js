if(identity.uuid !== '8d568d130b8828f8') throw Error('Not expected PCB');
const cs=await eda.pcb_PrimitiveComponent.getAll();
const devices=[];
for(const c of cs) devices.push({component:c,pads:await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId())});
return {identity,devices,netlist:await eda.pcb_Net.getNetlist('JLCEDA'),nets:await eda.pcb_Net.getAllNetsName(),source:await eda.sys_FileManager.getDocumentSource(),rules:await eda.pcb_Drc.getCurrentRuleConfiguration(),drc:await eda.pcb_Drc.check(true,false,true)};
