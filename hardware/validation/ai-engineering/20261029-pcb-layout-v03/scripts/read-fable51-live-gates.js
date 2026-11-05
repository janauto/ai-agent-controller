const pcb='fee77b071a08564b',pages=[];
for(const page of ['84f6d612d3f054de','502319e8b5256f52']){
 await eda.dmt_EditorControl.openDocument(page); const info=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(info.uuid!==page)throw Error('Wrong schematic page');
 pages.push({page,drc:await eda.sch_Drc.check(true,false,true),components:await eda.sch_PrimitiveComponent.getAll(),source:await eda.sys_FileManager.getDocumentSource()});
}
await eda.dmt_EditorControl.openDocument(pcb);const info=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(info.uuid!==pcb)throw Error('Wrong PCB');
return {identity:info,schematicPages:pages,pcbDrc:await eda.pcb_Drc.check(true,false,true),pcbSource:await eda.sys_FileManager.getDocumentSource(),rules:await eda.pcb_Drc.getCurrentRuleConfiguration()};
