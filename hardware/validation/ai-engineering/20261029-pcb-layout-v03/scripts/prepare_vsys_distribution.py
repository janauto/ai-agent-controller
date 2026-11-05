"""Offline VSYS branch distribution from U5 to amplifier and regulator."""
import argparse,json,math,pathlib
P=pathlib.Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser();ap.add_argument('--revision',choices=['r1','r2','r3','r4','r5'],default='r5');revision=ap.parse_args().revision
refined=revision in ['r4','r5']
feed=[15.65,62.9]if refined else[15.5,62.9]if revision=='r3'else[15.4,62.8]
pads=json.loads((P/'snapshots/checkpoint25-pad-coordinates.json').read_text())
def pad(ref,num):return next(p['xy']for p in pads if p['ref']==ref and p['pad']==str(num))
lines=[];vias=[]
def route(points,width,label,layer=2,net='VSYS'):
    for a,b in zip(points,points[1:]):
        if math.dist(a,b)>1e-5:lines.append({'net':net,'a':a,'b':b,'width':width,'layer':layer,'label':label})
def via(x,y,net='VSYS'):vias.append({'net':net,'xy':[x,y],'drill':.3,'diameter':.6})
route([pad('C10',1),[3.3,64.2]],.5,'charger output distribution entry',1);via(3.3,64.2)
route([[3.3,64.2],[6.6,64.2],[7.4,65]],.6,'separate amplifier supply branch')
if revision=='r1':route([[3.3,64.2],[3.3,61.9],[7.6,61.9],[9.2,63.5],[14.7,63.5],feed],.6,'regulator branch avoiding return vias')
else:route([[7.4,65],[8.6,66.2],[15.9,66.2],[15.9,63.15 if refined else 63.3],feed],.6,'wide regulator branch; overlaps same-net low-current gain branch')
route([pad('C17',1),[15.15 if refined else 15,62.4],feed],.6,'regulator input capacitor feed',1);via(*feed)
if revision=='r1':route([[7.6,61.9],[7.6,58.9],[7,58.3],pad('C4',1)],.5,'VSYS back-side bypass')
else:route([feed,[14.55 if refined else 14.4,61.8],[10.8,61.8],[10.8,59.6],[8.3,59.6],[7,58.3],pad('C4',1)],.5,'VSYS back-side bypass from regulator branch')
route([pad('C4',1),[5.3,57.6],pad('C6',1)],.5,'VSYS bulk capacitors')
route([pad('R9',1),[8.8,56.8]],.25,'regulator analog supply resistor feed',1);via(8.8,56.8)
route([[8.8,56.8],[7.3,58.3],pad('C4',1)],.4,'analog supply branch')
if revision in ['r2','r3','r4','r5']:
    # Partial collinear overlap replaces an old native line instead of preserving
    # its tail. Branch directly at the existing diagonal; do not redraw its prefix.
    route(([]if revision=='r5'else[[6.2,63]])+[[6.25,63.05],[6.25,63.2]],.4,'battery node escape',1,'VBAT');via(6.25,63.2,'VBAT')
    route([pad('J2',1),[2.5,56.95]],.6,'battery connector positive',1,'VBAT');via(2.5,56.95,'VBAT')
    route([[6.25,63.2],[5.3,62.25],[5.3,60.9],[2.5,60.9],[.9,59.3],[.9,56.95],[2.5,56.95]],.6,'battery feed avoids VSYS and CHG_INT pads',2,'VBAT')
    route([pad('J2',2),[4.5,55.8]],.6,'battery connector return',1,'GND');via(4.5,55.8,'GND')
plan={'revision':revision,'units':'mm','source_snapshot':'u4-local-power-r2-reopened-readback.json','scope':'VSYS and battery distribution; other rails and control/audio/USB remain incomplete','lines':lines,'vias':vias,'keepouts':json.loads((P/'snapshots/skqg-keepouts-for-control-audit.json').read_text())}
(P/f'snapshots/vsys-distribution-plan-{revision}.json').write_text(json.dumps(plan,indent=2));print('Offline only:',len(lines),'lines,',len(vias),'vias')
