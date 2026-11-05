"""Offline 3V3 distribution and explicit module/microphone ground links."""
import argparse,json,math,pathlib
P=pathlib.Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser();ap.add_argument('--revision',choices=['r1','r2','r3'],default='r3');revision=ap.parse_args().revision
pads=json.loads((P/'snapshots/checkpoint26-pad-coordinates.json').read_text())
def pad(ref,num):return next(p['xy']for p in pads if p['ref']==ref and p['pad']==str(num))
lines=[];vias=[]
def route(net,pts,width,label,layer=1):
    for a,b in zip(pts,pts[1:]):
        if math.dist(a,b)>1e-5:lines.append({'net':net,'layer':layer,'a':a,'b':b,'width':width,'label':label})
def via(net,x,y):vias.append({'net':net,'xy':[x,y],'drill':.3,'diameter':.6})
# Main distribution. This B-side power branch intersects the shielded L1 body
# projection; its EMC/return tradeoff remains part of the final engineering review.
route('3V3',[[15.2,58.6003],[16.9,60.3003],[16.9,65.6]],.6,'regulator output to driver supply on B',2)
route('3V3',[[16.9,65.6],[16.9,67.946636],pad('R1',1)],.5,'upper supply branch',2)
route('3V3',[[16.9,67.946636],[18,69.046636],pad('R2',1)],.4,'I2C pullup supply',2)
route('3V3',[pad('R1',1),[15.6,69.1],[9,69.1],[7.1,71],[1.6,71],[1.6,92.43]],.6,'module supply spine avoiding mount keepout',2)
route('3V3',[[1.6,92.43],pad('U1',2)],.6,'module VDD entry');via('3V3',1.6,92.43)
route('3V3',[[1.6,92.43],[3.07,92.43],pad('C7',1),pad('C8',1)],.6,'module local bypass supply',2)
route('3V3',[[1.6,pad('C5',1)[1]],pad('C5',1)],.5,'module bypass branch',2)
route('3V3',[[1.6,pad('R6',1)[1]],pad('R6',1)],.3,'reset pullup supply',2)
if revision in ['r1','r2']:
    route('3V3',[[1.6,pad('R10',1)[1]],pad('R10',1),pad('R11',1),pad('R12',1),pad('R13',1),[20,pad('R13',1)[1]],pad('R14',1)],.3,'key and boot pullup supply',2)
else:
    # Keep B ground continuous under the module bottom row. The low-current
    # pullup bus uses free A copper within the module body and short B stubs.
    route('3V3',[[1.6,79.2],[4.6,79.2]],.3,'short pullup feed across layers',2);via('3V3',4.6,79.2)
    route('3V3',[[4.6,79.2],[19.4,79.2]],.3,'pullup bus on A preserves B ground')
    for ref,x in [('R10',8.5),('R11',11.5),('R12',14.5),('R13',17.5)]:
        route('3V3',[[x,79.2],[x,77.2]],.3,'pullup branch on A');via('3V3',x,77.2)
        py=pad(ref,1)[1];route('3V3',[[x,77.2],[x,76.8],[x-(76.8-py),py],pad(ref,1)],.3,'short B pullup entry',2)
    route('3V3',[[19.4,79.2],[19.4,77.8]],.3,'boot pullup branch on A');via('3V3',19.4,77.8)
    route('3V3',[[19.4,77.8],[19.953365,77.246635],pad('R14',1)],.3,'short B boot pullup entry',2)
# Microphone local bypass and all four physical ground-ring pieces.
route('3V3',[[1.6,71],pad('C3',1)],.5,'microphone bypass entry');via('3V3',1.6,71)
route('3V3',[pad('C3',1),[2.63806432,70.7380879],pad('U3',5)],.3,'microphone VDD bypass')
if revision=='r1':
    route('GND',[pad('C3',2),[5.5,71]],.4,'microphone bypass return');via('GND',5.5,71)
    route('GND',[pad('U3',2),[3.46000832,66.5]],.25,'microphone ground entry');via('GND',3.46000832,66.5)
else:
    route('GND',[pad('C3',2),[4.5,71],[5.5,72]],.4,'microphone bypass return above B supply');via('GND',5.5,72)
    route('GND',[pad('C3',2),[5.21,70.09],[5.21,69.15]],.3,'short local bypass return to microphone ring')
    route('GND',[[5.21,67.85],[5.85,67.85],[6.5,67.2]],.25,'microphone ground via avoids pulldown resistor');via('GND',6.5,67.2)
    if revision=='r3':route('GND',[pad('R3',2),[5.3,66],[6.5,67.2]],.3,'microphone data pulldown return')
route('GND',[[4.25,69.15],[5.21,69.15]],.25,'upper acoustic ground ring bridge')
route('GND',[[4.25 if revision=='r1'else 4.05,67.85],[5.21,67.85]],.25,'lower acoustic ground ring bridge')
route('GND',[[4.25,69.15],[4.05,68.95],[4.05,67.85],[3.8,67.6],pad('U3',2)],.25,'ring return outside acoustic hole')
# Module edge and thermal ground. No via is placed inside a solder land.
route('GND',[pad('U1',1),[1.6,93.7]],.6,'module upper-left ground');via('GND',1.6,93.7)
route('GND',[[1.6,93.7],[3.2,93.7],pad('C7',2),pad('C8',2)],.6,'module bypass ground return',2)
route('GND',[pad('U1',40),[22.4,93.7]],.6,'module upper-right ground');via('GND',22.4,93.7)
ep=[p['xy']for p in pads if p['ref']=='U1'and p['pad']=='41'];xs=sorted(set(round(q[0],6)for q in ep));ys=sorted(set(round(q[1],6)for q in ep))
for y in ys:route('GND',[[xs[0],y],[xs[-1],y]],.4,'physical thermal ground row')
route('GND',[[xs[0],ys[0]],[xs[0],ys[-1]]],.4,'physical thermal ground column')
for start,end in [([xs[0],ys[1]],[8.1,ys[1]]),([xs[-1],ys[1]],[12.9,ys[1]]),([xs[1],ys[0]],[xs[1],83.58]),([xs[1],ys[-1]],[xs[1],88.38])]:
    route('GND',[start,end],.5,'thermal ground via outside land');via('GND',*end)
# IMU supply uses A to pass the installation keepouts of the B-side keys.
route('3V3',[[10.099,56.7],[10.099,55.2],[8.8,53.901],[8.8,44.5],[11.2,42.1],[16.7005,42.1]],.3,'IMU supply from existing output via')
# The charger interrupt pullup is inside the battery-routing region on B.
route('3V3',[[10.099,56.7],[8.199,54.8],[3.9,54.8],[3.2,55.5]],.3,'CHG_INT pullup supply on A');via('3V3',3.2,55.5)
route('3V3',[[3.2,55.5],[3.2,57.15],[2.35,58],pad('R4',1)],.3,'CHG_INT pullup local B connection',2)
plan={'revision':revision,'units':'mm','source_snapshot':'vsys-battery-fixed-reopened-readback.json','scope':'3V3 distribution and core grounds; signal routing, key boards and full validation remain incomplete','lines':lines,'vias':vias,'keepouts':json.loads((P/'snapshots/skqg-keepouts-for-control-audit.json').read_text())}
(P/f'snapshots/3v3-core-ground-plan-{revision}.json').write_text(json.dumps(plan,indent=2));print('Offline only:',len(lines),'lines,',len(vias),'vias')
