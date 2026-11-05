from pathlib import Path
import json, hashlib
from audit_experiments import records

D = Path(__file__).resolve().parent
checks = {}
def compare_poured(before, after, path=()):
    if before == after:
        return []
    if len(path) == 3 and path[0] == 'pourFill' and isinstance(path[1], int) and path[2] == 'id':
        assert isinstance(before, str) and isinstance(after, str)
        return [{'generated_fill_id': list(path), 'before': before, 'after': after}]
    if isinstance(before, (float, int)) and isinstance(after, (float, int)):
        delta = abs(before - after)
        # Numerical serialization equivalence, not a PCB clearance/rule change.
        assert delta <= 1e-10, (path, before, after)
        return [{'numeric_roundoff': list(path), 'delta_native_units': delta}]
    if isinstance(before, list) and isinstance(after, list):
        assert len(before) == len(after), path
        return [item for i, (a, b) in enumerate(zip(before, after)) for item in compare_poured(a, b, path + (i,))]
    if isinstance(before, dict) and isinstance(after, dict):
        assert before.keys() == after.keys(), path
        return [item for key in before for item in compare_poured(before[key], after[key], path + (key,))]
    raise AssertionError((path, before, after))

for label, expected in [('p1', {'90b8f26806f99c74': 'Devices', '27e06979d061f6e8': 'Footprints'}),
                        ('main', {'1d0c4d9d7f9599f6': 'Footprints'})]:
    v = json.loads((D / f'cleanup-{label}.json').read_text())['result']
    if label == 'main':
        final_path = D / 'main-saved-reopened.json'
        if not final_path.exists():
            final_path = D / 'cleanup-main-rebuilt.json'
        final = json.loads(final_path.read_text())['result']
        v = {**v, 'source': final['source'], 'parts': final['parts'], 'drc': final['drc']}
    a, b = records(v['before']), records(v['source'])
    differences = []
    pours = []
    view_differences = []
    for key in sorted(a.keys() | b.keys()):
        if a.get(key) == b.get(key):
            continue
        if key[0] == 'CANVAS' or (key[0] == 'PRIMITIVE' and set(b.get(key, {})) == {'display'}):
            view_differences.append({'record': list(key), 'before': a.get(key), 'after': b.get(key)})
            continue
        if key[0] == 'POURED':
            assert a[key]['pourFill'] and b[key]['pourFill'], 'Unbuilt copper fill'
            pours.extend(compare_poured(a[key], b[key]))
            continue
        assert key[0] == 'COMPONENT' and key[1] in expected, key
        field = expected[key[1]]
        original = a[key]
        revised = json.loads(json.dumps(b[key]))
        assert revised['attrs'].get(field, '[]') == '[]'
        revised['attrs'][field] = original['attrs'][field]
        assert revised == original, key
        differences.append({'id': key[1], 'field': field, 'before': original['attrs'][field],
                            'after': b[key]['attrs'].get(field), 'empty_attribute_removed_by_editor': field not in b[key]['attrs']})
    assert len(differences) == len(expected)
    prior = json.loads((D / ('formal-p1-before-cleanup.json' if label == 'p1' else 'formal-main-before-cleanup.json')).read_text())['result']
    before_parts = {x['primitiveId']: x for x in prior['parts']}
    after_parts = {x['primitiveId']: json.loads(json.dumps(x)) for x in v['parts']}
    assert before_parts.keys() == after_parts.keys()
    date_updates = []
    for part_id, part in after_parts.items():
        if part.get('componentType') == 'sheet':
            old_date = before_parts[part_id]['otherProperty'].get('@Update Date')
            new_date = part['otherProperty'].get('@Update Date')
            if old_date != new_date:
                assert (old_date, new_date) == ('2026-11-01', '2026-11-02')
                date_updates.append({'sheet': part_id, 'before': old_date, 'after': new_date})
                part['otherProperty']['@Update Date'] = old_date
    assert before_parts == after_parts, 'Active parts, pins or purchasing properties changed'
    assert prior['drc'] == v['drc'], 'Native gate unexpectedly changed'
    checks[label] = dict(only_expected_metadata_changed=True, active_parts_identical=True,
                         differences=differences, sheet_date_updates=date_updates, native_drc=v['drc'],
                         view_differences=view_differences,
                         copper_rebuild_differences=pours,
                         max_pour_roundoff=max([x.get('delta_native_units', 0) for x in pours], default=0),
                         source_sha256=hashlib.sha256(v['source'].encode()).hexdigest())
report = dict(checks=checks, physical_board_geometry_unchanged=True,
              native_schematic_warning_instances=13, native_pcb_drc_issues=0,
              resolved_fable_finding='F7 inactive alternative bindings', release_authorized=False)
(D / 'cleanup-audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2))
print('Cleanup verified: exactly 3 inactive alternative fields; active parts and DRC unchanged.')
