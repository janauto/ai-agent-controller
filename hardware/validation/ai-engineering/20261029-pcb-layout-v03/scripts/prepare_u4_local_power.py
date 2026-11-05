"""Offline amplifier local supply, return and gain-setting routes."""
import argparse,json,math,pathlib
from shapely.geometry import Point
import check_geometry as g
P=pathlib.Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser();ap.add_argument('--revision',choices=['r1','r2'],default='r2');revision=ap.parse_args().revision
source='u6-power-first-r2-reopened-readback.json'
d=json.loads((P/'snapshots'/source).read_text());devices={v['component']['designator']:v for v in d['result']['devices']}
def pad(ref,num):
    c=devices[ref]['component'];v=next(v for h,v in g.load_footprint(c)['records']if h['type']=='PAD'and v['num']==str(num));q=g.transform(Point(v['centerX']*.0254,v['centerY']*.0254),c);return[q.x,q.y]
lines=[];vias=[]
def route(net,points,width,label,layer=1):
    for a,b in zip(points,points[1:]):
        if math.dist(a,b)>1e-5:lines.append({'net':net,'a':a,'b':b,'width':width,'layer':layer,'label':label})
def via(net,x,y):vias.append({'net':net,'xy':[x,y],'drill':.3,'diameter':.6})
route('VSYS',[pad('U4',4),[10.8,69.375],[9.8,69.375],[9.8,67.1],[9.5,66.8],pad('C14',1)],.3,'upper VDD outside NC lands')
route('VSYS',[pad('U4',7),[9.8,67.25]],.25,'SD_MODE high')
route('VSYS',[pad('U4',8),[9.8,66.75],pad('C14',1)],.25,'lower VDD local bypass')
route('VSYS',[pad('C15',1),[8.3,66.1],pad('C14',1)],.5,'bulk and ceramic supply')
route('VSYS',[pad('C15',1),[7.4,65]],.5,'amplifier supply feed')
via('VSYS',7.4,65)
r5_via_y=68.75 if revision=='r1'else 67.8
r5_supply=[pad('R5',1)]+([]if revision=='r1'else[[15,68.7]])+[[15.9,r5_via_y]]
route('VSYS',r5_supply,.25,'gain resistor supply branch')
via('VSYS',15.9,r5_via_y)
route('VSYS',[[15.9,r5_via_y],[15.9,66.2],[8.6,66.2],[7.4,65]],.25,'gain supply branch on B',2)
route('PA_GAIN',[pad('U4',2),[12.25,69.6],[13.7,69.6],[14.35,70.25],pad('R5',2)],.16,'gain setting above DIN land and below mount keepout')
route('GND',[pad('U4',3),[11.75,67.5]],.25,'upper ground to exposed pad')
upper_ground=[pad('U4',3),[11.75,69.55],[11.7,69.6]]if revision=='r1'else[pad('U4',3),[11.75,69.6],[11.525,69.825],[9.975,69.825],[9.8,70]]
route('GND',upper_ground,.25,'ground via outside paste and mount keepout')
via('GND',*upper_ground[-1])
route('GND',[pad('U4',11),[12.25,67.5]],.25,'lower ground to exposed pad')
route('GND',[pad('U4',11),[12.25,65]],.25,'lower ground escape')
via('GND',12.25,65)
route('GND',[pad('U4',15),[12,67.75]],.25,'right ground to exposed pad')
route('GND',[pad('U4',15),[14.5,67.75]],.25,'right ground escape')
via('GND',14.5,67.75)
route('GND',[pad('C14',2),[8.4,68.8],[8.2,68.8]],.4,'ceramic bypass return')
via('GND',8.2,68.8)
route('GND',[pad('C15',2),[10.5,65]],.4,'bulk capacitor return')
via('GND',10.5,65)
plan={'units':'mm','revision':revision,'source_snapshot':source,'scope':'U4 local power and gain only; global supply, audio and control routing remain incomplete','lines':lines,'vias':vias,'keepouts':json.loads((P/'snapshots/skqg-keepouts-for-control-audit.json').read_text())}
(P/f'snapshots/u4-local-power-plan-{revision}.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2))
print('Offline only:',len(lines),'lines,',len(vias),'vias')
