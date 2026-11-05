"""End-to-end negative controls for moved-pad keepout semantics; no native writes."""
import copy
import json
import pathlib
import subprocess
import sys

from pcb_validation_rules import fresh_skqg_keepouts

P = pathlib.Path(__file__).resolve().parents[1]
base = json.loads(pathlib.Path('/tmp/main-r7-hand-placement-reopened-readback.json').read_text())
out = P / 'reports/placement-keepout-controls'
out.mkdir(exist_ok=True)
c = next(d['component'] for d in base['result']['devices'] if d['component']['designator'] == 'R9')
pose = dict(x=c['x']*.0254, y=c['y']*.0254, rotation=c['rotation'], layer=c['layer'])
move = dict(ref='R9', id=c['primitiveId'], **{'from': pose, 'to': pose})
plan = dict(lines=[], vias=[], component_moves=[move])

def run(name, data, candidate):
    snapshot = out / (name+'-synthetic.json')
    candidate_path = out / (name+'-plan.json')
    report = out / (name+'-report.json')
    snapshot.write_text(json.dumps(data))
    candidate_path.write_text(json.dumps(candidate))
    result = subprocess.run([sys.executable, str(P/'scripts/audit_u8_power_plan.py'),
        '--snapshot', str(snapshot), '--plan', str(candidate_path), '--report', str(report)],
        capture_output=True, text=True)
    assert report.exists(), result.stderr
    return json.loads(report.read_text()), result.returncode

# R9 actually overlaps this pour-only polygon; it must remain legal as a component pad.
positive, code = run('copper-only', base, plan)
assert code == 0 and positive['pass'], positive

negative = copy.deepcopy(base)
lines = []
for line in negative['result']['source'].splitlines():
    if '||' in line:
        header, value = line.split('||', 1)
        h, b = json.loads(header), json.loads(value.rstrip('|'))
        if h.get('id') == '8646dfeba101528b':
            b['prohibitType'] = ['COMPONENT']
            line = header+'||'+json.dumps(b)+'|'
    lines.append(line)
negative['result']['source'] = '\n'.join(lines)
component, code = run('component-forbidden', negative, plan)
assert code != 0 and any(v[1:] == ['8646dfeba101528b', 'moved_pad_keepout']
    for v in component['edge_or_mount']), component

# Recompute the manufacturer region, independently of the native prohibition flags.
from shapely.geometry import Polygon
region = fresh_skqg_keepouts(base['result'])[0]
center = Polygon(region['polygon_mm']).centroid
switch_plan = copy.deepcopy(plan)
switch_plan['component_moves'][0]['to'] = dict(x=center.x, y=center.y, rotation=0, layer=region['layer'])
switch, code = run('switch-contact-forbidden', base, switch_plan)
assert code != 0 and any(v[-1] == 'moved_pad_manufacturer_keepout'
    for v in switch['edge_or_mount']), switch

summary = dict(pass_=True, native_writes=False,
    copper_only_accepts_component_pad=True,
    component_region_rejects_same_pad=True,
    manufacturer_contact_region_rejects_moved_pad=True,
    scope='Synthetic offline counterexamples; not native PCB acceptance')
(P/'reports/placement-keepout-negative-controls.json').write_text(json.dumps(summary, indent=2))
print(json.dumps(summary))
