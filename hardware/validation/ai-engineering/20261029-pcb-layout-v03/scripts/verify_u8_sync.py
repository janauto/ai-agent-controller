import collections, json, pathlib
P = pathlib.Path(__file__).resolve().parents[1]
def read(name):
    return json.loads((P / 'snapshots' / name).read_text())['result']
def norm(v):
    if isinstance(v, float): return round(v, 8)
    if isinstance(v, dict): return {k: norm(x) for k, x in v.items()}
    if isinstance(v, list): return [norm(x) for x in v]
    return v
a, b = read('control-routes-reopened-readback.json'), read('u8-footprint-main-reopened-after-reload.json')
old = {x['component']['designator']: x for x in a['devices']}
new = {x['component']['designator']: x for x in b['devices']}
assert old.keys() == new.keys()
for ref in old:
    assert {p['padNumber']: p['net'] for p in old[ref]['pads']} == {p['padNumber']: p['net'] for p in new[ref]['pads']}
    for key in ['x', 'y', 'layer']:
        assert norm(old[ref]['component'][key]) == norm(new[ref]['component'][key])
    if ref != 'U8': assert norm(old[ref]['pads']) == norm(new[ref]['pads']), ref
assert new['U8']['component']['footprint']['uuid'] == 'e25c6ee053043d71'
native=json.loads((P/'sources/footprint-U8-R1.json').read_text())
native_pads=[p for h,p in native['records'] if h['type']=='PAD']
assert len(native_pads)==11 and all(p['hole'] is None and p['layerId']==1 for p in native_pads)
probe=json.loads((P/'reports/U8制造文件探针核验.json').read_text())
assert probe['limited_checks_passed'] and not probe['U8_through_holes_in_land_bbox']
api_hole_discrepancy=[{'pad':p['padNumber'],'reported_hole':p['hole']} for p in new['U8']['pads'] if p['hole'] is not None]
s0, s1 = read('r4-before-u8-footprint.json'), read('r4-u8-ui-sync-readback.json')
d0, d1 = ({x['ref']: x for x in s['devices']} for s in [s0, s1])
assert d0.keys() == d1.keys() and all(d0[r]['pins'] == d1[r]['pins'] for r in d0)
assert d1['U8']['component']['footprint']['uuid'] == 'e25c6ee053043d71'
errors = []
def visit(x):
    if isinstance(x, dict):
        if 'errorType' in x and 'errorObjType' in x: errors.append(x['errorType'])
        for v in x.values(): visit(v)
    elif isinstance(x, list):
        for v in x: visit(v)
visit(b['drc'])
report = {
    'component_count': len(new), 'pcb_pad_net_and_pose_parity': True,
    'other_55_components_pad_geometry_unchanged': True,
    'U8_new_land_geometry': 'footprint-U8-R1.json',
    'API_hole_getter_discrepancy':api_hole_discrepancy,
    'native_U8_holes':0,'actual_Gerber_drill_holes_at_U8':0,
    'manufacturing_probe_report':'U8制造文件探针核验.json',
    'pcb_drc': dict(collections.Counter(errors)),
    'schematic_pin_count': sum(len(v['pins']) for v in d1.values()),
    'schematic_pins_unchanged': True, 'schematic_and_pcb_footprint_match': True,
    'schematic_drc': s1['drc'], 'schematic_full_drc_passed': s1['passed'],
    'warning_reason': 'Custom TI land pattern differs from original supplier library footprint; ATTRMATCHCODE remains visible, not suppressed',
    'manufacturing_release': False,
}
(P / 'reports/U8原理图PCB一致性.json').write_text(json.dumps(report, ensure_ascii=False, indent=2))
print(json.dumps(report, ensure_ascii=False))
