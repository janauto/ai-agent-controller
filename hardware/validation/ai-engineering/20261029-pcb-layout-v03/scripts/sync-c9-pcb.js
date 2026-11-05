await eda.dmt_EditorControl.activateDocument('0133d0f8cb5cbe71@fcdb968b44ed42aea16e526ed94a0932');
if((await eda.dmt_SelectControl.getCurrentDocumentInfo()).uuid!=='0133d0f8cb5cbe71')throw Error('Wrong PCB');
const source=await eda.sys_FileManager.getDocumentSource();let changes=0;
const out=source.split('\n').map(line=>{
 if(!line.includes('||'))return line;
 const [head,body]=line.split('||');const h=JSON.parse(head),b=JSON.parse(body.replace(/\|$/,''));
 if(h.type==='COMPONENT'&&h.id==='eb0f4b96c9678f8c'){
  if(b.attrs['Unique ID']!=='gge19')throw Error('Wrong C9 identity');
  b.attrs.DeviceName=JSON.stringify({name:'GRM188R61E475KE11D',source:'',uuid:'8a3301f9d58345d5'});changes++;
 }else if(h.type==='ATTR'&&b.parentId==='eb0f4b96c9678f8c'&&b.key==='Device'){
  if(!['ef7155001de7efc8','8a3301f9d58345d5'].includes(b.value))throw Error('Unexpected C9 device');
  b.value='8a3301f9d58345d5';changes++;
 }else return line;
 return head+'||'+JSON.stringify(b)+'|';
});
if(changes!==2)throw Error('C9 source mismatch');
const written=await eda.sys_FileManager.setDocumentSource(out.join('\n'));
await eda.pcb_Document.save();return {written,changes};
