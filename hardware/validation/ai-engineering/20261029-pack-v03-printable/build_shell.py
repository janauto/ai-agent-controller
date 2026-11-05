from pathlib import Path
import sys,json,math
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as A,Part
P=Path(__file__).resolve().parent;src=json.loads((P/'source-rings.json').read_text());rings=src['rings'];ys=src['ys']
def wire(points):
 c=Part.BSplineCurve();c.interpolate(Points=[A.Vector(*p) for p in points],PeriodicFlag=True);return Part.Wire(c.toShape())
outer=Part.makeLoft([wire(r) for r in rings],True,True);print('outer',outer.isValid(),len(outer.Solids),outer.Volume,flush=True)
inner=[]
for y,r in zip(ys,rings):
 if y<2 or y>108.1:continue
 cy=sum(p[1] for p in r)/len(r);zmin=min(p[2] for p in r);zmax=max(p[2] for p in r);cz=(zmin+zmax)/2;rx=(max(p[0] for p in r)-min(p[0] for p in r))/2;rz=(zmax-zmin)/2;slope=.2*min(1,max(0,(y-92)/(103.7-92)))
 rr=[]
 for x,yy,z in r:
  nz=cz+(z-cz)*(rz-2.2)/rz;ny=yy+slope*(z-nz)
  if y==108.1:ny-=.5
  rr.append([x*(rx-2.2)/rx,ny,nz])
 inner.append(rr)
inside=Part.makeLoft([wire(r) for r in inner],True,True);print('inner',inside.isValid(),len(inside.Solids),inside.Volume,flush=True)
shell=outer.cut(inside);print('shell',shell.isValid(),len(shell.Solids),shell.Volume,flush=True)
outer.exportBrep(str(P/'outer-reference.brep'));inside.exportBrep(str(P/'inner-cavity.brep'));shell.exportBrep(str(P/'shell-blank.brep'))
report={'outer_valid':outer.isValid(),'outer_solids':len(outer.Solids),'inner_valid':inside.isValid(),'shell_valid':shell.isValid(),'shell_solids':len(shell.Solids),'bbox_mm':[outer.BoundBox.XLength,outer.BoundBox.YLength,outer.BoundBox.ZLength],'wall_surface_min_mm':Part.makeCompound(outer.Faces).distToShape(Part.makeCompound(inside.Faces))[0],'method':'32-point periodic BSpline section, ruled loft; 2.2mm radial inward budget, cavity roof offset2.2mm; derived from source sampled sections, not original manufacture CAD'}
(P/'shell-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(report)
