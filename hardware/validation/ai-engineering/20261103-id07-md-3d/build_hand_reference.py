"""Fixed-bone right-hand surrogates, source STEP/FCStd and display tessellation.
Segmented skin volumes are references, not anatomical scans or deformable tissue.
"""
from pathlib import Path
import json,sys,math
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as A,Part,Import,MeshPart
P=Path(__file__).resolve().parent
R=json.loads((P/'right-hand-fit.json').read_text());fit=R['selected'];V=A.Vector
device=A.openDocument(str(P/'ID07_MD源文件.FCStd'))
doc=A.newDocument('ID07_RIGHT_HAND_REFERENCE')
mesh=[];check={'scope':'segmented geometric hand surrogate; not tissue/pressure simulation','poses':[]}
# Anatomical local frame: palm +Z, fingers +Y, right thumb +X.
# Rotation +90deg about Z maps wrist to the device's +X side. No reflection.
sections=[[-43,0,-36,.15,.15],[-40,0,-36,14,9],[-20,0,-34,14.5,9],
 [0,0,-33,15,9],[15,0,-33,21,10],[35,0,-33,29,10],
 [55,0,-33,33,10],[72,0,-32,34,10],[83,0,-30,33,9],
 [90,1,-28,28,8],[95,1,-27,.15,.15]]
def curve(pts):
 c=Part.BSplineCurve();c.interpolate(Points=pts,PeriodicFlag=True);return Part.Wire(c.toShape())
def sphere(center,r):return Part.makeSphere(r,V(*center))
def capsule(a,b,r0,r1):
 a,b=V(*a),V(*b);d=b-a;l=d.Length;d.normalize()
 return Part.makeCone(r0,r1,l,a,d)
def add(name,shape,scale,kind,pose,note):
 assert shape.isValid(),name
 o=doc.addObject('Part::Feature',name);o.Shape=shape;o.Label=name
 o.addProperty('App::PropertyString','Status');o.Status='CONCEPT ONLY / synthetic right hand'
 o.addProperty('App::PropertyString','Notes');o.Notes=note
 display=MeshPart.meshFromShape(Shape=shape,LinearDeflection=.45,AngularDeflection=.35,Relative=False)
 verts,tris=display.Topology
 mesh.append({'name':name,'scale':scale,'kind':kind,'pose':pose,'color':[.68,.78,.83],
              'vertices':[[p.x,p.y,p.z] for p in verts],'triangles':tris,'note':note})
 return o
for ip,p in enumerate(fit['poses']):
 scale=p['scale'];grip=p['grip_y_mm'];tag=str(int(scale*100));objects=[]
 def transform(x,y,z):
  gx,gy=64-y,63+x
  return V(20+(gx-20)*scale,63+(gy-63)*scale+grip,-31+(z+31)*scale+2)
 profiles=[]
 for y,x,z,rx,rz in sections:
  profiles.append(curve([transform(x+rx*math.cos(t),y,z+rz*math.sin(t)*(0.93 if math.sin(t)>0 else 1)) for t in [i*2*math.pi/40 for i in range(40)]]))
 palm=Part.makeLoft(profiles,True,False,False,3)
 objects.append(add('RIGHT_PALM_'+tag,palm,scale,'palm','both','Canonical RIGHT palm, rigid +90deg Z rotation determinant +1. Wrist enters from +X. Synthetic, no scan.'))
 # Thenar mass scaled from the project illustration, kept separate from bone chain.
 m=A.Matrix();m.A11=12.4*scale;m.A22=24*scale;m.A33=10.1*scale
 thenar=Part.makeSphere(1).transformGeometry(m);thenar.rotate(V(),V(0,0,1),90);thenar.translate(transform(20,40,-33.5))
 objects.append(add('THENAR_'+tag,thenar,scale,'palm','both','Illustrative thenar volume.'))
 pc={'scale':scale,'grip_y_mm':grip,'bone_length_errors_mm':{},'actual_cad_tip_clearance_mm':{}}
 for name in ['index','middle','ring','pinky','thumb_L','thumb_R']:
  f=p[name];j=f['joints'];lengths=f['bone_lengths_mm'];errs=[]
  for a,b,l in zip(j,j[1:],lengths):errs.append(abs((V(*b)-V(*a)).Length-l))
  assert max(errs)<1e-8,(name,errs)
  pc['bone_length_errors_mm'][name]=max(errs)
  tipr=({'index':7.2,'middle':7.5,'ring':7,'pinky':5.7}.get(name,8))*scale
  skin=[]
  for i,point in enumerate(j):skin.append(sphere(point,tipr*(1.2-.2*i/(len(j)-1))))
  for i,(a,b) in enumerate(zip(j,j[1:])):
   skin.append(capsule(a,b,tipr*(1.2-.2*i/(len(j)-1)),tipr*(1.2-.2*(i+1)/(len(j)-1))))
  shape=skin[0].multiFuse(skin[1:]).removeSplitter()
  pose=name[-1] if name.startswith('thumb_') else 'GRIP'
  objects.append(add('RIGHT_'+name.upper()+'_'+tag,shape,scale,name,pose,'Fixed bone lengths; segmented skin surrogate.'))
  targetpart={'middle':'SIDE_V','ring':'SIDE_S','thumb_L':'TOP_LEFT','thumb_R':'TOP_RIGHT'}.get(name)
  if targetpart:
   target=device.getObject(targetpart).Shape
   distance=Part.Vertex(V(*j[-1])).distToShape(target)[0]
   pc['actual_cad_tip_clearance_mm'][name]={'centre_to_part_mm':distance,'tip_radius_mm':tipr,
      'centre_distance_minus_radius_mm':distance-tipr,'interpretation':'positive gap / negative possible skin overlap; surrogate sphere only'}
  print('hand',scale,name,flush=True)
 # Extend each digit with its same bone lengths, for a visible chirality check.
 for name in ['index','middle','ring','pinky','thumb_L']:
  f=p[name];j=[V(*f['joints'][0])];lengths=f['bone_lengths_mm']
  if name.startswith('thumb'):
   direction=V(-.8,.6,.06);direction.normalize();radius=8*scale
  else:
   direction=V(-1,0,0);radius={'index':7.2,'middle':7.5,'ring':7,'pinky':5.7}[name]*scale
  for bone_index,length in enumerate(lengths):
   d=V(-15,22,10) if name.startswith('thumb') and bone_index==0 else direction
   d.normalize();j.append(j[-1]+d*length)
  pts=[[v.x,v.y,v.z] for v in j];skin=[]
  for i,point in enumerate(pts):skin.append(sphere(point,radius*(1.2-.2*i/(len(pts)-1))))
  for i,(a,b) in enumerate(zip(pts,pts[1:])):
   skin.append(capsule(a,b,radius*(1.2-.2*i/(len(pts)-1)),radius*(1.2-.2*(i+1)/(len(pts)-1))))
  add('RIGHT_OPEN_'+name.upper()+'_'+tag,skin[0].multiFuse(skin[1:]).removeSplitter(),scale,name,'OPEN','Open RIGHT hand check; identical digit bone lengths, no reflection.')
  mesh[-1]['joints']=pts
 check['poses'].append(pc)
 if abs(scale-1)<1e-6:
  # Main MD reference only includes the L-thumb pose; R stored separately.
  Import.export([o for o in objects if 'THUMB_R' not in o.Name],str(P/'右手试握_标准尺度_L姿态.step'))
  Import.export([o for o in objects if 'THUMB_L' not in o.Name],str(P/'右手试握_标准尺度_R姿态.step'))
doc.recompute();doc.saveAs(str(P/'右手试握_参考源.FCStd'))
(P/'hand-mesh.json').write_text(json.dumps(mesh,separators=(',',':')))
(P/'right-hand-reference-check.json').write_text(json.dumps(check,ensure_ascii=False,indent=2))
print(json.dumps(check,ensure_ascii=False),flush=True)
