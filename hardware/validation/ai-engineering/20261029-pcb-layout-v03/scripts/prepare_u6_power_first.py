"""Offline motor-driver local power/output plan before rerouting controls."""
import argparse,json,math,pathlib
from shapely.geometry import Point
import check_geometry as g
P=pathlib.Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser();ap.add_argument('--revision',choices=['r1','r2'],default='r2');revision=ap.parse_args().revision
N={'I2C_SDA','I2C_SCL','CHG_INT','IMU_INT','MCU_EN','BOOT_N'}
source='u5-power-r2-reopened-readback.json'
d=json.loads((P/'snapshots'/source).read_text());devices={v['component']['designator']:v for v in d['result']['devices']}
removed=[];kept=[]
for s in d['result']['source'].splitlines():
    if '||'in s:
        h,b=s.split('||',1);h=json.loads(h);b=json.loads(b.rstrip('|'))
        if h['type']in ['LINE','VIA'] and b['netName']in N:
            removed.append({'id':h['id'],'type':h['type'],'net':b['netName']});continue
    kept.append(s)
d['result']['source']='\n'.join(kept);d['offline_proposal']='Control copper removed for planning only; stored DRC is historical'
(P/f'snapshots/u6-power-first-proposed-{revision}-pcb.json').write_text(json.dumps(d,ensure_ascii=False))
def pad(ref,num):
    c=devices[ref]['component'];v=next(v for h,v in g.load_footprint(c)['records']if h['type']=='PAD'and v['num']==str(num));q=g.transform(Point(v['centerX']*.0254,v['centerY']*.0254),c);return[q.x,q.y]
lines=[];vias=[]
def route(net,points,width,label,layer=1):
    for a,b in zip(points,points[1:]):
        if math.dist(a,b)>1e-5:lines.append({'net':net,'a':a,'b':b,'width':width,'layer':layer,'label':label})
def via(net,x,y):vias.append({'net':net,'xy':[x,y],'drill':.3,'diameter':.6})
reg_points=[pad('U6',1),[20,71.2]]+([]if revision=='r1'else[[20.1,71.3]])+[pad('C12',1)]
route('HAP_REG',reg_points,.25,'short local regulator bypass')
route('3V3',[pad('U6',5),pad('U6',6)],.3,'EN to VDD under non-exposed-pad MSOP body')
route('3V3',[pad('U6',10),[20,67],[18,67]],.3,'IN/TRIG fixed enable')
route('3V3',[pad('U6',6),[18,64.8],pad('C13',1)],.3,'local VDD capacitor')
route('3V3',[pad('C13',1),[17.7,64.8],[16.9,65.6]],.4,'VDD supply feed outside body')
via('3V3',16.9,65.6)
upper_ground_y=71 if revision=='r1'else 72
route('GND',[pad('U6',4),[18.5,upper_ground_y]],.25,'upper ground escape')
via('GND',18.5,upper_ground_y)
route('GND',[pad('U6',8),[19,64.1]],.25,'lower ground escape')
via('GND',19,64.1)
route('GND',[pad('C12',2),[22.5,71.7]],.4,'REG capacitor return')
via('GND',22.5,71.7)
route('GND',[pad('C13',2),pad('C17',2)],.5,'VDD capacitor to nearby existing main ground')
motor_y=64.6 if revision=='r1'else 64.5
route('MOTOR_OUT_P',[pad('U6',7),[18.5,motor_y],[18.4,motor_y-.1],[18.4,63.35]],.25,'motor P neck')
via('MOTOR_OUT_P',18.4,63.35)
route('MOTOR_OUT_P',[[18.4,63.35],[20.45,63.35],[21,62.8],[21,59],[19.1,57.1]],.4,'motor P outside inductor projection',2)
via('MOTOR_OUT_P',19.1,57.1)
route('MOTOR_OUT_P',[[19.1,57.1],[19,57],pad('J4',1)],.4,'motor P connector')
motor_n_corner=[19.85,64.15]if revision=='r1'else[19.9,64.1]
route('MOTOR_OUT_N',[pad('U6',9),[19.5,64.5],motor_n_corner,[20.2,64.1]],.25,'motor N neck')
via('MOTOR_OUT_N',20.2,64.1)
route('MOTOR_OUT_N',[[20.2,64.1],[21,64.1],[22,63.1],[22,58.7],[20.4,57.1]],.4,'motor N outside inductor projection',2)
via('MOTOR_OUT_N',20.4,57.1)
route('MOTOR_OUT_N',[[20.4,57.1],[20,56.7],pad('J4',2)],.4,'motor N connector')
plan={'units':'mm','revision':revision,'source_snapshot':source,'restore':'23-U5-local-power.epro2',
      'scope':'U6 local power and motor output only; six control nets must subsequently be rerouted and revalidated',
      'remove_primitive_ids':[r['id']for r in removed],'removed_control_primitives':removed,
      'lines':lines,'vias':vias,'keepouts':json.loads((P/'snapshots/skqg-keepouts-for-control-audit.json').read_text())}
(P/f'snapshots/u6-power-first-plan-{revision}.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2))
print('Offline only:',len(removed),'control primitives proposed for reroute;',len(lines),'new lines,',len(vias),'new vias')
