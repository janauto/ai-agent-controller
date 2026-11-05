"""Read actual R3 outer BRep flank positions and normals for refinement."""
from pathlib import Path
import sys,json
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as A,Part
P=Path(__file__).resolve().parent
d=A.openDocument(str(P/'ID07_MD源文件.FCStd'));s=d.getObject('Outer_Loft').Shape
m=A.Matrix();m.A11=1.04;m.A33=1.06;shape=s.transformGeometry(m);out={}
for y in sorted(set([65,69,73,77,81,85,45,49,53,57,61])):
 for z in [0,3,6,9,10,10.5,11]:
  line=Part.makeLine(A.Vector(60,y,z),A.Vector(0,y,z));hit=line.common(shape)
  if not hit.Vertexes:continue
  p=max([v.Point for v in hit.Vertexes],key=lambda p:p.x)
  if p.x<.01:continue
  face=min(shape.Faces,key=lambda f:f.distToShape(Part.Vertex(p))[0])
  u,v=face.Surface.parameter(p);n=face.normalAt(u,v)
  if n.x<0:n=-n
  n.normalize();out['%g,%g'%(y,z)]={'point':[p.x,p.y,p.z],'normal':[n.x,n.y,n.z]}
(P/'actual-cad-contacts.json').write_text(json.dumps(out,indent=2));print('sampled',len(out))
