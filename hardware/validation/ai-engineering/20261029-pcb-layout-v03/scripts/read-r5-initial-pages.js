const pages=[];
for(const uuid of ['84f6d612d3f054de','502319e8b5256f52']){
 await eda.dmt_EditorControl.openDocument(uuid);
 await eda.dmt_EditorControl.activateDocument(uuid+'@fcdb968b44ed42aea16e526ed94a0932');
 const current=await eda.dmt_SelectControl.getCurrentDocumentInfo();
 if(current.uuid!==uuid)throw Error('Wrong R5 page');
 const components=await eda.sch_PrimitiveComponent.getAll();
 const devices=[];for(const c of components)if(c.getState_Designator())devices.push({ref:c.getState_Designator(),id:c.getState_PrimitiveId(),component:c,pins:await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId())});
 pages.push({identity:current,components,devices,source:await eda.sys_FileManager.getDocumentSource(),netlist:JSON.parse(await(await eda.sch_ManufactureData.getNetlistFile('r5-initial','JLCEDA')).text())});
}
return {pages,schematics:await eda.dmt_Schematic.getAllSchematicsInfo()};
