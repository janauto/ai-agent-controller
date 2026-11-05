from pathlib import Path
import sys,json
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as A,Part
P=Path(__file__).resolve().parent;d=json.loads((P/'layout-v03.json').read_text());outer=Part.read(str(P/'outer-reference.brep'));boundary=Part.makeCompound(outer.Faces);cavity=Part.read(str(P/'inner-cavity.brep'))
def box(o):
 w,h,t=o.get('body_mm',o.get('size'));s=Part.makeBox(w,h,t,A.Vector(-w/2,-h/2,-t/2));T=o['matrix'];c=o['center'];m=A.Matrix(T[0][0],T[0][1],T[0][2],c[0],T[1][0],T[1][1],T[1][2],c[1],T[2][0],T[2][1],T[2][2],c[2],0,0,0,1);s.transformShape(m);return s
ant=box(d['antenna']);report=[]
for o in d['components']+[{**v,'ref':k} for k,v in d['boards'].items() if k!='MAIN']:
 s=box(o);r={'ref':o['ref'],'outer_surface_distance':boundary.distToShape(s)[0],'outside_cavity_volume':max(0,s.Volume-s.common(cavity).Volume)}
 if o['ref']!='U1':r['antenna_mm']=ant.distToShape(s)[0]
 if o['ref'].startswith('SW') or o['ref'].startswith('KEY'):report.append(r)
(P/'part-clearances.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
