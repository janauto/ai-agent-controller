#!/usr/bin/env python3
"""Reproduce offline R2 fit planning against checkpoint 18; never writes EDA."""
import copy
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return json.loads((ROOT / name).read_text())


def write(name, obj):
    (ROOT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2))


original = read('snapshots/all-routes-power-footprints-before.json')
u6 = read('snapshots/u6-sda-via-move-plan.json')
assert len(original['lines']) == 184 and len(original['vias']) == 25
changed = {v['id']: copy.deepcopy(v) for v in u6['lines']}
vias = {v['id']: copy.deepcopy(v) for v in u6['vias']}
# Extend the two SCL diagonals along their existing 45-degree axes and lower
# their horizontal link. Translate SDA bend points along their 45-degree axes.
moves = [
    ([7.13204822, 60.63218506], [7.08204822, 60.58218506]),
    ([6.23949476, 60.63218506], [6.28949476, 60.58218506]),
    ([7.15668622, 61.42263306], [7.19668622, 61.50263306]),
    ([7.15668622, 61.11580106], [7.19668622, 61.15580106]),
    ([7.15668622, 62.31010652], [7.19668622, 62.35010652]),
]
for line in original['lines']:
    replacement = copy.deepcopy(line)
    touched = False
    for old, new in moves:
        for key in ['a', 'b']:
            if math.dist(replacement[key], old) < .001:
                replacement[key] = new
                touched = True
    if touched:
        changed[replacement['id']] = replacement
via = copy.deepcopy(next(v for v in original['vias']
                         if v['id'] == '375cc4c664aaddb8'))
via['xy'] = [7.19668622, 61.50263306]
vias[via['id']] = via
assert len(changed) == 10 and len(vias) == 2

candidate = read('snapshots/u4-u5-u6-proposed-pcb.json')
c = next(d['component'] for d in candidate['result']['devices']
         if d['component']['designator'] == 'C11')
assert c['primitiveId'] == '4bd31854ff7bd70a'
old_x, old_y = c['x'], c['y']
c['x'] -= .05 / .0254
c['y'] += .10 / .0254
component_moves = [{'ref': 'C11', 'id': c['primitiveId'],
                    'old_x_mil': old_x, 'new_x_mil': c['x'],
                    'old_y_mil': old_y, 'new_y_mil': c['y'],
                    'delta_mm': [-.05, .10]}]
write('snapshots/u4-u5-u6-proposed-fit-r2.json', candidate)
removed = list(changed) + list(vias)
plan = {
    'units': 'mm', 'revision': 'r2',
    'scope': 'U4/U5/U6 footprint adoption and adjacent clearance corrections',
    'restore': '19-before-U4-U5-U6-application.epro2',
    'source_snapshot': 'imu-final-reopened-readback.json',
    'component_moves': component_moves, 'remove_primitive_ids': removed,
    'lines': list(changed.values()), 'vias': list(vias.values()),
    'keepouts': original['keepouts'],
}
write('snapshots/power-footprint-fit-routing-plan-r2.json', plan)
full = {**original, 'scope': 'AUDIT ONLY - all routes, proposed fit revision r2',
        'remove_primitive_ids': removed,
        'lines': [v for v in original['lines'] if v['id'] not in changed]
                 + list(changed.values()),
        'vias': [v for v in original['vias'] if v['id'] not in vias]
                + list(vias.values())}
write('snapshots/all-routes-power-footprints-fit-r2.json', full)
print(json.dumps({'changed_lines': len(changed), 'changed_vias': len(vias),
                  'component_moves': component_moves}))
