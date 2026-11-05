"""PACK V0.3 parameterized CSG study. FreeCAD native source + STEP + printable meshes.
Geometry created here is PROPOSED DVT. Electrical component solids are envelopes.
"""
from pathlib import Path
import sys,json,math,itertools,time
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as A,Part,Mesh,MeshPart
P=Path(__file__).resolve().parent;D=json.loads((P/'layout-v03.json').read_text());bs=D['boards'];cs=D['components'];refs={p['ref']:p for p in cs};V=A.Vector
out=P/'print';out.mkdir(exist_ok=True);step=P/'step';step.mkdir(exist_ok=True)
outer=Part.read(str(P/'outer-reference.brep'));cavity=Part.read(str(P/'inner-cavity.brep'));shell=Part.read(str(P/'shell-blank.brep'));doc=A.newDocument('PACK_V03_PCB_R1')
objs={};meta={}
def box(w,h,t,x,y,z):return Part.makeBox(w,h,t,V(x,y,z))
def union(ss):
 s=ss[0]
 for other in ss[1:]:s=s.fuse(other)
 return s.removeSplitter()
def placed(o,expand=0):
 w,h,t=o.get('body_mm',o.get('size'));s=box(w+2*expand,h+2*expand,t+2*expand,-w/2-expand,-h/2-expand,-t/2-expand);return xf(s,o)
def xf(s,o):
 T=o['matrix'];c=o['center'];m=A.Matrix(T[0][0],T[0][1],T[0][2],c[0],T[1][0],T[1][1],T[1][2],c[1],T[2][0],T[2][1],T[2][2],c[2],0,0,0,1);s=s.copy();s.transformShape(m);return s

def add(name,shape,label,group,color,printable=False,note='',material='PETG / PLA trial',explode=None):
 obj=doc.addObject('Part::Feature',name);obj.Label=label;obj.Shape=shape
 for key,val in [('Status','PROPOSED DVT'),('MaterialNote',material),('DesignNote',note),('GroupName',group)]:obj.addProperty('App::PropertyString',key);setattr(obj,key,val)
 objs[name]=obj;meta[name]={'id':name,'label':label,'group':group,'color':color,'printable':printable,'status':'PROPOSED DVT','material':material,'note':note,'explode':explode or [0,0,0]};return shape

def cylinder_between(a,b,r):
 a,b=V(*a),V(*b);v=b-a;return Part.makeCylinder(r,v.Length,a,v.normalize())
def pathrod(points,r):return union([cylinder_between(a,b,r) for a,b in zip(points,points[1:])]+[Part.makeSphere(r,V(*p)) for p in points[1:-1]])
def rectpoly(points,z,t):return Part.Face(Part.makePolygon([V(x,y,z)for x,y in points]+[V(*points[0],z)])).extrude(V(0,0,t))
# Motherboard and its actual mounting holes.
poly=bs['MAIN']['outline_xy_global'];pcb=rectpoly(poly,-7.4,1.2)
for h in D['mounting_holes']:pcb=pcb.cut(Part.makeCylinder(h['diameter']/2,3,V(*h['center'],-8)))
# Microphone port offset along package long axis +0.71 mm (Rev C pin layout).
mic_port=[-7.29,71];pcb=pcb.cut(Part.makeCylinder(.4,3,V(*mic_port,-8)))
add('MAIN_PCB',pcb,'主板 24×94.5×1.2 / 3×Ø2.2','pcb','#16866e',True,'此STL仅塑料试装板，不能代替电气PCB；坐标以DXF为准','FR4 target / printed dummy',[0,0,12])
for k,b in bs.items():
 if k!='MAIN':add(k,placed(b),k+' 按键板','pcb','#278b72',True,'打印件用于板厚与位置试装；实际封装焊盘需EDA确认','FR4 target / printed dummy',[0,8,22])
for p in cs:
 shape=placed(p)
 if p['ref']=='U1':
  shape=union([box(18,25.5,.8,p['center'][0]-9,p['center'][1]-12.75,-6.2),box(18,19.5,2.3,p['center'][0]-9,p['center'][1]-12.75,-5.4)])
 add(p['ref'],shape,p['ref']+' '+p['mpn'],'electronics','#aababe' if p['ref']=='U1' else '#e7a64e' if p['ref'].startswith('SW') else '#31464b',False,'简化封装实体；U1区分PCB天线和屏蔽罩','Electronic envelope',[0,0,13]if p['board']=='MAIN'else[0,8,23])
for p in D['unselected_load_envelopes']:add(p['ref'],placed(p),p['ref']+' 待选型占位','loads',p['color'],False,'非最终采购件，必须用实物规格复核','Unselected load envelope',[0,0,30]if p['ref']!='SPK'else[0,0,-20])
# Frame: full-length side rails and three support stations, carrier integral with rear housing.
railL=box(1.3,64,1.5,-12,14,-9.2).cut(box(4,8,5,-13,67,-12))
railR=box(1.3,64,1.5,10.7,14,-9.2)
frame=union([railL,railR]+[box(24,2.4,1.5,-12,y-1.2,-9.2)for y in [17,47,75.0]])
for h in D['mounting_holes']:
 x,y=h['center'];post=Part.makeCylinder(2.6,16,V(x,y,-23));post=post.common(outer);frame=frame.fuse(post).cut(Part.makeCylinder(.8,17,V(x,y,-21.5)))
# Leave 0.3mm under PCB for silicone/fibre pads, not hard PCB preload.
frame=frame.cut(box(28,90,10,-14,10,-7.7)).removeSplitter()
# Bottom USB saddle is a removable part supported by rear housing at three landing patches.
saddle=union([box(14,10,1.6,-7,1.5,-12.7),box(1.8,9,3.5,-6.7,2,-11.1),box(1.8,9,3.5,4.9,2,-11.1),box(13.4,1.2,3.5,-6.7,10.2,-11.1),box(13.4,.8,3.5,-6.7,1.7,-11.1)])
saddle=saddle.cut(box(8.7,2,2.95,-4.35,1,-10.925))
for x in [-7,7]:
 ear=box(3,8,1.6,x-1.5,10,-12.7);saddle=saddle.fuse(ear).cut(Part.makeCylinder(1.15,3,V(x,17,-13)))
add('USB_SADDLE',saddle.removeSplitter(),'USB承力座 / 侧夹与前后止挡','reference','#d9953e',False,'与后壳一体；侧面约0.43mm、底部约0.20mm间隙，软垫厚度需按实际插座调整。5–20N插拔及侧载实测未执行',explode=[0,-12,-16])
print('Frame',frame.isValid(),len(frame.Solids),flush=True)
# Split acoustic guide, 1.8mm bore, gasket interface at PCB bottom.
guide=box(11.5,6,4,-17,68,-11.8)
guide=guide.cut(Part.makeCylinder(.9,11,V(-18,71,-9.8),V(1,0,0))).cut(Part.makeCylinder(.6,4,V(*mic_port,-10.2),V(0,0,1)))
guide=guide.common(outer)
add('MIC_DUCT_LOWER',guide.common(box(30,10,10,-25,66,-19.8)),'麦克风声道下盖 / 开槽面朝上打印','acoustic','#559bb2',True,'胶合或密封胶闭合；禁止胶进入声道。孔径1.8仅声学手板候选',explode=[-20,0,-10])
add('MIC_DUCT_UPPER',guide.common(box(30,10,2,-25,66,-9.8)),'麦克风声道上盖 / PCB端接口','acoustic','#76afbd',True,'与PCB间使用0.4mm压缩后密封垫，不用硬塑料代替密封材料',explode=[-20,0,0])
gasket=box(4,4,.4,mic_port[0]-2,69,-7.8).cut(Part.makeCylinder(.6,1,V(*mic_port,-8)))
add('MIC_GASKET',gasket,'MIC密封垫 0.4mm压缩厚度','acoustic','#333333',False,'硅胶/闭孔泡棉单独采购；打印STL不能提供可靠气密性','Silicone / closed-cell foam',[0,0,3])
# Battery cradle: the battery carries no PCB or USB loads.
tray=union([box(23.4,43.2,1.2,-11.7,7.4,-3.8),box(1.2,43.2,6.4,-11.7,7.4,-2.6),box(1.2,43.2,6.4,10.5,7.4,-2.6),box(23.4,1.2,6.4,-11.7,7.4,-2.6),box(23.4,1.2,6.4,-11.7,49.4,-2.6)])
# Hand-assembly tongue feet dock to housing side bridges, load never clamps cell.
for y in [16,46]:
 for x in [-14.2,11.7]:tray=tray.fuse(box(2.5,3,1.2,x,y,-3.8))
add('BAT_TRAY',tray.cut(box(2.6,2,3,-1.3,49,0)).removeSplitter(),'电池独立托架 / 0.5mm侧向试装间隙','structure','#a5b1aa',True,'仅适配20×40×6占位；实际电池/引线/膨胀未冻结，背面使用0.6mm缓冲垫',explode=[0,0,28])
# Board holders are attached to front shell. Open-top cups accept boards from their normals.
holders=[]
for k in ['KEY_L','KEY_R','KEY_V','KEY_S']:
 b=bs[k];w,h,t=b['size'];base=box(w+2.4,h+2.4,1.2,-w/2-1.2,-h/2-1.2,-1.8)
 wall=box(w+2.4,h+2.4,1.8,-w/2-1.2,-h/2-1.2,-.6).cut(box(w+.5,h+.5,2.2,-w/2-.25,-h/2-.25,-.7))
 sh=xf(base.fuse(wall),b);holders.append(sh);add(k+'_HOLDER',sh,k+' 板托 / 待压条固定','reference','#b6a57e',False,'局部杯形板托，0.25mm单侧装配间隙；前盖含固定基座，装配用胶/压条试验',explode=[0,4,20])
# Top key contours follow original ID positions and orientation.
keydata=json.loads((P/'key-contours.json').read_text());arms=[];keyholes=[]
for key,ref,k,x in [('left','SW1','KEY_L',-6.5),('right','SW2','KEY_R',6.5)]:
 kd=keydata[key];n=V(*kd['normal']);c=Part.BSplineCurve();c.interpolate(Points=[V(*v) for v in kd['contour']],PeriodicFlag=True);face=Part.Face(Part.Wire(c.toShape()));cap=face.extrude(n*2);cap.translate(n*(-.9))
 keyhole=face.extrude(n*(-7));keyholes.append(keyhole)
 x0,z0=kd['center'][0],kd['center'][2]
 # Ribbed offset beam, upper face follows top roof at 2.08mm depth. Narrow end pad contacts switch.
 corners=[V(x0-3,107.72-.2*z0,z0),V(x0+3,107.72-.2*z0,z0),V(x+3,107.72-.2*14,14),V(x-3,107.72-.2*14,14)]
 beam=Part.Face(Part.makePolygon(corners+[corners[0]])).extrude(V(0,-4,0))
 # Remove deep rib directly above switch body; retain 0.93mm cap and dedicated press pad.
 sw=objs[ref].Shape;beam=beam.cut(placed(refs[ref],.28),1e-5).cut(placed(bs[k],.3),1e-5)
 pad=xf(box(3,3,.8,-1.5,-1.5,2.0),bs[k]);beam=beam.fuse(pad)
 stalk=cylinder_between([x0,107.0-.2*z0,z0],[x0,kd['center'][1]-.5,z0],1.5)
 arm=cap.fuse(beam).fuse(stalk).removeSplitter();arms.append(arm);add('KEY_'+key.upper()+'_LINK',arm,('L'if key=='left'else'R')+'键帽与加筋偏置传力件','keys','#d5ac58',True,'键帽外部位置/方向沿用ID；传力与行程仅几何提案，FDM弹性、间隙和手感必须试验，不能据此冻结开关过行程',explode=[-8 if key=='left'else 8,22,12])
# Voice and draw caps are measured local proposals, not source surface-perfect reproductions.
for k,ref,center,wh in [('KEY_V','SW3',[0,90,14.0],[21,14]),('KEY_S','SW4',[0,40,14.6],[8,20])]:
 ori=bs[k].copy();ori['center']=center
 if k=='KEY_V':norm=math.hypot(.826753,.562565);co=.826753/norm;si=.562565/norm;ori['matrix']=[[1,0,0],[0,co,-si],[0,si,co]]
 cap=xf(box(wh[0],wh[1],1.2,-wh[0]/2,-wh[1]/2,-.6),ori);add(k+'_CAP',cap,k+' 试装键帽','keys','#c0c5bb',True,'简化平面键帽，外观细节待手板；声音键移位后需要传力件验证',explode=[0,0,36]);keyholes.append(xf(box(wh[0]-.5,wh[1]-.5,12,-wh[0]/2+.25,-wh[1]/2+.25,-10),ori))
# Voice lever keeps long arm outboard of PCB; its assembly is trial only.
voicepath=[[5.6,70,2.4],[5.6,82,3.0],[5.6,88.8,11.5],[0,90,12.8]]
vl=pathrod(voicepath,1.1).fuse(pathrod([[5.6,77.8,3],[5.6,77.8,6.0],[0,77.8,6.0]],.55));vl=vl.fuse(Part.makeCylinder(2.1,3,V(4.1,70,2.4),V(1,0,0))).cut(Part.makeCylinder(1.15,4,V(3.6,70,2.4),V(1,0,0)))
objs['KEY_V_CAP'].Shape=objs['KEY_V_CAP'].Shape.fuse(vl,1e-5);meta['KEY_V_CAP']['label']='语音键帽与摆臂 / 试装件';
add('VOICE_LEVER',vl.removeSplitter(),'语音键传力摆臂 / 试验件','reference','#db9f45',False,'约0.6mm键帽行程的运动提案，需配非金属Ø2轴与导向；未做开关力/行程闭环',explode=[10,0,28]);arms.append(vl)
# Draw key has an actual pusher down to the selected switch envelope.
st=objs['SW4'].Shape.BoundBox.ZMax+.15
objs['KEY_S_CAP'].Shape=objs['KEY_S_CAP'].Shape.fuse(box(3,3,14.2-st,-1.5,38.5,st),1e-5)
pin=Part.makeCylinder(1,7,V(2,70,2.4),V(1,0,0)).fuse(Part.makeCylinder(1.8,.8,V(1.2,70,2.4),V(1,0,0)))
add('VOICE_PIVOT_PIN',pin,'语音键非金属转轴 Ø2','keys','#cfb374',True,'试装后修孔；可用直径2mm尼龙棒替代，不能换金属而跳过RF检查',explode=[-12,0,22])
# Case ports and assembly split. Includes generous test apertures for source top cap stems.
case=shell
for idx,h in enumerate(keyholes):
 print('keyhole',idx,h.isValid(),h.Volume,flush=True);case=case.cut(h,1e-5);print('case',case.isNull(),case.isValid() if not case.isNull()else None,flush=True)
case=case.cut(box(14,1.3,8,-7,-.1,-13.45),1e-5);print('usbOuter',case.isNull(),flush=True)
case=case.cut(box(10.0,5,3.6,-5,-.1,-11.25),1e-5);print('usbInner',case.isNull(),flush=True)
case=case.cut(Part.makeCylinder(1.1,12,V(-22,71,-9.8),V(1,0,0)),1e-5);print('micHole',case.isNull(),flush=True)
# Local relief around board cups and moving ribs. These are explicitly new manufacturing geometry.
for k in ['KEY_L','KEY_R','KEY_V','KEY_S']:
 case=case.cut(placed(bs[k],.3),1e-5);print('boardPocket',k,case.isNull(),flush=True)
for ref in ['SW1','SW2','SW3','SW4']:case=case.cut(placed(refs[ref],.3))
# Rear includes long-board support and battery tray feet. Front remains removable.
rear=case.common(box(100,150,50,-50,-10,-50));front=case.common(box(100,150,50,-50,-10,0))
rear=rear.fuse(frame).fuse(saddle).cut(box(11.9,6.4,4.4,-17.2,67.8,-12),1e-5)
for y in [16,46]:
 for x in [-14.2,12.4]:rear=rear.fuse(box(1.8,3,19,x,y,-23).common(outer))
# Speaker front chamber is isolated from the main electronics cavity; rear-facing assumption remains pending part selection.
baffle=box(22.4,16.4,11,-11.2,20.8,-23).cut(box(18,12,13,-9,23,-25)).cut(box(20.6,14.6,5,-10.3,21.7,-15.4)).common(outer)
rear=rear.fuse(baffle,1e-5)
for x in [-6.4,-3.2,0,3.2,6.4]:
 for y in [25.8,29,32.2]:rear=rear.cut(Part.makeCylinder(.9,15,V(x,y,-26)),1e-5)
spkg=box(20,14,.4,-10,22,-15.4).cut(box(18,12,1,-9,23,-15.6))
add('SPK_GASKET',spkg,'扬声器前腔密封垫 / 后向出声假设','acoustic','#354651',False,'前腔与电子舱隔离；声面和密封圈必须按最终扬声器确认，胶仅用于刚性外沿','Closed-cell foam',[0,0,-16])
# Four prototype screw posts; screws clear PCB edges and are far below antenna.
for x,y in [(-14,22),(14,22),(-13.8,55),(13.8,55)]:
 post=Part.makeCylinder(2.3,15.2,V(x,y,-23)).common(outer);rear=rear.fuse(post).cut(Part.makeCylinder(.8,7.7 if y==55 else 12,V(x,y,-13.2 if y==55 else -17.5)))
 foot=Part.makeCylinder(2.3,8,V(x,y,-5.8));bridge=box(8,4.6,2.5,x-8 if x<0 else x,y-2.3,0);front=front.fuse(foot).fuse(bridge.common(outer)).cut(Part.makeCylinder(1.1,25,V(x,y,-6))).cut(Part.makeCylinder(2.2,20,V(x,y,1.5)))
# Holder shells tied to front by ribs; separate holder STL remains a convenient test coupon.
for k,holder in zip(['KEY_L','KEY_R','KEY_V','KEY_S'],holders):
 c=bs[k]['center'];w=bs[k]['size'][0];boss=union([box(2.4,3.5,22,c[0]+sign*(w/2+.6)-1.2,c[1]-1.75,c[2]-1.8).common(outer)for sign in [-1,1]])
 # connection avoids the PCB/component pockets after final subtraction
 front=front.fuse(holder).fuse(boss)
for k in ['KEY_L','KEY_R','KEY_V','KEY_S']:
 front=front.cut(placed(bs[k],.25),1e-5);print('frontboard',k,front.isNull(),flush=True)
for ref in ['SW1','SW2','SW3','SW4']:
 front=front.cut(placed(refs[ref],.25),1e-5);print('frontpart',ref,front.isNull(),flush=True)
for i,a in enumerate(arms):
 print('arm',i,a.isValid(),len(a.Solids),flush=True);front=front.cut(a,1e-5);rear=rear.cut(a,1e-5);print('armcuts',front.isNull(),rear.isNull(),flush=True)
# Keep the existing moving key apertures after adding supports.
for h in keyholes:front=front.cut(h,1e-5)
for k in ['KEY_V_CAP','KEY_S_CAP']:front=front.cut(objs[k].Shape,1e-5)
# Split mating geometry must not overlap.
front=front.cut(rear,1e-5)
# Pivot lugs and short stem guides are fixed to housing after aperture creation.
for x in [2.2,7.4]:
 lug=box(1.6,4.6,12,x,67.7,.1).common(outer).cut(Part.makeCylinder(1.15,12,V(0,70,2.4),V(1,0,0)))
 front=front.fuse(lug,1e-5)
for x,z,y in [(-8.5,8,106.4),(8.5,-10,109.9)]:
 guide=Part.makeCylinder(2.5,1.7,V(x,y,z),V(0,1,0)).cut(Part.makeCylinder(1.75,2,V(x,y-.1,z),V(0,1,0)))
 rib=box(14.5,1.2,1.6,-23 if x<0 else 8.5,y+.2,z-.8).common(outer)
 fixed=guide.fuse(rib,1e-5).cut(Part.makeCylinder(1.75,3,V(x,y-.2,z),V(0,1,0)))
 if z>0:front=front.fuse(fixed,1e-5)
 else:rear=rear.fuse(fixed,1e-5)
# Discrete travel envelopes provide housing relief; switch compression remains a physical gate.
for name in ['KEY_LEFT_LINK','KEY_RIGHT_LINK','KEY_V_CAP','KEY_S_CAP']:
 for phase in [0,.25,.5,.75,1]:
  moving=objs[name].Shape.copy()
  if name=='KEY_V_CAP':moving.rotate(V(0,70,2.4),V(1,0,0),-1.5*phase)
  elif name=='KEY_S_CAP':moving.translate(V(0,0,-.3*phase))
  else:moving.translate(V(0,-.3*phase,0))
  front=front.cut(moving,1e-5);rear=rear.cut(moving,1e-5)
print('case final pre-refine',front.isValid(),len(front.Solids),rear.isValid(),len(rear.Solids),flush=True)
# All constituent external bridges/posts were clipped before fusion; avoid redundant coincident common/refine.

removed_fragments=[]
if len(front.Solids)>1:
 remaining=[]
 for s in front.Solids:
  bb=s.BoundBox
  if s.Volume<.06 and bb.XMin>5.9 and bb.XMax<6.31 and bb.YMin>76 and bb.YMax<80 and bb.ZMin>1.5 and bb.ZMax<1.8:
   removed_fragments.append({'volume_mm3':s.Volume,'bbox':[bb.XMin,bb.YMin,bb.ZMin,bb.XMax,bb.YMax,bb.ZMax]})
  else:remaining.append(s)
 if len(remaining)!=1:raise RuntimeError('Unexpected disconnected front-shell solid')
 front=remaining[0]
D['mechanical']['removed_isolated_boolean_fragments']=removed_fragments
add('FRONT_SHELL',front,'前壳 / 按键板支撑与试装开孔','housing','#c8c8b9',True,'原ID截面派生；新增开孔/装配筋，表面细节不是模具级复刻。FDM正面向上或侧放加支撑',explode=[0,0,55])
add('REAR_SHELL',rear,'后壳 / 主板三段支撑与USB载荷基座','housing','#909e92',True,'主板支撑与后壳一体，Ø1.6塑料先导孔配M2试装自攻/切牙；先验证试片，不强拧',explode=[0,0,-38])
# Add screws as explicit metal envelopes and silicone PCB support pads.
for i,h in enumerate(D['mounting_holes']):
 x,y=h['center'];screw=Part.makeCylinder(.95,6,V(x,y,-12.2)).fuse(Part.makeCylinder(1.9,1.4,V(x,y,-6.2)))
 add('PCB_SCREW_'+str(i+1),screw,'M2×6 主板固定螺钉','fasteners','#7e898e',False,'购买件；螺钉长度与后壳先导孔试装确认','Steel',[0,0,20])
for i,(x,y) in enumerate([(-14,22),(14,22),(-13.8,55),(13.8,55)]):
 screw=Part.makeCylinder(.95,14 if y==55 else 16,V(x,y,-12.5 if y==55 else -14.5)).fuse(Part.makeCylinder(1.9,1.4,V(x,y,1.5)))
 add('CASE_SCREW_'+str(i+1),screw,('M2×14'if y==55 else'M2×16')+' 壳体试装螺钉','fasteners','#7e898e',False,'购买件；实际头型/塑料先导孔必须试装，RF检查包含金属包络','Steel',[0,0,25])
for y in [17,47,75.0]:
 for x in [-10,10]:add('PAD_'+str(y).replace('.','p')+('_L'if x<0 else'_R'),box(3,2.4,.3,x-1.5,y-1.2,-7.7),'主板支撑软垫0.3mm','gaskets','#505b56',False,'软垫仅受控压缩，不能靠电池预紧','Silicone',[0,0,6])
# Wire volume corridors stay forward of antenna or below its 15mm region.
paths={
 'WIRE_L':[[-1.2,102,14],[-2.0,94,13],[-2.0,84,5],[-6.5,82,5],[-9.5,65,-1.5]],
 'WIRE_R':[[1.2,102,14],[2.0,94,13],[6,93,13],[9.5,90,10.5],[9.5,88,8.3],[9.5,82,4.8],[10,65,-1.5]],
 'WIRE_V':[[-5.3,77.8,3.4],[-5.3,73,2],[-8,65,-1.5]],
 'WIRE_S':[[-5.1,40,7.7],[-12.5,42,6],[-12.5,51.8,5],[-5,65,-1.5]],
 'WIRE_BAT':[[0,49.6,1],[0,51.8,1],[-7.5,53,1],[-7.5,57,-1.8]],
 'WIRE_SPK':[[10.6,29,-13],[10.6,38,-11],[8,40,-10.5],[8,51.7,-10.5],[12.8,51.7,-10.5],[12.8,51.7,-1.5],[0,51.7,-1.5],[0,56,-1.5]],
 'WIRE_MOTOR':[[5.6,23,8],[12.5,26,6],[12.5,51.8,5],[7.5,56,-1.5]]}
for name,pts in paths.items():add(name,pathrod(pts,.6),name+' Ø1.2线束包络','wires','#c88845',False,'仅圆截面线束包络；连接器对插体、实际弯曲半径和电气接线待锁定','Wire corridor',[8,0,10])
# Deliberate routing slots through cup walls/bridge ribs, 0.3mm radial fit allowance.
for pts in paths.values():
 channel=pathrod(pts,.9)
 objs['FRONT_SHELL'].Shape=objs['FRONT_SHELL'].Shape.cut(channel,1e-5)
 objs['REAR_SHELL'].Shape=objs['REAR_SHELL'].Shape.cut(channel,1e-5)
D['harness']=[{'name':name,'points':pts,'diameter_mm':1.2}for name,pts in paths.items()];D['microphone_port']={'center':mic_port,'diameter':.8,'note':'封装长轴+0.71mm的候选声孔；需与EDA焊盘中心复核'};(P/'layout-v03.json').write_text(json.dumps(D,ensure_ascii=False,indent=2)+'\n')
# RF is a planning overlay, not a printable part.
add('RF_ANTENNA',placed(D['antenna']),'天线PCB实际段+尺寸裕量','rf','#da7646',False,'原厂0.8mm厚、6mm长；模型采用1.0×6.5mm，外部导体目标15mm','RF planning',[0,0,13])
# Optional inspection dummies are hidden references and excluded from the real assembly STEP.
mock=objs['MAIN_PCB'].Shape
for p in cs:
 if p['board']=='MAIN':mock=mock.fuse(objs[p['ref']].Shape,1e-5)
add('DUMMY_MAIN_POPULATED',mock,'可选：主板与52件外廓一体试装块','reference','#67ab9c',True,'与MAIN_PCB二选一；塑料体不代表可工作的PCB，原生52件包络直接融合',material='Printed envelope dummy')
for ref in ['BAT','SPK','MOTOR']:add('DUMMY_'+ref,objs[ref].Shape,'可选：'+ref+'外廓试装块','reference','#8d978d',True,'只有外形包络，无质量、膨胀和引线结构；不可用于稳定性实测',material='Printed envelope dummy')
coupon=box(24,14,3,36,20,0)
for x,dia in [(39,2.2),(45,2.3),(51,3.3),(57,3.5)]:coupon=coupon.cut(Part.makeCylinder(dia/2,4,V(x,27,-.5)))
add('FIT_COUPON',coupon,'先打印：孔径2.2 / 2.3 / 3.3 / 3.5试片','reference','#b9ad89',True,'沿X由小到大；测孔后再调整导向孔，FDM尺寸受材料和切片参数影响')
# Save and export every native solid separately with metadata.
doc.recompute();doc.saveAs(str(P/'PACK_V03.FCStd'));print('Native saved',len(objs),flush=True)
report={'native':'PACK_V03.FCStd','units':'mm','parts':{}}
meshes=[]
for name,obj in objs.items():
 s=obj.Shape;info=meta[name];bb=s.BoundBox;info.update(bbox=[bb.XMin,bb.YMin,bb.ZMin,bb.XMax,bb.YMax,bb.ZMax],volume_mm3=s.Volume,solid_count=len(s.Solids),valid=s.isValid())
 verts,faces=s.tessellate(.18);meshes.append({**info,'vertices':[[round(v.x,4),round(v.y,4),round(v.z,4)]for v in verts],'faces':faces})
 if info['printable']:
  mesh=MeshPart.meshFromShape(Shape=s,LinearDeflection=.08,AngularDeflection=.25,Relative=False);mesh.write(str(out/(name+'.stl')));Part.export([obj],str(step/(name+'.step')))
 report['parts'][name]={k:info[k]for k in ['valid','solid_count','volume_mm3','bbox','printable']}
Part.export([obj for name,obj in objs.items() if meta[name]['group'] not in ['rf','reference']],str(P/'PACK_V03_assembly.step'))
(P/'assembly-meshes.json').write_text(json.dumps(meshes,ensure_ascii=False,separators=(',',':')));(P/'cad-build-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');(P/'part-metadata.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n');print('Exports complete',flush=True)
