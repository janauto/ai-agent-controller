if(identity.uuid!=='84f6d612d3f054de')throw Error('Wrong R5 P1');
const parts=[];for(const c of await eda.sch_PrimitiveComponent.getAll())if(c.getState_Designator())parts.push({component:c,pins:await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId())});
return {identity,parts,source:await eda.sys_FileManager.getDocumentSource(),drc:await eda.sch_Drc.check(true,false,true),netlist:JSON.parse(await(await eda.sch_ManufactureData.getNetlistFile('main-corrected-readback','JLCEDA')).text())};
