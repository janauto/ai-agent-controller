"""Replace only the four USB RAW lines and one via intersecting J1 holes."""
import json,pathlib,math
from audit_copper_connectivity import native_records
P=pathlib.Path(__file__).resolve().parents[1]
source='usb-input-power-r2-recovered-readback.json'
d=json.loads((P/'snapshots'/source).read_text())['result']
raw='USB_VBUS_RAW'
plan={'source_snapshot':source,'scope':'Avoid J1 locating slots; preserve USB signal fanout space. Short right VBUS escape is 0.25 mm; verify current budget before release.','lines':[],'vias':[],'remove_primitive_ids':[]}
for h,b in native_records(d):
 if b.get('netName')!=raw:continue
 if h['type']=='LINE':
  a=[b['startX']*.0254,b['startY']*.0254];z=[b['endX']*.0254,b['endY']*.0254]
  if any(abs(x[1]-5.3)<1e-4 or math.dist(x,[14.4,6.5])<1e-4 for x in [a,z]):plan['remove_primitive_ids'].append(h['id'])
 if h['type']=='VIA' and math.dist([b['centerX']*.0254,b['centerY']*.0254],[14.4,6.5])<1e-4:plan['remove_primitive_ids'].append(h['id'])
assert len(plan['remove_primitive_ids'])==5,plan['remove_primitive_ids']
dv=next(v for v in d['devices']if v['component']['designator']=='J1')
pad=next(p for p in dv['pads']if p['padNumber']=='A4-B9')
def route(layer,width,points):
 for a,b in zip(points,points[1:]):plan['lines'].append({'net':raw,'layer':layer,'width':width,'a':a,'b':b})
route(2,.25,[[pad['x']*.0254,pad['y']*.0254],[14.23,7.30764],[14.23,6.8],[13.7,6.27],[13.7,5.8]])
route(1,.6,[[13.7,5.8],[13.7,5.3],[10.3,5.3],[10.3,7.3],[9.6,8.0],[9.6,8.45]])
plan['vias'].append({'net':raw,'xy':[13.7,5.8],'diameter':.6,'drill':.3})
(P/'snapshots/usb-slot-repair-plan-r3.json').write_text(json.dumps(plan,indent=2))
print({'removals':len(plan['remove_primitive_ids']),'lines':len(plan['lines']),'vias':len(plan['vias'])})
