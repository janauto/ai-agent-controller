"""Candidate USB supply routes, checked before any native write."""
import json,pathlib
P=pathlib.Path(__file__).resolve().parents[1]
d=json.loads((P/'snapshots/resume-after-phase32.json').read_text())['result']
def pad(ref,num):
 v=next(x for x in d['devices']if x['component']['designator']==ref)
 p=next(p for p in v['pads']if p['padNumber']==num)
 return [p['x']*.0254,p['y']*.0254]
plan={'source_snapshot':'resume-after-phase32.json','scope':'USB RAW and fused input power only; differential pair is reserved for a later reviewed transaction.','lines':[],'vias':[]}
def route(net,layer,width,points):
 for a,b in zip(points,points[1:]):plan['lines'].append({'net':net,'layer':layer,'width':width,'a':a,'b':b})
def via(net,xy):plan['vias'].append({'net':net,'xy':xy,'diameter':.6,'drill':.3})
raw='USB_VBUS_RAW';fused='VBUS_FUSED'
assert raw in d['nets'] and fused in d['nets']
route(raw,2,.5,[pad('J1','B4-A9'),[9.6,8.45]])
route(raw,2,.5,[pad('J1','A4-B9'),[14.4,6.5]])
for xy in [[9.6,8.45],[14.4,6.5],[12.2,9.5],[14,12.15]]:via(raw,xy)
route(raw,1,.6,[[14.4,6.5],[14.4,5.3],[9.6,5.3],[9.6,8.45],pad('F1','1')])
route(raw,1,.5,[pad('F1','1'),[12.2,9.5]])
route(raw,2,.5,[[12.2,9.5],[12.2,11.2],[13.15,12.15],[14,12.15]])
route(raw,1,.5,[[14,12.15],pad('U9','5')])
route(fused,1,.5,[pad('F1','2'),[10,20],[3.5,26.5],[3.5,54.8],[2.5,55.8],[2.5,59.8],pad('C9','1')])
via(fused,[12.3,12.5]);route(fused,1,.5,[pad('F1','2'),[11.547,13.253],[12.3,12.5]])
route(fused,2,.5,[[12.3,12.5],[11.2,11.4],pad('D1','1')])
(P/'snapshots/usb-input-power-plan-r2.json').write_text(json.dumps(plan,indent=2))
print(len(plan['lines']),len(plan['vias']))
