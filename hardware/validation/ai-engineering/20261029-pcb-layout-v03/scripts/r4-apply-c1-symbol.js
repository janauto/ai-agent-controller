await eda.dmt_EditorControl.activateDocument('f23f330afa40ba2e@fcdb968b44ed42aea16e526ed94a0932');
if((await eda.dmt_SelectControl.getCurrentDocumentInfo()).uuid!=='f23f330afa40ba2e')throw Error('Wrong R4');
const source=await eda.sys_FileManager.getDocumentSource();let changed=0;
const out=source.split('\n').map(line=>{
 if(!line.includes('||'))return line;
 const [head,body]=line.split('||');const h=JSON.parse(head),b=JSON.parse(body.replace(/\|$/,''));
 if(h.type==='ATTR'&&b.parentId==='a5330c9b82e1d59a'&&b.key==='Symbol'){
  if(b.value!=='800e0a856d31de52')throw Error('Unexpected C1 symbol');
  b.value='8ccad080a9cefc49';changed++;return head+'||'+JSON.stringify(b)+'|';
 }return line;
});
if(changed!==1)throw Error('Wrong replacement count');
const written=await eda.sys_FileManager.setDocumentSource(out.join('\n'));
const removed=await eda.sch_PrimitiveComponent.delete('3b733bbabb2482ae');
await eda.sch_Document.save();return {changed,written,removed};
