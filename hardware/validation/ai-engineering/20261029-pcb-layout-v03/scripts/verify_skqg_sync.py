"""Verify SKQG footprint replacement against saved/reopened native evidence."""
import collections, datetime, json, pathlib
P = pathlib.Path(__file__).resolve().parents[1]
def read(name): return json.loads((P/'snapshots'/name).read_text())['result']
a, b = read('skqg-detour-reopened-readback.json'), read('skqg-final-main-readback.json')
old = {d['component']['designator']: d for d in a['devices']}
new = {d['component']['designator']: d for d in b['devices']}
assert old.keys() == new.keys() and len(new) == 56
for ref, dev in new.items():
    assert {v['padNumber']:v['net'] for v in old[ref]['pads']} == {v['padNumber']:v['net'] for v in dev['pads']}
    for k in ('x','y','rotation','layer'): assert old[ref]['component'][k] == dev['component'][k]
    if not ref.startswith('SW'): assert old[ref]['pads'] == dev['pads'], ref
s0, s1 = read('r4-u8-ui-sync-readback.json'), read('r4-skqg-reopened-readback.json')
before, after = ({d['ref']:d for d in s['devices']} for s in (s0,s1))
assert before.keys() == after.keys()
assert all(before[r]['pins'] == after[r]['pins'] for r in before)
switches = []
for ref in ('SW1','SW2','SW3','SW4','SW5','SW6','SW7'):
    afe = ref in ('SW3','SW4')
    uuid = '00f8e6ff3db5d4dc' if afe else '1b8e367c1bf5a038'
    assert new[ref]['component']['footprint']['uuid'] == after[ref]['component']['footprint']['uuid'] == uuid
    fp = json.loads((P/'sources'/('footprint-SKQG-AFE-R1.json' if afe else 'footprint-SKQG-ABE-R1.json')).read_text())
    assert fp['header']['uuid'] == uuid
    pads = [v for h,v in fp['records'] if h['type']=='PAD']
    regions = [v for h,v in fp['records'] if h['type']=='REGION']
    assert len(pads)==4 and len(regions)==2
    for v in pads:
        assert v['hole'] is None and v['layerId']==1
        assert abs(v['defaultPad']['width']*.0254-1.8)<1e-5
        assert abs(v['defaultPad']['height']*.0254-1.1)<1e-5
        assert abs(abs(v['centerX'])*.0254-3.1)<1e-5
        assert abs(abs(v['centerY'])*.0254-1.85)<1e-5
    switches.append({'ref':ref,'footprint':uuid,'pad_nets':{v['padNumber']:v['net'] for v in new[ref]['pads']}})
errors=[]
def visit(v):
    if isinstance(v,dict):
        if 'errorType' in v and 'errorObjType' in v: errors.append(v['errorType'])
        for x in v.values(): visit(x)
    elif isinstance(v,list):
        for x in v: visit(x)
visit(b['drc'])
report={'time':datetime.datetime.now().astimezone().isoformat(),'component_count':56,'pcb_pad_count':sum(len(v['pads']) for v in new.values()),'pcb_pad_net_and_pose_parity':True,'other_49_pad_geometries_unchanged':True,'schematic_pin_count':sum(len(v['pins']) for v in after.values()),'schematic_pin_properties_unchanged':True,'switches':switches,'pcb_drc':dict(collections.Counter(errors)),'schematic_drc':s1['drc'],'schematic_full_drc_passed':s1['passed'],'limited_checks_passed':True,'manufacturing_release':False}
(P/'reports/SKQG-schematic-PCB-parity.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps({k:v for k,v in report.items() if k not in ('switches','schematic_drc')},ensure_ascii=False))
