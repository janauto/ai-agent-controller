"""Audit diagnostic experiments without treating a lower warning count as release."""
from pathlib import Path
import json, hashlib

D = Path(__file__).resolve().parent

def read(name):
    return json.loads((D / name).read_text())['result']

def records(source):
    out = {}
    for line in source.splitlines():
        if '||' not in line:
            continue
        hs, bs = line.split('||', 1)
        h = json.loads(hs)
        key = (h['type'], str(h.get('id', '')))
        if not bs.rstrip('|'):
            out.pop(key, None)
            continue
        if h['type'] != 'DOCHEAD':
            out[key] = json.loads(bs.rstrip('|'))
    return out

NAME_METADATA = {'Footprint', 'Release State', 'Original Footprint UUID', 'Engineering Land Revision'}

def digest(source):
    value = [[*key, body] for key, body in sorted(records(source).items())
             if not (key[0] == 'ATTR' and body.get('key') in NAME_METADATA)]
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()

cases = {}
for label, filename in {
    'E0_baseline': 'E0-copy-p1-ready.json',
    'E1_private_device_binding': 'E1-copy-result.json',
    'E2_generic_package_name': 'E2-after-timeout-readback.json',
    'E3_display_name_only': 'E3-copy-display-name.json',
    'E4_actual_catalog_footprint': 'E4-catalog-footprint-control.json',
    'E5_lowercase_catalog_name': 'E5-exact-name-control-result.json',
    'E5_exact_case_catalog_name': 'E5-uppercase-result.json',
    'E6_lowercase_explicit': 'E6-explicit-recovered.json',
}.items():
    v = read(filename)
    parts = v.get('parts', v.get('components', []))
    u8 = next(x for x in parts if x.get('designator') == 'U8')
    refs = [p['name'] for e in v['drc'] if e['rule'] == 'ATTRMATCHCODE' for p in e['primitives']]
    cases[label] = dict(file=filename, warning_instances=len(refs), warning_refs=refs,
                       u8_footprint=u8['footprint'], u8_mpn=u8['manufacturerId'],
                       supplier=u8['supplierId'], component_count=len(parts))

copies = {}
for filename in ['E2-generic-package-created.json', 'E5-exact-name-control-created.json',
                 'E6-lowercase-explicit-library.json']:
    v = read(filename)
    a, b = records(v['before']), records(v['after'])
    differences = []
    for key in sorted(a.keys() | b.keys()):
        if a.get(key) == b.get(key):
            continue
        old, new = a.get(key), b.get(key)
        assert key[0] == 'ATTR' and (new or old).get('key') in NAME_METADATA, key
        for body in [old, new]:
            if body:
                assert body['x'] is None and body['y'] is None
                assert not body.get('keyVisible') and not body.get('valueVisible')
        differences.append(dict(type=key[0], id=key[1], before=old, after=new))
    copies[filename] = dict(before_hash=digest(v['before']), after_hash=digest(v['after']),
                           metadata_differences=differences,
                           geometry_and_all_other_records_identical=digest(v['before']) == digest(v['after']))

assert all(c['geometry_and_all_other_records_identical'] for c in copies.values())
assert all(c['u8_mpn'] == 'TPS63001DRCR' and c['supplier'] == 'C28060' for c in cases.values())
assert cases['E0_baseline']['warning_instances'] == 13
assert cases['E5_exact_case_catalog_name']['warning_instances'] == 12
assert cases['E5_lowercase_catalog_name']['warning_instances'] == 13
assert cases['E6_lowercase_explicit']['warning_instances'] == 13
report = dict(cases=cases, footprint_copy_geometry=copies,
              result='U8 exact library name can clear the warning without geometry correction; diagnostic only',
              all_13_root_causes_proven=False, formal_board_changed=False,
              release_authorized=False, suppressed_rules=0)
(D / 'experiment-audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2))
print(json.dumps({'cases': {k: v['warning_instances'] for k, v in cases.items()},
                  'geometry_preserved': True, 'release_authorized': False}, indent=2))
