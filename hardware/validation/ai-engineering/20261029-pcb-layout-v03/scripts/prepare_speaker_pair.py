"""Offline class-D bridge routing; preserve every existing power segment."""
import argparse,json,math,pathlib
P=pathlib.Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser();ap.add_argument('--revision',choices=['r1','r2'],default='r2');revision=ap.parse_args().revision
pads=json.loads((P/'snapshots/checkpoint26-pad-coordinates.json').read_text())
def pad(ref,num):return next(p['xy']for p in pads if p['ref']==ref and p['pad']==str(num))
lines=[];vias=[]
def route(net,pts,width,layer,label):
    for a,b in zip(pts,pts[1:]):
        if math.dist(a,b)>1e-5:lines.append({'net':net,'layer':layer,'a':a,'b':b,'width':width,'label':label})
def via(net,x,y):vias.append({'net':net,'xy':[x,y],'drill':.3,'diameter':.6})
pos='SPK_OUT_P';neg='SPK_OUT_N'
if revision=='r1':
    source_y=64;bridge_y=61.2
    route(pos,[pad('U4',9),[11.1,65.925],[11.1,64]],.25,1,'positive output short escape')
    route(neg,[pad('U4',10),[11.6,65.925],[11.6,64.4],[12,64]],.25,1,'negative output short escape')
    route(pos,[[11.1,64],[9.55,64],[7,61.45],[7,61.2]],.25,2,'positive paired approach west of regulator')
    route(neg,[[12,64],[12,63.3],[9.9,63.3],[7.8,61.2]],.25,2,'negative paired approach west of regulator')
else:
    source_y=64.2;bridge_y=60.5
    # Descend beyond the adjacent pad before turning; keep both source vias
    # above the existing U8 enable supply and the bridge vias below U5.D1.
    route(pos,[pad('U4',9),[11.1,65.925],[11.1,source_y]],.25,1,'positive output short escape')
    route(neg,[pad('U4',10),[11.749974,65.3],[11.6,65.15],[11.6,64.6],[12,source_y]],.25,1,'negative output short escape')
    route(pos,[[11.1,source_y],[10.5,source_y],[7,60.7],[7,bridge_y]],.25,2,'positive paired approach west of regulator')
    route(neg,[[12,source_y],[12,63.3],[10.6,63.3],[7.8,bridge_y]],.25,2,'negative paired approach west of regulator')
route(pos,[[7,bridge_y],[7,55.9]],.3,1,'positive paired A bridge away from L1')
route(neg,[[7.8,bridge_y],[7.8,55.9]],.3,1,'negative paired A bridge away from L1')
route(pos,[[7,55.9],[7,55],[10.72,55]],.3,2,'positive terminal approach')
route(neg,[[7.8,55.9],[13.1,55.9],[13.8,55.2]],.3,2,'negative terminal approach')
route(pos,[[10.72,55],[11.5,55.78],pad('J3',1)],.3,1,'positive connector entry')
route(neg,[[13.8,55.2],[13.225,55.2],pad('J3',2)],.3,1,'negative connector entry below output capacitor')
for net,coords in [(pos,[(11.1,source_y),(7,bridge_y),(7,55.9),(10.72,55)]),(neg,[(12,source_y),(7.8,bridge_y),(7.8,55.9),(13.8,55.2)])]:
    for x,y in coords:via(net,x,y)
plan={'revision':revision,'units':'mm','source_snapshot':'rules-main-reopened-readback.json','scope':'Class-D speaker bridge outputs only; existing power copper is preserved; not EMI or load acceptance','lines':lines,'vias':vias,'keepouts':json.loads((P/'snapshots/skqg-keepouts-for-control-audit.json').read_text())}
(P/f'snapshots/speaker-pair-plan-{revision}.json').write_text(json.dumps(plan,indent=2));print({'lines':len(lines),'vias':len(vias),'executed':False})
