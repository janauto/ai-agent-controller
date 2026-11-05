"""Rebuild ID07 MD concept BReps. Run with FreeCAD's bundled Python.
Keep this script, parameters.json and inputs/ together. Millimetres.
This is a loft/boolean concept source, not a production feature history.
"""
from pathlib import Path
import sys, json, math, hashlib
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as A, Part, Import

P=Path(__file__).resolve().parent
D=json.loads((P/'parameters.json').read_text())
src=json.loads((P/'inputs/source-rings.json').read_text())
V=A.Vector
doc=A.newDocument('ID07_MD_HANDOFF')
groups={k:doc.addObject('App::DocumentObjectGroup',k) for k in
        ['A_ID_PARTS','B_FIXED_PCB_REFERENCE','C_INTERFACE_DATUMS','Z_SOURCE_SECTIONS']}
objects=[]; metadata={}

def wire(points):
    c=Part.BSplineCurve()
    c.interpolate(Points=[V(*p) for p in points],PeriodicFlag=True)
    return Part.Wire(c.toShape())

def add(name,shape,label,group,color,note):
    assert shape.isValid() and len(shape.Solids)>0, (name,'invalid shape')
    ob=doc.addObject('Part::Feature',name);ob.Label=label;ob.Shape=shape
    ob.addProperty('App::PropertyString','Status');ob.Status=D['status']
    ob.addProperty('App::PropertyString','DesignNote');ob.DesignNote=note
    ob.addProperty('App::PropertyColor','PreviewColor');ob.PreviewColor=color
    groups[group].addObject(ob);objects.append(ob)
    metadata[name]={'color':color,'group':group,'label':label,'note':note}
    return ob

def polygon(points):
    return Part.Face(Part.makePolygon([V(*p) for p in points]+[V(*points[0])]))

def rounded_mask_yz(y,z,h,w,r,x0=-45,depth=40):
    # Exact tangent line/arc rounded rectangle on the YZ plane.
    p=[(-h/2+r,-w/2),(h/2-r,-w/2),(h/2,-w/2+r),(h/2,w/2-r),
       (h/2-r,w/2),(-h/2+r,w/2),(-h/2,w/2-r),(-h/2,-w/2+r)]
    def v(q):return V(x0,y+q[0],z+q[1])
    edges=[]
    mids=[(h/2-r+r/math.sqrt(2),-w/2+r-r/math.sqrt(2)),
          (h/2-r+r/math.sqrt(2),w/2-r+r/math.sqrt(2)),
          (-h/2+r-r/math.sqrt(2),w/2-r+r/math.sqrt(2)),
          (-h/2+r-r/math.sqrt(2),-w/2+r-r/math.sqrt(2))]
    for i in range(4):
        edges.append(Part.makeLine(v(p[2*i]),v(p[2*i+1])))
        edges.append(Part.Arc(v(p[2*i+1]),v(mids[i]),v(p[(2*i+2)%8])).toShape())
    return Part.Face(Part.Wire(edges)).extrude(V(depth,0,0))

def scaled(shape,sx=1,sy=1,sz=1):
    m=A.Matrix();m.A11=sx;m.A22=sy;m.A33=sz
    return shape.transformGeometry(m)

def stats(s):
    b=s.BoundBox
    return {'valid':s.isValid(),'solids':len(s.Solids),'volume_mm3':s.Volume,
            'bbox_mm':[b.XMin,b.XMax,b.YMin,b.YMax,b.ZMin,b.ZMax],
            'size_mm':[b.XLength,b.YLength,b.ZLength]}

# Source sections remain separately editable in a real Part::Loft.
sections=[];inner_sections=[]
for i,(y,ring) in enumerate(zip(src['ys'],src['rings'])):
    oldrx=max(abs(p[0]) for p in ring)
    oldmin=min(p[2] for p in ring);oldmax=max(p[2] for p in ring)
    oldcz=(oldmin+oldmax)/2;oldrz=(oldmax-oldmin)/2
    key=str(y)
    if key in D['shoulder_sections']:
        rx,front,rear=D['shoulder_sections'][key];cz=(front-rear)/2;rz=(front+rear)/2
    else:
        rx=oldrx;cz=oldcz;rz=oldrz
    # Digitally screened waist change: preserve rear support and the frozen board.
    def linear_weight(y):
        anchors=[(0,0),(32,0),(48,1),(74,1),(86,0),(120,0)]
        for (a,wa),(b,wb) in zip(anchors,anchors[1:]):
            if a<=y<=b:return wa+(wb-wa)*(y-a)/(b-a)
        return 0
    w=linear_weight(y);drx,dfront=D.get('waist_reduction_rx_front_mm',[0,0])
    rx-=drx*w;front=cz+rz-dfront*w;rear=cz-rz;cz=(front+rear)/2;rz=(front-rear)/2
    weight=max(0,min(1,(y-82)/(109.8-82)));weight=weight*weight*(3-2*weight)
    pts=[]
    for x,yy,z in ring:
        xx=x*rx/oldrx;zz=cz+(z-oldcz)*rz/oldrz
        oldtilt=.2*max(0,min(1,(y-92)/(103.7-92)))
        yn=yy+oldtilt*(z-zz)+D['thumb_ramp_x_slope']*xx*weight
        pts.append([xx,yn,zz])
    ob=doc.addObject('Part::Feature','Section_%02d'%i);ob.Label='外形截面 Y=%g mm'%y
    ob.Shape=wire(pts);groups['Z_SOURCE_SECTIONS'].addObject(ob);sections.append(ob)
    # Limit the reused cavity to a new inset loft after narrowing the waist.
    # 1.3 mm X/Z inset is a construction budget, not a minimum-wall certificate.
    ipts=[[x*(rx-1.3)/rx,yy,cz+(z-cz)*(rz-1.3)/rz] for x,yy,z in pts]
    io=doc.addObject('Part::Feature','InnerSection_%02d'%i);io.Shape=wire(ipts)
    groups['Z_SOURCE_SECTIONS'].addObject(io);inner_sections.append(io)
loft=doc.addObject('Part::Loft','Outer_Loft');loft.Label='ID07 连续圆肩外形基体'
loft.Sections=sections;loft.Solid=True;loft.Ruled=False;loft.Closed=False
groups['Z_SOURCE_SECTIONS'].addObject(loft);doc.recompute()
outer=loft.Shape
print('outer',stats(outer),flush=True)
assert outer.isValid() and len(outer.Solids)==1
inner_loft=doc.addObject('Part::Loft','Inset_Loft');inner_loft.Sections=inner_sections
inner_loft.Solid=True;inner_loft.Ruled=False;groups['Z_SOURCE_SECTIONS'].addObject(inner_loft)
doc.recompute();assert inner_loft.Shape.isValid()

# Reuse the old cavity only as a packaging basis, then clip the roof below the new ramp.
oldcavity=Part.read(str(P/'inputs/inner-cavity.brep'))
roof=D['cavity_roof_plane_y']
limit=polygon([[x,roof-.2*z+D['thumb_ramp_x_slope']*x,z]
               for x,z in [(-70,-70),(70,-70),(70,70),(-70,70)]]).extrude(V(0,-200,0))
cavity=oldcavity.common(limit).common(inner_loft.Shape)
case=outer.cut(cavity)
print('cavity and shell',stats(cavity),stats(case),flush=True)

# Frozen main PCB from final CAM, not a scaled old assembly or populated-board claim.
b=D['pcb'];xf=b['dxf_to_assembly'];ox=xf['x_offset'];oy=xf['y_offset'];z0=xf['bottom_z']
pcb=polygon([[x+ox,y+oy,z0] for x,y in b['outline_dxf_xy']]).extrude(V(0,0,b['thickness']))
for x,y in b['mounting_holes']:
    pcb=pcb.cut(Part.makeCylinder(b['mounting_diameter']/2,3,V(x+ox,y+oy,z0-.5)))
for x,y,dia in b['other_npth']:
    pcb=pcb.cut(Part.makeCylinder(dia/2,3,V(x+ox,y+oy,z0-.5)))
pcb_ob=add('PCB_FIXED',pcb,'固定主板板框 24×94.5×1.2 / 不改板',
           'B_FIXED_PCB_REFERENCE',(.06,.43,.31),
           'Exact final E20C outline/mounting/NPTH reference. No copper or populated ECAD model.')
pcb_ob.addProperty('App::PropertyBool','FrozenReference');pcb_ob.FrozenReference=True

# R4 finger return pads on the +X/front corner; frozen PCB is never reflected.
sx=D['side_key_outward_scale_x']
# Cap skin must retain Z thickness when the contact wraps toward the front crown.
# X-only scaling pinches to zero thickness at X=0, producing an invalid solid.
outerx=scaled(outer,sx=sx,sz=1.06);innerx=scaled(outer,sx=.965,sz=.96)
for k in D['side_keys']:
    name=k['name'];y=k['height'];z=k.get('z',0);h,w=D['side_key_contact_yz']
    xstart=0 if k.get('side',-1)>0 else -45
    mask=rounded_mask_yz(y,z,h,w,3,x0=xstart)
    cap=mask.common(outerx).cut(innerx)
    aperture=rounded_mask_yz(y,z,h+.65,w+.65,3.3,x0=xstart)
    if name=='S':
        bezel_mask=rounded_mask_yz(y,z,h+1.1,w+1.1,3.5,x0=xstart).cut(
                   rounded_mask_yz(y,z,h+.15,w+.15,3.05,x0=xstart))
        bezel=bezel_mask.common(outerx).cut(innerx)
        add('SIDE_S_TRIM',bezel,'S键金色识别边 / 概念',
            'A_ID_PARTS',(.72,.52,.23),'Concept bezel; attachment to moving cap is MD work.')
        aperture=rounded_mask_yz(y,z,h+1.7,w+1.7,3.8,x0=xstart)
    case=case.cut(aperture)
    add('SIDE_'+name,cap,name+'侧键帽 / '+('中指' if name=='V' else '无名指'),
        'A_ID_PARTS',(.19,.22,.22),'Proposed contact height %g mm. Actuator/guide/overtravel NOT designed.'%y)

# Two top caps retain source XY-in-plan contours; new deck has a gentle lateral thumb ramp.
keydata=json.loads((P/'inputs/key-contours.json').read_text())
normal=V(-D['thumb_ramp_x_slope'],1,.2);normal.normalize()
for name in ['left','right']:
    pts=[[p[0],109.45-.2*p[2]+D['thumb_ramp_x_slope']*p[0],p[2]]
         for p in keydata[name]['contour']]
    face=Part.Face(wire(pts));cap=face.extrude(normal*1.25)
    hole_start=face.copy();hole_start.translate(normal*2)
    hole=hole_start.extrude(normal*(-12))
    case=case.cut(hole)
    add('TOP_'+name.upper(),cap,('L' if name=='left' else 'R')+'顶键帽 / 概念',
        'A_ID_PARTS',(.20,.23,.23),'Source plan contour; new lateral tilt. Switch linkage/clearance pending MD.')

# Only bottom USB aperture. This is a shell opening study, not plug-clearance approval.
case=case.cut(Part.makeBox(10.0,6.0,3.6,V(-5,-1,-11.25)))
case=case.removeSplitter()
shell_ob=add('ID_SHELL',case,'ID07 壳坯 / 未分壳与未设计筋柱',
             'A_ID_PARTS',(.74,.73,.68),'Hollow concept envelope. Not a moulding/FDM-ready housing.')

# Broad rear pad, outside the shell, not a replacement structural back cover.
ellipse=wire([[14*math.cos(t),45+32*math.sin(t),-42]
              for t in [i*2*math.pi/48 for i in range(48)]])
padmask=Part.Face(ellipse).extrude(V(0,0,35))
pad=padmask.common(scaled(outer,sz=1.035)).cut(outer)
add('PALM_PAD',pad,'掌垫外观 / 材料与固定待MD','A_ID_PARTS',(.16,.20,.20),
    'Concept external pad. No adhesive, parting or overmould tooling defined.')

# Strap concept: two lower anchors, clear of the new thumb shoulder and opposite the keys.
straprings=[]
for x,y,z in [(-20,14,-10),(-25,25,-9),(-27,42,-8),(-23,56,-8),(-18,65,-8)]:
    straprings.append(wire([[x+.75*math.cos(t),y,z+4.2*math.sin(t)]
                           for t in [i*2*math.pi/24 for i in range(24)]]))
strap=Part.makeLoft(straprings,True,False,False,3)
add('HAND_STRAP',strap,'掌带包络 / 非织物细节模型','A_ID_PARTS',(.26,.29,.29),
    'Soft strap visual envelope only; mounting/pull strength pending MD.')
for name,(x,y,z) in [('LOWER',(-19.5,14,-10)),('UPPER',(-16.5,65,-8))]:
    anchor=Part.makeCylinder(3.8,2.4,V(x,y,z),V(-1,0,0))
    add('STRAP_'+name,anchor,'掌带'+name+'锚点 / 非金属候选','A_ID_PARTS',(.21,.24,.24),
        'Proposed plastic anchor location; attachment and skin gap pending MD.')

# Visual LED patch on front shoulder.
ledmask=Part.makeBox(8,1.2,30,V(-4,101,5))
led=ledmask.common(scaled(outer,sz=1.015)).cut(outer)
add('STATUS_LIGHT',led,'前侧状态灯窗 / 概念','A_ID_PARTS',(.15,.77,.84),
    'Light-pipe/PCB LED alignment not verified.')

# Datums are separate reference objects, never hidden extra functional controls.
usb=V(b['usb_reference_dxf_xy'][0]+ox,b['usb_reference_dxf_xy'][1]+oy,z0-.2)
add('USB_DATUM',Part.makeSphere(.45,usb),'J1参考点 / 固定接口基准',
    'C_INTERFACE_DATUMS',(.15,.45,.85),'CPL reference point, NOT connector mechanical centre or socket envelope.')
for i,(x,y) in enumerate(b['mounting_holes'],1):
    add('MOUNT_DATUM_%d'%i,Part.makeCylinder(.35,3,V(x+ox,y+oy,z0)),
        '安装孔%d轴 / 只读基准'%i,'C_INTERFACE_DATUMS',(.15,.45,.85),
        'Reference axis only. Excluded from appearance STEP.')

doc.recompute()
idobs=[o for o in objects if metadata[o.Name]['group']=='A_ID_PARTS']
fixedobs=[o for o in objects if metadata[o.Name]['group']=='B_FIXED_PCB_REFERENCE']
for o in objects:
    assert o.Shape.isValid() and len(o.Shape.Solids)>=1,(o.Name,'invalid final')

# An explicit common plane is provided for MD datum alignment, separately from solids.
plane_face=polygon([[x,109.45-.2*z+D['thumb_ramp_x_slope']*x,z]
                    for x,z in [(-25,-23),(25,-23),(25,23),(-25,23)]])
plane=doc.addObject('Part::Feature','LR_COMMON_PLANE');plane.Label='L/R共同基准面 / 向右手拇指侧%g度'%D['thumb_side_tilt_deg']
plane.Shape=plane_face;groups['C_INTERFACE_DATUMS'].addObject(plane)
plane.addProperty('App::PropertyAngle','ThumbSideTilt');plane.ThumbSideTilt=D['thumb_side_tilt_deg']
plane.addProperty('App::PropertyString','PlaneEquation');plane.PlaneEquation='Y=109.45-0.2Z%+.12gX mm'%D['thumb_ramp_x_slope']
plane.addProperty('App::PropertyString','DirectionNote');plane.DirectionNote=D['tilt_direction']
doc.recompute()
doc.saveAs(str(P/'ID07_MD源文件.FCStd'))
Import.export(idobs,str(P/'ID07_外观分件.step'))
Import.export(idobs+fixedobs,str(P/'ID07_MD布局参考_含固定PCB.step'))
Import.export(fixedobs,str(P/'PCB_FIXED_24x94p5x1p2.step'))
Import.export([plane],str(P/('LR_共同基准面_%gdeg.step'%D['thumb_side_tilt_deg'])))
for o in idobs:
    Import.export([o],str(P/(o.Name+'.step')))

meshes=[]
for o in idobs+fixedobs:
    verts,tris=o.Shape.tessellate(.18)
    meshes.append({'name':o.Name,'label':o.Label,**metadata[o.Name],
                   'vertices':[[p.x,p.y,p.z] for p in verts],'triangles':tris})
(P/'mesh-preview.json').write_text(json.dumps(meshes,separators=(',',':')))
report={'FreeCAD':A.Version(),'revision':D['revision'],'units':'mm',
        'objects':{o.Name:stats(o.Shape) for o in objects},'outer':stats(outer),
        'pcb_outside_outer_mm3':pcb.cut(outer).Volume,
        'pcb_shell_intersection_mm3':pcb.common(case).Volume,
        'side_key_pcb_intersection_mm3':{o.Name:o.Shape.common(pcb).Volume for o in idobs if o.Name.startswith('SIDE_')},
        'scope':'bare board and ID concept geometry only; populated board and MD mechanisms not validated',
        'source_note':'Profiles/cavity derived from PCB-R2; board outline and NPTH from final E20C CAM.'}
(P/'build-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
(P/'object-metadata.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2))
print('DONE',len(objects),report['pcb_shell_intersection_mm3'],flush=True)
