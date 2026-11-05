const library='97be4eb72ce146b1b2c83b2b56b91851',uuid='b8102689d17c4fb9b4f6a960d384fba3';
const opened=await eda.dmt_EditorControl.openLibraryDocument(library,'2',uuid);
if(!opened)throw Error('Cannot open copied symbol');
await eda.dmt_EditorControl.activateDocument(opened);
const current=await eda.dmt_SelectControl.getCurrentDocumentInfo();
try{
 if(current.uuid!==uuid)throw Error('Wrong private symbol');
 const pins=await eda.sch_PrimitivePin.getAll();
 if(pins.length!==2)throw Error('Wrong capacitor pin count');
 const before=pins.map(p=>({id:p.getState_PrimitiveId(),type:p.getState_pinType()}));
 const changed=[];for(const p of pins)changed.push(await eda.sch_PrimitivePin.modify(p,{pinType:'Passive'}));
 const saved=await eda.sch_Document.save();
 return {opened,current,before,changed,saved,pins:await eda.sch_PrimitivePin.getAll()};
}finally{await eda.dmt_EditorControl.activateDocument('f23f330afa40ba2e@fcdb968b44ed42aea16e526ed94a0932');}
