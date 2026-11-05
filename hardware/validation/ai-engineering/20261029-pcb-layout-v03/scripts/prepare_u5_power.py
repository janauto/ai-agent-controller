"""Offline charger power fanout, with C11 rotated 180 degrees in place."""
import copy
import json
import math
import argparse
from pathlib import Path
from shapely.geometry import Point
import check_geometry as g

P=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser();ap.add_argument('--revision',choices=['r1','r2'],default='r2');args=ap.parse_args()
revision=args.revision
source='radius-r2-pcb-reopened-readback.json'
d=json.loads((P/'snapshots'/source).read_text())
devices={v['component']['designator']:v for v in d['result']['devices']}
c=devices['C11']['component'];old_rotation=c['rotation'];c['rotation']=(old_rotation+180)%360
assert old_rotation==90 and c['rotation']==270
(P/f'snapshots/u5-power-proposed-{revision}-pcb.json').write_text(json.dumps(d,ensure_ascii=False))

def pad(ref,num):
    c=devices[ref]['component']
    v=next(v for h,v in g.load_footprint(c)['records']if h['type']=='PAD' and v['num']==str(num))
    q=g.transform(Point(v['centerX']*.0254,v['centerY']*.0254),c)
    return [q.x,q.y]

lines=[];vias=[]
def route(net,points,width,label,layer=1):
    for a,b in zip(points,points[1:]):
        if math.dist(a,b)>1e-5:lines.append({'net':net,'a':a,'b':b,'width':width,'layer':layer,'label':label})
def via(net,x,y):vias.append({'net':net,'xy':[x,y],'drill':.3,'diameter':.6})

route('VBUS_FUSED',[pad('U5','A2'),[5.0,61.7]],.2,'charger VIN neck')
route('VBUS_FUSED',[[5.0,61.7],[4.1,60.8],pad('C9',1)],.5,'VIN to local input capacitor')
route('VSYS',[pad('U5','B2'),[5.8,62.05],[5.4,62.45]],.2,'SYS neck and escape')
route('VSYS',[[5.4,62.45],[4.5,63.35],pad('C10',1)],.5,'SYS to local output capacitor')
bat_widen_y=62.2 if revision=='r1' else 62.35
route('VBAT',[pad('U5','C2'),[6.2,bat_widen_y]],.2,'BAT neck and escape')
route('VBAT',[[6.2,bat_widen_y],[6.2,63.0],[7.0,63.8],pad('C11',1)],.4,'BAT to rotated local capacitor')
route('GND',[pad('U5','D2'),[6.6,61.9],[7.1,62.4],pad('C11',2)],.2,'charger return to battery capacitor ground')
route('GND',[pad('C11',2),[7.85,63.1],[8.1,63.1],[8.1,64.05]],.4,'battery capacitor return via')
via('GND',8.1,64.05)
route('GND',[pad('C9',2),[2.5,62.2]],.5,'input capacitor return')
via('GND',2.5,62.2)
route('GND',[pad('C10',2),[6.0,64.3],[6.0,65.2]],.5,'SYS capacitor return')
via('GND',6.0,65.2)
plan={'units':'mm','revision':revision,'source_snapshot':source,
      'scope':'U5 local power fanout only; global rails and full-board validation remain incomplete',
      'component_moves':[{'ref':'C11','id':c['primitiveId'],
                          'old_x_mil':c['x'],'new_x_mil':c['x'],
                          'old_y_mil':c['y'],'new_y_mil':c['y'],
                          'old_rotation':old_rotation,'new_rotation':c['rotation']}],
      'lines':lines,'vias':vias,
      'keepouts':json.loads((P/'snapshots/skqg-keepouts-for-control-audit.json').read_text())}
(P/f'snapshots/u5-power-plan-{revision}.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2))
print(len(lines),'segments',len(vias),'vias; C11 proposed rotation',c['rotation'])
