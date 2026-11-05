const lib='97be4eb72ce146b1b2c83b2b56b91851',results=[];
for(const [axis,uuid] of [['H','ab334d68894b446cba8ee312f86bfc30'],['V','278758037beb4375b03baa844ce1b068']]){
 const tab=await eda.lib_Footprint.openInEditor(uuid,lib);await eda.dmt_EditorControl.activateDocument(tab);
 try{
  const active=await eda.dmt_SelectControl.getCurrentDocumentInfo();
  if(active.uuid!==uuid||active.parentLibraryUuid!==lib)throw Error('Wrong private wire footprint');
  const before=await eda.sys_FileManager.getDocumentSource();
  const oldFills=await eda.pcb_PrimitiveFill.getAll();
  if(![0,5].includes(oldFills.length))throw Error('Unexpected fill population');
  let pads=0;
  const bx=axis==='H'?2.65:1.15,by=axis==='H'?1.4:2.9;
  const paths={e4:[-bx,-by,'L',-bx,by,bx,by,bx,-by,-bx,-by],
   e9:[-bx,-by+.5,'L',-bx,-by],e10:[-bx,-by,'L',-bx+.5,-by],
   e11:[-bx,-by,'L',-bx,by],e12:[-bx,by,'L',bx,by],e13:[bx,by,'L',bx,-by],e14:[bx,-by,'L',-bx,-by]};
  const edited=before.split('\n').map(line=>{
   if(!line.includes('||'))return line;
   const [hs,bs]=line.split('||'),h=JSON.parse(hs),b=JSON.parse(bs.replace(/\|$/,''));
   if(h.type==='PAD'){
    if(!['1','2'].includes(b.num))throw Error('Unexpected wire pin');pads++;
    const sign=b.num==='1'?-1:1;
    Object.assign(b,{centerX:axis==='H'?sign*1.5/.0254:0,centerY:axis==='H'?0:sign*1.5/.0254,
     padAngle:0,relativeAngle:0,padOffsetX:0,padOffsetY:0,hole:null,
     defaultPad:{padType:'RECT',width:1.5/.0254,height:2/.0254,radius:0},
     topSolderExpansion:.05/.0254,bottomSolderExpansion:.05/.0254,
     topPasteExpansion:-100/.0254,bottomPasteExpansion:-100/.0254});
   }
   if(h.type==='POLY'){
    if(!paths[h.id])throw Error('Unexpected legacy outline id');
    b.path=paths[h.id].map(v=>typeof v==='number'?v/.0254:v);
    b.layerId=['e9','e10'].includes(h.id)?3:13;b.width=.15/.0254;
   }
   if(h.type==='ATTR'&&b.key==='Footprint')b.value='PACK_V03_R5_WIRE_'+axis+'_P3_PAD1_5x2';
   if(h.type==='ATTR'&&b.key==='Designator')b.value='J?';
   return hs+'||'+JSON.stringify(b)+'|';
  }).join('\n');
  if(pads!==2)throw Error('Wrong wire pad count');
  if(!await eda.sys_FileManager.setDocumentSource(edited))throw Error('Existing-record update rejected');
  if(oldFills.length&&!await eda.pcb_PrimitiveFill.delete(oldFills))throw Error('Old resistor fill removal failed');
  if(!await eda.pcb_Document.save())throw Error('Wire footprint save failed');
  const after=await eda.sys_FileManager.getDocumentSource();
  const rows=after.split('\n').filter(x=>x.includes('||')).map(x=>{const[a,b]=x.split('||');return[JSON.parse(a),JSON.parse(b.replace(/\|$/,''))];});
  const actual=rows.filter(x=>x[0].type==='PAD').map(x=>x[1]);
  if(actual.length!==2||actual.some(p=>Math.abs(p.defaultPad.width*.0254-1.5)>.00001||Math.abs(p.defaultPad.height*.0254-2)>.00001||(p.relativeAngle??0)!==0))throw Error('Saved pad dimensions differ');
  if(rows.some(x=>x[0].type==='FILL'))throw Error('Resistor fills remain');
  await eda.dmt_EditorControl.closeDocument(tab);
  results.push({axis,uuid,before,after,actual,removedFills:oldFills.length,verified:true});
 }finally{await eda.dmt_EditorControl.activateDocument('502319e8b5256f52@fcdb968b44ed42aea16e526ed94a0932');}
}
return {results};
