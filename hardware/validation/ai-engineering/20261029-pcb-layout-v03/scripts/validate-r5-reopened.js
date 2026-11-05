const pages=[];
for(const page of ['84f6d612d3f054de','502319e8b5256f52']){
 await eda.dmt_EditorControl.openDocument(page);
 const active=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(active.uuid!==page||active.parentProjectUuid!=='fcdb968b44ed42aea16e526ed94a0932')throw Error('Wrong R5 page');
 await eda.sch_Document.save();await eda.dmt_EditorControl.closeDocument(active.tabId);await eda.dmt_EditorControl.openDocument(page);
 const parts=[];for(const c of await eda.sch_PrimitiveComponent.getAll())if(c.getState_Designator())parts.push({component:c,pins:await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId())});
 const drc=await eda.sch_Drc.check(true,false,true);await eda.sch_Document.save();pages.push({page,parts,drc,source:await eda.sys_FileManager.getDocumentSource()});
}
return {pages,netlist:JSON.parse(await(await eda.sch_ManufactureData.getNetlistFile('r5-complete-schematic','JLCEDA')).text()),boards:await eda.dmt_Board.getAllBoardsInfo(),pcbs:await eda.dmt_Pcb.getAllPcbsInfo()};
