if(identity.uuid !== '8c7883d2e7a5118d') throw Error('Not schematic');
const components = await eda.sch_PrimitiveComponent.getAll();
const devices = [];
for(const c of components) {
  const ref = c.getState_Designator();
  if(ref) devices.push({ref,id:c.getState_PrimitiveId(),component:c,pins:await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId())});
}
return {identity,netlist:JSON.parse(await(await eda.sch_ManufactureData.getNetlistFile('controller','JLCEDA')).text()),devices,drc:await eda.sch_Drc.check(true,false,true),passed:await eda.sch_Drc.check(true,false,false),source:await eda.sys_FileManager.getDocumentSource()};
