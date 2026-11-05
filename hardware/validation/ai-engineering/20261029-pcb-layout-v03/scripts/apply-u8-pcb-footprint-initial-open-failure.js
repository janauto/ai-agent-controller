
if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Wrong PCB');
const component=await eda.pcb_PrimitiveComponent.get('1d0c4d9d7f9599f6');
if(component.getState_Designator()!=='U8')throw Error('Wrong U8');
const before=await eda.sys_FileManager.getDocumentSource();let count=0;
const corrected=before.split('\n').map(line=>{
 if(!line.includes('||'))return line;const [head,body]=line.split('||'),h=JSON.parse(head),b=JSON.parse(body.replace(/\|$/,''));
 if(h.type==='ATTR'&&b.parentId==='1d0c4d9d7f9599f6'&&b.key==='Footprint'){
  if(b.value!=='6a606625911df720')throw Error('Unexpected old footprint');
  b.value='e25c6ee053043d71';count++;return head+'||'+JSON.stringify(b)+'|';
 }return line;
}).join('\n');if(count!==1)throw Error('Footprint reference count mismatch');
if(!await eda.sys_FileManager.setDocumentSource(corrected))throw Error('Write failed');
if(!await eda.pcb_Document.save())throw Error('Save failed');
await eda.dmt_EditorControl.closeDocument('0133d0f8cb5cbe71@fcdb968b44ed42aea16e526ed94a0932');
await eda.dmt_EditorControl.openDocument('0133d0f8cb5cbe71','fcdb968b44ed42aea16e526ed94a0932');
return {identity,before,corrected,count,restore:'09-control-routes.epro2',newFootprint:'e25c6ee053043d71'};
