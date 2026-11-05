#!/usr/bin/env python3
"""Prepare private DRC0010J copper/paste geometry from TI drawing 4218878/B."""
import json,pathlib
from shapely.geometry import box
from shapely.ops import unary_union
P=pathlib.Path(__file__).resolve().parents[1]
def path(poly):
    pts=list(poly.exterior.coords);out=[pts[0][0]/.0254,pts[0][1]/.0254,'L']
    for x,y in pts[1:]:out.extend([x/.0254,y/.0254])
    return out
def rounded(x,y,w,h,r=.05):return box(x-w/2+r,y-h/2+r,x+w/2-r,y+h/2-r).buffer(r,resolution=12)
ep=unary_union([box(-.825,-1.2,.825,1.2)]+[box(x-.125,min(y,y+.5),x+.125,max(y,y+.5))for x in [-.25,.25]for y in [1.2,-1.7]])
paste=[rounded(0,y,1.5,1.06)for y in [-.63,.63]]+[rounded(x,y,.25,.34)for x in [-.25,.25]for y in [-1.53,1.53]]
assert all(ep.buffer(.000001).covers(x)for x in paste)
plan={'source':'TI TPS63001DRCR.pdf pages 24-25; DRC0010J 4218878/B 07/2018','units':'mm','ep_copper_mm2':ep.area,'paste_mm2':sum(x.area for x in paste),'paste_fraction':sum(x.area for x in paste)/ep.area,'ep_polygon_mil':path(ep),'paste_polygons_mil':[path(x)for x in paste],'pads':{str(n):{'x':(-1.4 if n<=5 else 1.4)/.0254,'y':((1-(n-1)*.5)if n<=5 else(-1+(n-6)*.5))/.0254}for n in range(1,11)}}
(P/'snapshots/u8-footprint-plan.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2))
script="const plan="+json.dumps(plan)+";\n"+r'''
const uuid='2b57741b16384c76870454f0677b13e2',lib='97be4eb72ce146b1b2c83b2b56b91851';
const tab=await eda.lib_Footprint.openInEditor(uuid,lib);await eda.dmt_EditorControl.activateDocument(tab);
try {
 const active=await eda.dmt_SelectControl.getCurrentDocumentInfo();
 if(active.uuid!==uuid||active.parentLibraryUuid!==lib)throw Error('Wrong private footprint');
 const before=await eda.sys_FileManager.getDocumentSource();
 const pads=await eda.pcb_PrimitivePad.getAll();if(pads.length!==11)throw Error('Wrong pad count');
 if((await eda.pcb_PrimitiveFill.getAll(7)).length)throw Error('Paste windows already exist; inspect first');
 const edited=[];
 for(const pad of pads){
  const q=JSON.parse(JSON.stringify(pad)),n=q.padNumber;
  const common={layer:1,padNumber:n,rotation:0,net:'',hole:null,holeOffsetX:0,holeOffsetY:0,holeRotation:0,metallization:false,solderMaskAndPasteMaskExpansion:{topSolderMask:.07/.0254,bottomSolderMask:.07/.0254,topPasteMask:0,bottomPasteMask:0},primitiveLock:false};
  if(n==='11')Object.assign(common,{x:0,y:0,pad:['POLYGON',plan.ep_polygon_mil],solderMaskAndPasteMaskExpansion:{topSolderMask:.07/.0254,bottomSolderMask:.07/.0254,topPasteMask:-1000,bottomPasteMask:-1000}});
  else {if(!plan.pads[n])throw Error('Unexpected pad');Object.assign(common,plan.pads[n],{pad:['RECT',.6/.0254,.24/.0254,.05/.0254]});}
  const result=await eda.pcb_PrimitivePad.modify(pad,common);if(!result)throw Error('Pad update failed');edited.push(result);
 }
 const fills=[];
 for(const coords of plan.paste_polygons_mil){const poly=eda.pcb_MathPolygon.createPolygon(coords);const f=await eda.pcb_PrimitiveFill.create(7,poly,'',0,0,false);if(!f)throw Error('Paste fill failed');fills.push(f);}
 if(!await eda.pcb_Document.save())throw Error('Footprint save failed');
 await eda.dmt_EditorControl.closeDocument(tab);
 return {identity:active,before,edited,fills,scope:'Private footprint only; product PCB not yet changed'};
}finally {await eda.dmt_EditorControl.activateDocument('0133d0f8cb5cbe71@fcdb968b44ed42aea16e526ed94a0932');}
'''
(P/'scripts/edit-private-u8-footprint.js').write_text(script)
print({k:v for k,v in plan.items()if k not in ['ep_polygon_mil','paste_polygons_mil','pads']})
