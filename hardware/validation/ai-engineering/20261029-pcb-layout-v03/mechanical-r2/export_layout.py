from pathlib import Path
import json,csv
P=Path(__file__).resolve().parent;d=json.loads((P/'layout-v03.json').read_text());o=P/'layout';o.mkdir(exist_ok=True)
# DXF millimeters, common electrical top-view datum at global (-12,2.5), Z=PCB mid-plane.
items=['0','SECTION','2','HEADER','9','$INSUNITS','70','4','0','ENDSEC','0','SECTION','2','ENTITIES']
def line(a,b,layer):items.extend(['0','LINE','8',layer,'10',str(a[0]+12),'20',str(a[1]-2.5),'30','0','11',str(b[0]+12),'21',str(b[1]-2.5),'31','0'])
def rect(x0,y0,x1,y1,layer):
 ps=[(x0,y0),(x1,y0),(x1,y1),(x0,y1)]
 for i,a in enumerate(ps):line(a,ps[(i+1)%4],layer)
ps=d['boards']['MAIN']['outline_xy_global']
for i,a in enumerate(ps):line(a,ps[(i+1)%len(ps)],'BOARD_OUTLINE')
for h in d['mounting_holes']:
 x,y=h['center'];items.extend(['0','CIRCLE','8','MOUNT_NPTH_D2P2','10',str(x+12),'20',str(y-2.5),'30','0','40','1.1']);items.extend(['0','CIRCLE','8','BOTH_SIDES_NO_COMPONENT_R2P5','10',str(x+12),'20',str(y-2.5),'30','0','40','2.5'])
x,y=d['microphone_port']['center'];items.extend(['0','CIRCLE','8','MIC_NPTH_D0P4_ACTUAL_PCB','10',str(x+12),'20',str(y-2.5),'30','0','40',str(d['microphone_port']['diameter']/2)])
u1=next(c for c in d['components'] if c['ref']=='U1'); y0=u1['center'][1]-12.75; y1=u1['center'][1]+12.75; rect(-12,2.5,12,53,'A_HEIGHT_1P5');rect(-12,53,12,y0,'A_HEIGHT_4P5');rect(-9,y0,9,97,'U1_REVISED_LANDING');rect(-9,97,9,y1,'ANTENNA_OVERHANG_NO_HOST_PCB');rect(-12,2.5,12,16,'B_USB_HEIGHT_4P0');rect(-17.2,67.8,-5.2,74.2,'B_MIC_DUCT_NO_COMPONENT');

for y in [17,47,75.0]:rect(-12,y-1.2,12,y+1.2,'B_SUPPORT_NO_COMPONENT')
items+=['0','ENDSEC','0','EOF'];(o/'MAIN_V03_板框孔位限高.dxf').write_text('\n'.join(items)+'\n')
# Separate pure outline file prevents accidentally importing keepout rectangles as board edges.
base=['0','SECTION','2','HEADER','9','$INSUNITS','70','4','0','ENDSEC','0','SECTION','2','ENTITIES'];bak=items;items=base
for i,a in enumerate(ps):line(a,ps[(i+1)%len(ps)],'BOARD_OUTLINE')
items+=['0','ENDSEC','0','EOF'];(o/'MAIN_V03_纯板框.dxf').write_text('\n'.join(items)+'\n')
with (o/'56件机械摆放.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['ref','MPN','board','side','global_x','global_y','global_z','body_w','body_h','body_t','MAIN_DXF_x','MAIN_DXF_y'])
 for c in d['components']:w.writerow([c['ref'],c['mpn'],c['board'],c['side'],*c['center'],*c['body_mm'],c['center'][0]+12 if c['board']=='MAIN'else '',c['center'][1]-2.5 if c['board']=='MAIN'else ''])
print('DXF / CSV exported')

for name,b in d['boards'].items():
 if name=='MAIN':continue
 w,h,t=b['size'];items=['0','SECTION','2','HEADER','9','$INSUNITS','70','4','0','ENDSEC','0','SECTION','2','ENTITIES']
 rect(-12,2.5,w-12,h+2.5,'BOARD_OUTLINE')
 items+=['0','ENDSEC','0','EOF'];(o/(name+'_纯板框.dxf')).write_text('\n'.join(items)+'\n')
# Save a complete R2010 DXF with explicit millimeter units and named layer tables.
import ezdxf
for f in o.glob('*.dxf'):
 doc=ezdxf.readfile(f);doc.dxfversion='AC1024';doc.units=4
 for e in doc.modelspace():
  if e.dxf.layer not in doc.layers:doc.layers.new(e.dxf.layer)
 doc.saveas(f)
