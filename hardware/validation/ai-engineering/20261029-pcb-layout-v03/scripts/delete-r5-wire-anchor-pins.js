const lib='97be4eb72ce146b1b2c83b2b56b91851',uuid='267dfe40dc444c3daf5252a00586e523';
const tab=await eda.lib_Symbol.openInEditor(uuid,lib);await eda.dmt_EditorControl.activateDocument(tab);
try{
 const i=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(i.uuid!==uuid||i.parentLibraryUuid!==lib)throw Error('Wrong wire symbol');
 const before=await eda.sch_PrimitivePin.getAll();
 const remove=before.filter(p=>['3','4'].includes(String(p.getState_PinNumber())));
 if(remove.length!==2)throw Error('Expected two saved legacy anchor pins: '+JSON.stringify(before));
 if(!await eda.sch_PrimitivePin.delete(remove))throw Error('Pin deletion failed');
 if(!await eda.sch_Document.save())throw Error('Symbol save failed');
 const after=await eda.sch_PrimitivePin.getAll();if(after.length!==2)throw Error('Pin count not two');
 await eda.dmt_EditorControl.closeDocument(tab);
 return {before,after,source:await eda.lib_Symbol.getDocumentSource(uuid,lib)};
}finally{await eda.dmt_EditorControl.openDocument('502319e8b5256f52');}
