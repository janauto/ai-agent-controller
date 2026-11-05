
await eda.dmt_EditorControl.activateDocument('f23f330afa40ba2e@fcdb968b44ed42aea16e526ed94a0932');
const active=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(active.uuid!=='f23f330afa40ba2e')throw Error('Wrong R4');
try {
 const u8=(await eda.sch_PrimitiveComponent.getAll()).filter(c=>c.getState_Designator()==='U8');if(u8.length!==1)throw Error('U8 not unique');
 if(JSON.parse(JSON.stringify(u8[0])).footprint.uuid!=='6a606625911df720')throw Error('Resolved old footprint drift');
 const before=await eda.sys_FileManager.getDocumentSource();let count=0;
 const corrected=before.split('\n').map(line=>{
  if(!line.includes('||'))return line;const [h,b]=line.split('||'),head=JSON.parse(h),v=JSON.parse(b.replace(/\|$/,''));
  if(head.type==='ATTR'&&v.parentId===u8[0].getState_PrimitiveId()&&v.key==='Footprint'){
   if(v.value!==null&&v.value!=='6a606625911df720')throw Error('Unexpected old footprint');v.value='e25c6ee053043d71';count++;return h+'||'+JSON.stringify(v)+'|';
  }return line;
 }).join('\n');if(count!==1)throw Error('Footprint reference count mismatch');
 if(!await eda.sys_FileManager.setDocumentSource(corrected))throw Error('Write failed');if(!await eda.sch_Document.save())throw Error('Save failed');
 return {identity:active,before,corrected,count};
}finally{await eda.dmt_EditorControl.activateDocument('0133d0f8cb5cbe71@fcdb968b44ed42aea16e526ed94a0932');}
