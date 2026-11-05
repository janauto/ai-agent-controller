from pathlib import Path
import sys,json,math
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as A, Part, Import
P=Path(__file__).resolve().parent; V=A.Vector
d=A.newDocument('ThumbArc_ID_MD_R2'); meta=[]
profiles=[(0,2,2),(2,11,10),(6,17,14),(15,19,16),(30,19.5,17),(48,18.5,17),(65,17.7,17),(82,18.3,17.8),(96,20.5,19),(108,23,20),(122,24.5,21),(138,24,21),(150,23,20)]
params={'units':'mm','status':'ID surface reconstruction / MD starting proposal, not tooling release','profiles_y_rx_rz':profiles,'pcb_transform':{'translation':[-12,8,-2.5],'rotation':'identity; no mirroring or scale'},'construction_inset_mm':1.6,'source':'approved.png','keys':{'front_L':[-10,114],'front_R':[10,114],'rear_voice':[2,85],'rear_draw':[-2,68]},'battery_nominal':[20,40,6],'source_geometry_limit':'supplier STEP has 215 solids; completeness of component models not proven'}
(P/'parameters.json').write_text(json.dumps(params,indent=2))
def group(n):return d.addObject('App::DocumentObjectGroup',n)
g=group('ID_PROPOSED');refs=group('SOURCE_PCB');per=group('PERIPHERAL_PROPOSALS');sec=group('EDITABLE_SECTIONS')
def add(n,s,c,grp,note):
 o=d.addObject('Part::Feature',n);o.Shape=s;grp.addObject(o)
 o.addProperty('App::PropertyString','DesignStatus');o.DesignStatus=note
 o.addProperty('App::PropertyColor','IDColor');o.IDColor=c
 meta.append({'name':n,'color':list(c),'group':grp.Name,'note':note})
 return o
def ring(y,rx,rz,inset=0):
 pts=[]
 for i in range(40):
  t=2*math.pi*i/40;x=max(.3,rx-inset)*math.cos(t);z=max(.3,rz-inset)*math.sin(t)
  yy=y
  pts.append(V(x,yy,z))
 c=Part.BSplineCurve();c.interpolate(pts,PeriodicFlag=True);return Part.Wire(c.toShape())
def loft(n,rows,inset):
 sections=[]
 for i,(y,rx,rz) in enumerate(rows):
  o=d.addObject('Part::Feature',n+'_section_%02d'%i);o.Shape=ring(y,rx,rz,inset);sec.addObject(o);sections.append(o)
 o=d.addObject('Part::Loft',n);o.Sections=sections;o.Solid=True;sec.addObject(o);d.recompute();assert o.Shape.isValid();return o.Shape
outer_raw=loft('OuterEditableLoft',profiles,0)
cutpts=[V(-60,133-.43*z,z) for z in [-60,60]]
face=Part.Face(Part.makePolygon([V(-60,133+.43*60,-60),V(60,133+.43*60,-60),V(60,133-.43*60,60),V(-60,133-.43*60,60),V(-60,133+.43*60,-60)]))
limit=face.extrude(V(0,-200,0))
outer=outer_raw.common(limit)
try:
 edges=[e for e in outer.Edges if all(abs(v.Point.y+.43*v.Point.z-133)<.01 for v in e.Vertexes)]
 outer=outer.makeFillet(4.0,edges)
except Exception as err:print('CROWN_FILLET_PENDING',str(err),flush=True)
assert outer.isValid()
inner_raw=loft('CavityBudgetLoft',[(2.0,8,7)]+profiles[2:],1.6)
inner_limit=limit.copy();inner_limit.translate(V(0,-2,0));inner=inner_raw.common(inner_limit)
skin=outer.cut(inner)
def box(x,y,z,dx,dy,dz):return Part.makeBox(dx,dy,dz,V(x,y,z))
def mask(x,y,w,h,z,dz):
 # Rounded rectangle with explicit radius and tangent arcs, extruded in Z.
 r=min(2.5,w/4,h/4);x0=x-w/2;y0=y-h/2
 s=box(x0+r,y0,z,w-2*r,h,dz).fuse(box(x0,y0+r,z,w,h-2*r,dz))
 for xx in [x0+r,x0+w-r]:
  for yy in [y0+r,y0+h-r]:s=s.fuse(Part.makeCylinder(r,dz,V(xx,yy,z)))
 return s.removeSplitter()
keyobjs=[]
def thumbmask(which,gap=0):
 pts=[(-20.5,120),(-13,125),(-1,125),(-1,104),(-9,102),(-18,106),(-21.5,113)]
 if which=='KEY_R':pts=[(-x,y+.8) for x,y in pts]
 cx=sum(x for x,y in pts)/len(pts);cy=sum(y for x,y in pts)/len(pts)
 c=Part.BSplineCurve();c.interpolate([V(cx+(x-cx)*(1+gap/20),cy+(y-cy)*(1+gap/20),0) for x,y in pts],PeriodicFlag=True)
 s=Part.Face(Part.Wire(c.toShape())).extrude(V(0,0,40)).common(box(-40,80,12,80,60,28))
 left=Part.Face(Part.makePolygon([V(-50,80,0),V(-4.82,80,0),V(3.58,140,0),V(-50,140,0),V(-50,80,0)])).extrude(V(0,0,40))
 return s.common(left) if which=='KEY_L' else s.cut(left)
for n,x,y,w,h,front in [('KEY_L',-10,114,18,23,True),('KEY_R',10,114,18,23,True),('KEY_VOICE',2,85,14,11,False),('KEY_DRAW',-2,68,14,11,False)]:
 z=0 if front else -40
 keymask=thumbmask(n) if front else mask(x,y,w,h,z,40)
 opening=thumbmask(n,.45) if front else mask(x,y,w+.45,h+.45,z,40)
 key=skin.common(keymask);skin=skin.cut(opening)
 keyobjs.append(add(n,key,(.90,.89,.86) if front else (.48,.49,.48),g,'ID key skin only; actuator/guide/stroke MD work; position tentative'))
# Flowing rear-panel boundary in the YZ plane, extruded across X.
yz=[(0,-9),(18,-9),(40,-8),(62,-6),(82,-2),(103,5),(122,12),(150,18)]
c=Part.BSplineCurve();c.interpolate([V(-60,y,z) for y,z in yz])
e=c.toShape();end=V(-60,150,-60);start=V(-60,0,-60)
boundary=Part.Wire([e,Part.makeLine(e.Vertexes[-1].Point,end),Part.makeLine(end,start),Part.makeLine(start,e.Vertexes[0].Point)])
rear_mask=Part.Face(boundary).extrude(V(120,0,0))
topmargin=limit.copy();topmargin.translate(V(0,-4,0));rear_mask=rear_mask.common(topmargin)
rear=skin.common(rear_mask);front=skin.cut(rear_mask)
add('FRONT_SHELL',front,(.90,.89,.86),g,'ID shell construction; 1.6 mm profile inset is not minimum-wall certification')
add('REAR_GRIP',rear,(.48,.49,.48),g,'R2 flowing rear-panel boundary from shoulder to waist; surfacing proposal aligned to selected art')
# Original source CAD is never scaled, reflected, or geometrically modified.
source=Part.read(str(P/'inputs/pcb.step'))
for i,s in enumerate(source.Solids):
 q=s.copy();q.translate(V(-12,8,-2.5));add('PCB_SOURCE_%03d'%i,q,(.05,.40,.27) if i==0 else (.25,.28,.29),refs,'SOURCE CAD solid %d; rigid translation only'%i)
# Supplied nominal external envelopes, no lead/stroke/connector claims.
def place(n,file,rot,pos,color):
 s=Part.read(str(P/'inputs'/file));s.rotate(V(0,0,0),V(1,0,0),rot);b=s.BoundBox;s.translate(V(pos[0]-b.XMin,pos[1]-b.YMin,pos[2]-b.ZMin));return add(n,s,color,per,'CONCEPT placement of supplied nominal envelope; measured real part required')
for n,x,y,rot,z in [('SW_L',-13,111,0,11),('SW_R',7,111,0,11),('SW_VOICE',-1,83,180,-14),('SW_DRAW',-5,66,180,-14)]:place(n,'switch.step',rot,[x,y,z],(.24,.24,.24))
place('SPEAKER_1510','speaker.step',0,[-7.5,20,7],(.40,.43,.46))
place('MOTOR_LD0832','motor.step',0,[-4,43,7],(.52,.52,.56))
add('BATTERY_UNCONFIRMED',box(-10,20,-10.3,20,40,6),(.60,.50,.28),per,'UNCONFIRMED 20x40x6 nominal battery only; supplier pack/PCM/leads/swelling pending')
# I/O and optical working volumes are separate concepts, no unsupported LED electronics.
zones=group('MD_INTERFACE_ZONES')
add('USB_ACCESS_RESERVE',box(-7,0,-8,14,16,8),(.2,.5,.8),zones,'USB access/plug working volume, NOT exact opening; source assembly has no reliable USB mating model')
add('SPEAKER_FRONT_CHAMBER',box(-9,18,11,18,14,2),(.65,.45,.3),zones,'Acoustic cavity reserve; grille on lower front/heel pending acoustic MD')
add('ANTENNA_REVIEW_ZONE',box(-13,82,1,26,30,7),(.8,.3,.25),zones,'Review-only antenna region around module overhang; NOT certified RF keepout')
d.recompute()
for o in d.Objects:
 if hasattr(o,'Shape') and not o.Shape.isNull():assert o.Shape.isValid(),o.Name
d.saveAs(str(P/'ThumbArc_ID_MD_R2.FCStd'))
idobs=[d.getObject(m['name']) for m in meta if m['group']=='ID_PROPOSED']
Import.export(idobs,str(P/'ThumbArc_ID_surfaces.step'))
Import.export([d.getObject(m['name']) for m in meta if m['group'] in ['ID_PROPOSED','SOURCE_PCB','PERIPHERAL_PROPOSALS']],str(P/'ThumbArc_ID_with_PCB_peripherals.step'))
parts=P/'parts';parts.mkdir(exist_ok=True)
for o in idobs:Part.export([o],str(parts/(o.Name+'.step')))
mesh=[]
for m in meta:
 o=d.getObject(m['name']);v,t=o.Shape.tessellate(.3 if m['group']=='ID_PROPOSED' else .5)
 mesh.append(dict(m,vertices=[[p.x,p.y,p.z] for p in v],triangles=t))
(P/'mesh.json').write_text(json.dumps(mesh,separators=(',',':')))
(P/'metadata.json').write_text(json.dumps(meta,indent=2))
print('MODEL_SAVED',len(meta),outer.BoundBox,flush=True)
# Independent reopen and exact pair intersection checks.
idnames=[o.Name for o in idobs]
A.closeDocument(d.Name);d=A.openDocument(str(P/'ThumbArc_ID_MD_R2.FCStd'))
shell=Part.makeCompound([d.getObject(n).Shape for n in ['FRONT_SHELL','REAR_GRIP']])
report={'native_reopened':True,'units':'mm','source_solid_count':len(source.Solids),'id_parts':{},'packaging':[]}
for name in idnames:
 q=d.getObject(name).Shape;b=q.BoundBox;report['id_parts'][name]={'valid':q.isValid(),'solids':len(q.Solids),'volume':q.Volume,'bbox':[b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]}
pcbs=[d.getObject('PCB_SOURCE_%03d'%i).Shape for i in range(len(source.Solids))]
def overlap(a,b):
 ba,bb=a.BoundBox,b.BoundBox
 if ba.XMax<=bb.XMin or bb.XMax<=ba.XMin or ba.YMax<=bb.YMin or bb.YMax<=ba.YMin or ba.ZMax<=bb.ZMin or bb.ZMax<=ba.ZMin:return 0.0
 return a.common(b).Volume
for m in meta:
 if m['group'] in ['PERIPHERAL_PROPOSALS']:
  q=d.getObject(m['name']).Shape
  report['packaging'].append({'name':m['name'],'shell_overlap_mm3':overlap(q,shell),'pcb_overlap_mm3':sum(overlap(q,s) for s in pcbs)})
  print('checked',m['name'],report['packaging'][-1],flush=True)
bounds=Part.makeCompound(pcbs).BoundBox
report['pcb_shell_check_method']='conservative source bounding box vs actual shell; zero guarantees source has no shell intersection'
report['pcb_shell_overlap_mm3']=overlap(box(bounds.XMin,bounds.YMin,bounds.ZMin,bounds.XLength,bounds.YLength,bounds.ZLength),shell)
print('PCB BOUNDS CHECK',report['pcb_shell_overlap_mm3'],flush=True)
ps=[d.getObject(m['name']) for m in meta if m['group']=='PERIPHERAL_PROPOSALS']
report['peripheral_pairs']=[{'a':a.Name,'b':b.Name,'overlap_mm3':a.Shape.common(b.Shape).Volume} for i,a in enumerate(ps) for b in ps[i+1:]]
step=Part.read(str(P/'ThumbArc_ID_surfaces.step'));report['step_valid']=step.isValid();report['step_solids']=len(step.Solids)
report['scope']='Nominal static geometry only. No release of ergonomic, wall, draft, fasteners, stroke, RF, acoustic, wiring or battery.'
(P/'geometry-check.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2),flush=True)
