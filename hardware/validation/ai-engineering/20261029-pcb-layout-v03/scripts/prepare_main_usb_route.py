"""Prepare explicit R5 USB routes. Geometry approval is a separate prerequisite."""
import json
from pathlib import Path

P = Path(__file__).resolve().parents[1]
snapshot = 'main-focus-start-readback.json'
d = json.loads((P / 'snapshots' / snapshot).read_text())['result']
assert d['identity']['uuid'] == '8d568d130b8828f8'
pads = {(v['component']['designator'], str(p['padNumber'])):
        [p['x'] * .0254, p['y'] * .0254]
        for v in d['devices'] for p in v['pads']}
plan = {'source_snapshot': snapshot,
        'scope': 'R5 USB connector / ESD / 22-ohm series resistors / MCU. '
                 'Two copper layers; 0.30 mm pair trunks at 0.16 mm edge gap. '
                 'Geometry is not an impedance or USB hardware qualification.',
        'lines': [], 'vias': []}


def path(net, layer, width, points):
    for a, b in zip(points, points[1:]):
        assert a != b
        plan['lines'].append(dict(net=net, layer=layer, width=width, a=a, b=b))


def via(net, x, y):
    plan['vias'].append(dict(net=net, xy=[x, y], diameter=.6, drill=.3))


plus, minus = 'USB_D_PLUS', 'USB_D_MINUS'
# Reversible Type-C contacts are tied locally, below/above the contact row.
path(plus, 2, .2, [pads['J1', 'B6'], [11.24966, 6.4], [12.25, 6.4]])
path(plus, 2, .2, [pads['J1', 'A6'], [12.25, 6.4]])
via(plus, 12.25, 6.4)
path(plus, 1, .2, [[12.25, 6.4], [12.25, 8.05], pads['U9', '1'], pads['U9', '6']])
path(minus, 2, .2, [pads['J1', 'A7'], [11.75004, 8.6], [12.7508, 8.6]])
path(minus, 2, .2, [pads['J1', 'B7'], [12.7508, 8.6], [15.7, 8.6], [15.8, 8.7]])
via(minus, 15.8, 8.7)
path(minus, 1, .2, [[15.8, 8.7], [15.10234, 8.7], pads['U9', '3'], pads['U9', '4']])

# Main pair stays on B; A remains the reference except at existing interruptions.
path(plus, 1, .3, [pads['U9', '6'], [13.05052, 14.45052], [13.1, 14.5]])
via(plus, 13.1, 14.5)
path(plus, 2, .3, [[13.1, 14.5], [13.1, 14.750538], [12.5, 14.750538],
                  [1.67, 25.580538], [1.67, 75.67], [2.6, 76.6], pads['R16', '1']])
path(minus, 1, .3, [pads['U9', '4'], [14.95044, 12.59956], [14.95, 12.6]])
via(minus, 14.95, 12.6)
path(minus, 2, .3, [[14.95, 12.6], [14.45, 13.1], [13.5, 13.1],
                   [1.21, 25.39], [1.21, 76.81], [2.4, 78], pads['R15', '1']])

path(minus + '_MCU', 2, .2, [pads['R15', '2'], [4.6, 78], [5.1, 78.5]])
via(minus + '_MCU', 5.1, 78.5)
path(minus + '_MCU', 1, .2, [[5.1, 78.5], [3.2906, 78.5], pads['U1', '13']])
path(plus + '_MCU', 2, .2, [pads['R16', '2'], [5.1, 77.15]])
via(plus + '_MCU', 5.1, 77.15)
path(plus + '_MCU', 1, .2, [[5.1, 77.15], [3.2918, 77.15], pads['U1', '14']])

out = P / 'snapshots/main-usb-route-plan-r1.json'
assert not out.exists()
out.write_text(json.dumps(plan, indent=2))
print(json.dumps({'plan': str(out), 'lines': len(plan['lines']), 'vias': len(plan['vias'])}))
