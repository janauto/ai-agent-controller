const uuid='f17c3f50cd6e4881a49780fa128e7dc5',library='97be4eb72ce146b1b2c83b2b56b91851';
const tab=await eda.lib_Footprint.openInEditor(uuid,library);
await eda.dmt_EditorControl.activateDocument(tab);
try{
 const current=await eda.dmt_SelectControl.getCurrentDocumentInfo();
 if(current.uuid!==uuid||current.parentLibraryUuid!==library)throw Error('Wrong private footprint');
 if((await eda.pcb_PrimitiveRegion.getAll()).length)throw Error('Keepouts already exist; inspect before repeating');
 const before=await eda.sys_FileManager.getDocumentSource();let count=0;
 const rows=before.split('\n').map(line=>{
  if(!line.includes('||'))return line;
  const i=line.indexOf('||'),header=JSON.parse(line.slice(0,i));
  if(header.type!=='PAD')return line;
  const body=JSON.parse(line.slice(i+2).replace(/\|$/,''));
  if(!['1','2','3','4'].includes(body.num))throw Error('Unexpected pad');
  body.layerId=1;body.hole=null;body.plated=true;
  body.centerX=(['1','3'].includes(body.num)?-3.1:3.1)/.0254;
  body.centerY=(['1','2'].includes(body.num)?1.85:-1.85)/.0254;
  body.defaultPad={padType:'RECT',width:1.8/.0254,height:1.1/.0254,radius:0};
  body.padOffsetX=0;body.padOffsetY=0;count++;
  return JSON.stringify(header)+'||'+JSON.stringify(body)+'|';
 });
 if(count!==4)throw Error('Unexpected pad count');
 await eda.sys_FileManager.setDocumentSource(rows.join('\n'));
 const created=[];
 for(const [a,b,name] of [[-4,-1,'LEFT'],[1,4,'RIGHT']]){
  const mm=v=>v/.0254,poly=eda.pcb_MathPolygon.createPolygon([mm(a),mm(-1.3),'L',mm(b),mm(-1.3),mm(b),mm(1.3),mm(a),mm(1.3),mm(a),mm(-1.3)]);
  const r=await eda.pcb_PrimitiveRegion.create(1,poly,[5,6,7],'SKQG_CONTACT_KEEPOUT_'+name,.1/.0254,true);
  if(!r)throw Error('Keepout creation failed');created.push(r);
 }
 if(!await eda.pcb_Document.save())throw Error('Footprint save failed');
 const source=await eda.sys_FileManager.getDocumentSource();
 const closed=await eda.dmt_EditorControl.closeDocument(tab);
 return {identity:current,before,source,created,closed,scope:'Private footprint only; not yet applied to main PCB or schematic'};
}finally{await eda.dmt_EditorControl.activateDocument('0133d0f8cb5cbe71@fcdb968b44ed42aea16e526ed94a0932');}
