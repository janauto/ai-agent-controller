const plans=[{"ref": "U6", "old": "7b98c5946d98453785a1344836898168", "name": "PACK_V03_DRV2605L_DGS_R2", "uuid": "7b5396d3d85c4e41ae0e6c4a4513e75b", "libraryUuid": "97be4eb72ce146b1b2c83b2b56b91851"}, {"ref": "U8", "old": "2b57741b16384c76870454f0677b13e2", "name": "PACK_V03_TPS63001_DRC_R2", "uuid": "b53db35c942c425f9c86f87c16260c5c", "libraryUuid": "97be4eb72ce146b1b2c83b2b56b91851"}];
if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Start from main PCB');
const results=[];
for(const plan of plans){
 const tab=await eda.lib_Footprint.openInEditor(plan.uuid,plan.libraryUuid);
 await eda.dmt_EditorControl.activateDocument(tab);
 try {
  const current=await eda.dmt_SelectControl.getCurrentDocumentInfo();
  if(current.uuid!==plan.uuid||current.parentLibraryUuid!==plan.libraryUuid)throw Error('Wrong private footprint');
  const before=await eda.sys_FileManager.getDocumentSource();let count=0;
  const source=before.split('\n').map(line=>{
   if(!line.includes('||'))return line;
   const [hs,bs]=line.split('||'),h=JSON.parse(hs),b=JSON.parse(bs.replace(/\|$/,''));
   if(h.type==='PAD'&&b.defaultPad.padType==='RECT'){
    const pad=b.defaultPad;
    if(Math.abs(pad.radius-1.9685039370078743)>.00001)throw Error('Unexpected radius; do not rerun');
    pad.radius=200*.05/(Math.min(pad.width,pad.height)*.0254);count++;
    return hs+'||'+JSON.stringify(b)+'|';
   }
   return line;
  }).join('\n');
  if(count!==10)throw Error('Expected 10 lead pads');
  if(!await eda.sys_FileManager.setDocumentSource(source))throw Error('Source write failed');
  if(!await eda.pcb_Document.save())throw Error('Private footprint save failed');
  const after=await eda.sys_FileManager.getDocumentSource();
  await eda.dmt_EditorControl.closeDocument(tab);
  const reopened=await eda.lib_Footprint.openInEditor(plan.uuid,plan.libraryUuid);
  await eda.dmt_EditorControl.activateDocument(reopened);
  const reread=await eda.sys_FileManager.getDocumentSource();
  results.push({plan,before,after,reopenedSource:reread,count});
 } finally {await eda.dmt_EditorControl.activateDocument('0133d0f8cb5cbe71@fcdb968b44ed42aea16e526ed94a0932');}
}
return {results,scope:'RECT corner radius conversion only; 0.05 mm target'};
