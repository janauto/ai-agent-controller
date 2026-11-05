const plan={"ref": "U6", "uuid": "7b98c5946d98453785a1344836898168", "libraryUuid": "97be4eb72ce146b1b2c83b2b56b91851", "pads": {"1": {"x": -1.0, "y": -2.2, "angle": 0, "type": "RECT", "width": 0.3, "height": 1.45, "radius": 0.05, "mask": 0.05, "paste": 0}, "2": {"x": -0.5, "y": -2.2, "angle": 0, "type": "RECT", "width": 0.3, "height": 1.45, "radius": 0.05, "mask": 0.05, "paste": 0}, "3": {"x": 0.0, "y": -2.2, "angle": 0, "type": "RECT", "width": 0.3, "height": 1.45, "radius": 0.05, "mask": 0.05, "paste": 0}, "4": {"x": 0.5, "y": -2.2, "angle": 0, "type": "RECT", "width": 0.3, "height": 1.45, "radius": 0.05, "mask": 0.05, "paste": 0}, "5": {"x": 1.0, "y": -2.2, "angle": 0, "type": "RECT", "width": 0.3, "height": 1.45, "radius": 0.05, "mask": 0.05, "paste": 0}, "6": {"x": 1.0, "y": 2.2, "angle": 0, "type": "RECT", "width": 0.3, "height": 1.45, "radius": 0.05, "mask": 0.05, "paste": 0}, "7": {"x": 0.5, "y": 2.2, "angle": 0, "type": "RECT", "width": 0.3, "height": 1.45, "radius": 0.05, "mask": 0.05, "paste": 0}, "8": {"x": 0.0, "y": 2.2, "angle": 0, "type": "RECT", "width": 0.3, "height": 1.45, "radius": 0.05, "mask": 0.05, "paste": 0}, "9": {"x": -0.5, "y": 2.2, "angle": 0, "type": "RECT", "width": 0.3, "height": 1.45, "radius": 0.05, "mask": 0.05, "paste": 0}, "10": {"x": -1.0, "y": 2.2, "angle": 0, "type": "RECT", "width": 0.3, "height": 1.45, "radius": 0.05, "mask": 0.05, "paste": 0}}, "paste_polygons": [], "paste_area_mm2": 0, "restore": "18-IMU-ground-final.epro2", "source": "TI DRV2605LDGSR page 70, DGS0010A 4221984/A 05/2015", "expected_old_paste_fills": 0, "stencil_thickness_mm": 0.1};
if(identity.uuid!=='0133d0f8cb5cbe71')throw Error('Start from main PCB');
const tab=await eda.lib_Footprint.openInEditor(plan.uuid,plan.libraryUuid);
await eda.dmt_EditorControl.activateDocument(tab);
try {
 const current=await eda.dmt_SelectControl.getCurrentDocumentInfo();
 if(current.uuid!==plan.uuid||current.parentLibraryUuid!==plan.libraryUuid)throw Error('Wrong private footprint');
 const before=await eda.sys_FileManager.getDocumentSource();
 const oldPaste=await eda.pcb_PrimitiveFill.getAll(7);
 if(oldPaste.length!==plan.expected_old_paste_fills)throw Error('Unexpected existing paste; do not rerun');
 let count=0,bodyCount=0;
 const updated=before.split('\n').map(line=>{
  if(!line.includes('||'))return line;
  const [hs,bs]=line.split('||'),h=JSON.parse(hs),b=JSON.parse(bs.replace(/\|$/,''));
  if(h.type==='PAD'){
   const q=plan.pads[b.num];if(!q)throw Error('Unexpected pin '+b.num);count++;
   Object.assign(b,{layerId:1,hole:null,plated:true,centerX:q.x/.0254,centerY:q.y/.0254,padAngle:q.angle,padOffsetX:0,padOffsetY:0,relativeAngle:0,topSolderExpansion:q.mask/.0254,bottomSolderExpansion:q.mask/.0254,topPasteExpansion:q.paste,bottomPasteExpansion:q.paste});
   b.defaultPad={padType:q.type,width:q.width/.0254,height:q.height/.0254};
   if(q.type==='RECT')b.defaultPad.radius=q.radius/.0254;
   return hs+'||'+JSON.stringify(b)+'|';
  }
  if(plan.body_mm&&h.type==='POLY'&&b.layerId===48){
   const x=plan.body_mm[0]/2/.0254,y=plan.body_mm[1]/2/.0254;
   b.path=[-x,-y,'L',x,-y,x,y,-x,y,-x,-y];bodyCount++;
   return hs+'||'+JSON.stringify(b)+'|';
  }
  return line;
 }).join('\n');
 if(count!==Object.keys(plan.pads).length||(plan.body_mm&&bodyCount!==1))throw Error('Geometry count mismatch');
 if(!await eda.sys_FileManager.setDocumentSource(updated))throw Error('PAD source update failed');
 // Delete only after source update so the old source cannot restore the fills.
 if(oldPaste.length&&!await eda.pcb_PrimitiveFill.delete(oldPaste))throw Error('Old paste removal failed');
 const created=[];
 for(const path of plan.paste_polygons){
  const shape=eda.pcb_MathPolygon.createPolygon(path);
  const fill=await eda.pcb_PrimitiveFill.create(7,shape,'',0,0,false);
  if(!fill)throw Error('Paste fill creation failed');created.push(fill);
 }
 if(!await eda.pcb_Document.save())throw Error('Private footprint save failed');
 const source=await eda.sys_FileManager.getDocumentSource();
 const closed=await eda.dmt_EditorControl.closeDocument(tab);
 return {identity:current,before,source,count,bodyCount,deletedPaste:oldPaste,created,closed,plan};
}finally {await eda.dmt_EditorControl.activateDocument('0133d0f8cb5cbe71@fcdb968b44ed42aea16e526ed94a0932');}
