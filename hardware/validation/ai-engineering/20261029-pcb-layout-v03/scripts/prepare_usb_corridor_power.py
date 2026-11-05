"""Prepare a reversible power revision that clears the left USB reference corridor."""
import json
from pathlib import Path

P=Path(__file__).resolve().parents[1]
d=json.loads((P/'snapshots/speaker-ground-fixed-reopened-readback.json').read_text())['result']
records={}
for row in d['source'].splitlines():
    if '||' not in row:continue
    h,b=row.split('||',1);h=json.loads(h);b=json.loads(b.rstrip('|'))
    if h['type'] in ['LINE','VIA']:records[h['id']]=(h,b)
ids=['910d420dd73a1b4f','f357298d6a74889b','66d170528bb665ff','c70a280c5bab9f90','8c0902d577f39312','183b0f307ad4fdcf','32d700a2e41b5e8d','6b7ceb18004dbb0e','fa2367791f42111e','4146e94371b6d912','4f41ecad4c689a3e','48816986d03828c9']
assert all(i in records for i in ids)
lines=[]
def route(net,layer,width,pts):
    for a,b in zip(pts,pts[1:]):lines.append({'net':net,'layer':layer,'width':width,'a':a,'b':b})
route('VBAT',2,.6,[[5.29999956,60.90000012],[3.6,59.2],[3.5,59.2]])
route('VBAT',1,.6,[[3.5,59.2],[3.49987616,56.94996992]])
route('3V3',2,.6,[[7.10000104,71.00000024],[6.5,71.6],[6.5,80],[1.6,80],[1.59999934,84.29997618]])
route('3V3',2,.3,[[6.5,79.19999908],[4.60000096,79.19999908]])
route('3V3',2,.5,[[6.5,73],[4,73],[4,72.2]])
route('3V3',1,.3,[[4,72.2],[2.89997642,71.09997642],[2.89997642,71.00000024]])
plan={'revision':'r1','source_snapshot':'speaker-ground-fixed-reopened-readback.json','scope':'Shorten battery feed and move lower 3V3 branch away from left USB reference corridor; preserve all existing required connections','remove_primitive_ids':ids,'lines':lines,'vias':[{'net':'VBAT','xy':[3.5,59.2],'drill':.3,'diameter':.6},{'net':'3V3','xy':[4,72.2],'drill':.3,'diameter':.6}],'keepouts':json.loads((P/'snapshots/skqg-keepouts-for-control-audit.json').read_text())}
(P/'snapshots/usb-corridor-power-plan-r1.json').write_text(json.dumps(plan,indent=2))
print(json.dumps({'removed':len(ids),'new_lines':len(lines),'new_vias':2}))
