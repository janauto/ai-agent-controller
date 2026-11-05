import json,copy
from pathlib import Path
C=Path('/tmp/pack-v03-e21-cache');r=json.loads((C/'E23-H19-readback.json').read_text());p=r['result'];moves={'R1':(8.5,40),'R2':(11.5,40)}
for c in p['components']:
 if c['designator']not in moves:continue
 ref=c['designator'];nx,ny=moves[ref];dx=nx/.0254-c['x'];dy=ny/.0254-c['y'];c['x']+=dx;c['y']+=dy
 for pp in p['pins'][ref]:pp['x']+=dx;pp['y']+=dy
r['offline_layout_simulation']=True;r['not_native_readback']=True;(C/'E23-H21-offline-pullups.json').write_text(json.dumps(r))
# Use current footprint nominal bodies to screen same-face clearance.
s=(C/'e23_layout_screen.py').read_text();exec(s[:s.index('variants=')]);current=json.loads((C/'E23-H19-readback.json').read_text())['result']['components'];bodies={c['designator']:body(c)for c in current};report=[]
for c in p['components']:
 if c['designator']not in moves:continue
 b=body(c)
 for o in current:
  if o['designator']in moves or o['layer']!=c['layer']:continue
  g=bodies[o['designator']]
  if g is not None and b.distance(g)<2:report.append({'ref':c['designator'],'other':o['designator'],'gap':b.distance(g)})
print(report);assert all(q['gap']>=1 for q in report)
