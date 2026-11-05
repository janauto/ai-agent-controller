const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc?.uuid !== '8c7883d2e7a5118d' || doc?.parentProjectUuid !== 'da0f3deddf6b4ffa81a00b0b085918dd') throw Error('目标工程或图页不匹配');
const file = await eda.sch_ManufactureData.getNetlistFile('controller-layout-gate','JLCEDA');
if (!file) throw Error('无法生成网表');
const netlist = JSON.parse(await file.text());
const refs = new Set(Object.values(netlist.components).map(c=>c.props.Designator));
const all = await eda.sch_PrimitiveComponent.getAll();
const devices = [];
for (const c of all) {
  const ref=c.getState_Designator(); if (!refs.has(ref)) continue;
  const id=c.getState_PrimitiveId();
  const pins=await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(id);
  devices.push({ref,id,footprint:c.getState_Footprint(),pins});
}
return {doc,netlist,devices,drc:await eda.sch_Drc.check(true,false,true),passed:await eda.sch_Drc.check(true,false,false),timestamp:new Date().toISOString()};
