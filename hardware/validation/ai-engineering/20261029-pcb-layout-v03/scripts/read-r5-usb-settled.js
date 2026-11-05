await eda.dmt_EditorControl.openDocument('502319e8b5256f52');if((await eda.dmt_SelectControl.getCurrentDocumentInfo()).uuid!=='502319e8b5256f52')throw Error('Wrong R5 P2');
const parts=[];for(const c of await eda.sch_PrimitiveComponent.getAll()){if(c.getState_Designator())parts.push({component:c,pins:await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId())});}
return {parts,source:await eda.sys_FileManager.getDocumentSource(),netlist:JSON.parse(await(await eda.sch_ManufactureData.getNetlistFile('r5-usb-settled','JLCEDA')).text())};
