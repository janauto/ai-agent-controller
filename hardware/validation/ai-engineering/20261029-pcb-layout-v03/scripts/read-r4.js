await eda.dmt_EditorControl.activateDocument('f23f330afa40ba2e@fcdb968b44ed42aea16e526ed94a0932');
const current=await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(current.uuid !== 'f23f330afa40ba2e') throw Error('Not schematic');
const components = await eda.sch_PrimitiveComponent.getAll();
const devices = [];
for(const c of components) {
  const ref = c.getState_Designator();
  if(ref) devices.push({ref,id:c.getState_PrimitiveId(),component:c,pins:await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId())});
}
return {identity:current,netlist:JSON.parse(await(await eda.sch_ManufactureData.getNetlistFile('controller','JLCEDA')).text()),devices,drc:await eda.sch_Drc.check(true,false,true),passed:await eda.sch_Drc.check(true,false,false),source:await eda.sys_FileManager.getDocumentSource()};
