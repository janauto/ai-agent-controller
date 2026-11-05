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
sections=[[-52,-2,-39,.15,.15],[-50,-2,-39,13.7,9.5],[-36,-1,-37,14.8,9.7],[-15,0,-34,16.5,9.3],
 [3,0,-33,18,9.3],[18,-1,-33.5,21,10],[35,-1,-34,25,10.9],[55,0,-34,27,10.8],
 [72,2,-34,26.4,10.7],[86,7,-33,22.3,10],[94,15,-30,12,8.3],[98,19,-28,.15,.15]]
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
  return V(x*scale,52+(y-52)*scale+grip,-31+(z+31)*scale+2)
 profiles=[]
 for y,x,z,rx,rz in sections:
  profiles.append(curve([transform(x+rx*math.cos(t),y,z+rz*math.sin(t)*(0.93 if math.sin(t)>0 else 1)) for t in [i*2*math.pi/40 for i in range(40)]]))
 palm=Part.makeLoft(profiles,True,False,False,3)
 objects.append(add('RIGHT_PALM_'+tag,palm,scale,'palm','both','Unmirrored project palm, scaled at fixed pivot; no scan fidelity.'))
 # Thenar mass scaled from the project illustration, kept separate from bone chain.
 m=A.Matrix();m.A11=12.4*scale;m.A22=24*scale;m.A33=10.1*scale
 thenar=Part.makeSphere(1).transformGeometry(m);thenar.translate(transform(-18.2,69,-33.5))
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
  pose=name[-1] if name.startswith('thumb_') else 'both'
  objects.append(add('RIGHT_'+name.upper()+'_'+tag,shape,scale,name,pose,'Fixed bone lengths; segmented skin surrogate.'))
  targetpart={'middle':'SIDE_V','ring':'SIDE_S','thumb_L':'TOP_LEFT','thumb_R':'TOP_RIGHT'}.get(name)
  if targetpart:
   target=device.getObject(targetpart).Shape
   distance=Part.Vertex(V(*j[-1])).distToShape(target)[0]
   pc['actual_cad_tip_clearance_mm'][name]={'centre_to_part_mm':distance,'tip_radius_mm':tipr,
      'centre_distance_minus_radius_mm':distance-tipr,'interpretation':'positive gap / negative possible skin overlap; surrogate sphere only'}
  print('hand',scale,name,flush=True)
 check['poses'].append(pc)
 if abs(scale-1)<1e-6:
  # Main MD reference only includes the L-thumb pose; R stored separately.
  Import.export([o for o in objects if 'THUMB_R' not in o.Name],str(P/'右手试握_标准尺度_L姿态.step'))
  Import.export([o for o in objects if 'THUMB_L' not in o.Name],str(P/'右手试握_标准尺度_R姿态.step'))
doc.recompute();doc.saveAs(str(P/'右手试握_参考源.FCStd'))
(P/'hand-mesh.json').write_text(json.dumps(mesh,separators=(',',':')))
(P/'right-hand-reference-check.json').write_text(json.dumps(check,ensure_ascii=False,indent=2))
print(json.dumps(check,ensure_ascii=False),flush=True)
