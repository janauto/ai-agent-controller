"""Verify footprint revisions, C11 motion and preserved nets after reopen."""
import collections
import datetime
import json
from pathlib import Path

P = Path(__file__).resolve().parents[1]
def read(name): return json.loads((P/'snapshots'/name).read_text())['result']
old, new = read('imu-final-reopened-readback.json'), read('radius-r2-pcb-reopened-readback.json')
a, b = ({d['component']['designator']: d for d in r['devices']} for r in (old, new))
assert a.keys() == b.keys() and len(b) == 56
move = json.loads((P/'snapshots/power-footprint-fit-routing-plan-r2.json').read_text())['component_moves'][0]
for ref, d in b.items():
    assert {p['padNumber']: p['net'] for p in a[ref]['pads']} == {p['padNumber']: p['net'] for p in d['pads']}
    assert a[ref]['component']['component'] == d['component']['component']
    for key in ('x', 'y', 'rotation', 'layer'):
        expected = move['new_'+key+'_mil'] if ref == 'C11' and key in ('x', 'y') else a[ref]['component'][key]
        assert abs(expected-d['component'][key]) < .0001, (ref, key)
    if ref not in ('U4', 'U5', 'U6', 'U8', 'C11'):
        assert a[ref]['pads'] == d['pads'], ref

s0, s1 = read('r4-skqg-reopened-readback.json'), read('radius-r2-r4-reopened-readback.json')
sa, sb = ({d['ref']: d for d in r['devices']} for r in (s0, s1))
assert sa.keys() == sb.keys()
assert all(sa[ref]['pins'] == sb[ref]['pins'] for ref in sa)
expected = {'U4':'1ffe26dbb9a179e5', 'U5':'dcaef99926b915ab',
            'U6':'8a56f9ba59db6df1', 'U8':'585aaa85e41104e5'}
for ref, uuid in expected.items():
    assert b[ref]['component']['footprint']['uuid'] == sb[ref]['component']['footprint']['uuid'] == uuid

def routes(result):
    out = {}
    for line in result['source'].splitlines():
        if '||' not in line: continue
        h, body = line.split('||', 1); h = json.loads(h)
        if h['type'] in ('LINE', 'VIA'): out[(h['type'], h['id'])] = json.loads(body.rstrip('|'))
    return out
assert routes(read('power-footprints-r2-reopened-readback.json')) == routes(new)
errors = []
def visit(v):
    if isinstance(v, dict):
        if 'errorType' in v and 'errorObjType' in v: errors.append(v['errorType'])
        for x in v.values(): visit(x)
    elif isinstance(v, list):
        for x in v: visit(x)
visit(new['drc'])
counts = dict(collections.Counter(errors))
assert counts == {'Connection Error': 152}
report = {'time': datetime.datetime.now().astimezone().isoformat(),
          'component_count':56, 'pcb_pad_count':sum(len(d['pads']) for d in b.values()),
          'pcb_pad_net_parity':True, 'approved_pose_change':move,
          'other_51_pad_geometries_unchanged':True, 'part_identifiers_unchanged':True,
          'schematic_pin_count':sum(len(d['pins']) for d in sb.values()),
          'schematic_pin_properties_unchanged':True, 'footprints':expected,
          'radius_revision_tracks_and_vias_unchanged':True,
          'pcb_drc':counts, 'schematic_drc':s1['drc'],
          'schematic_full_drc_passed':s1['passed'], 'limited_checks_passed':True,
          'manufacturing_release':False}
(P/'reports/power-footprints-schematic-PCB-parity.json').write_text(json.dumps(report, ensure_ascii=False, indent=2))
print(json.dumps({k:v for k,v in report.items() if k!='schematic_drc'}, ensure_ascii=False))
