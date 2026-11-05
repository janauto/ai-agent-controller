from pathlib import Path
import sys,json
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as A,Part,Mesh
P=Path(__file__).resolve().parent/'tool-check';P.mkdir(exist_ok=True)
d=A.newDocument('PACKV03_TOOL_CHECK');b=d.addObject('Part::Feature','Bracket');b.Shape=Part.makeBox(10,8,2).cut(Part.makeCylinder(1,2,A.Vector(5,4,0)));d.recompute();d.saveAs(str(P/'smoke.FCStd'));Part.export([b],str(P/'smoke.step'));b.Shape.exportStl(str(P/'smoke.stl'));A.closeDocument(d.Name);r=A.openDocument(str(P/'smoke.FCStd'));s=Part.read(str(P/'smoke.step'));m=Mesh.Mesh(str(P/'smoke.stl'));result={'FreeCAD':A.Version(),'native_reopened':r.Bracket.Shape.isValid(),'native_volume':r.Bracket.Shape.Volume,'step_solids':len(s.Solids),'step_volume':s.Volume,'stl_solid':m.isSolid(),'stl_bbox':[m.BoundBox.XLength,m.BoundBox.YLength,m.BoundBox.ZLength]};(P/'result.json').write_text(json.dumps(result,indent=2));print(result)
