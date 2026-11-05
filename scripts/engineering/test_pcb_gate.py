#!/usr/bin/env python3
"""Negative-control tests for the gate, using isolated synthetic evidence only."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import pcb_gate as gate


BASE = gate.PROJECT / "hardware/validation/ai-engineering/20261028-easyeda-poc/GPT准入准备"


class GateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.bundle = json.loads((BASE / '证据包.json').read_text())
        # Test files are separate from all real project evidence.
        for index, item in enumerate(self.bundle['inputs']):
            data = (gate.PROJECT / item['path']).read_bytes()
            name = f'input-{index}'
            (self.root / name).write_bytes(data)
            item['path'] = name
        self.bundle['reviews'] = {}

    def result(self):
        return gate.evaluate(self.bundle, self.root)

    def change(self, role, fn):
        item = next(i for i in self.bundle['inputs'] if i['role'] == role)
        path = self.root / item['path']
        data = json.loads(path.read_text())
        fn(data)
        path.write_text(json.dumps(data))
        item['sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()

    def test_observed_failures_are_blocking(self):
        r = self.result()
        self.assertEqual(r['layout_start'], 'BLOCKED')
        self.assertEqual(r['counts'], {'PASS': 4, 'FAIL': 5, 'UNKNOWN': 13})

    def test_tamper_without_updating_hash_blocks(self):
        item = self.bundle['inputs'][0]
        (self.root / item['path']).write_text('{}')
        r = self.result()
        self.assertEqual(r['rules'][0]['status'], 'FAIL')
        self.assertIsNone(r['input_digest'])

    def test_wrong_document_even_with_updated_hash_blocks(self):
        self.change('schematic', lambda d: d['result']['doc'].update(uuid='another-document'))
        self.assertEqual(self.result()['rules'][0]['status'], 'FAIL')

    def test_missing_required_input_cannot_remove_rule(self):
        self.bundle['inputs'] = [i for i in self.bundle['inputs'] if i['role'] != 'constraints']
        r = self.result()
        self.assertEqual(len(r['rules']), 22)
        self.assertEqual(r['layout_start'], 'BLOCKED')

    def test_review_with_no_artifact_does_not_pass(self):
        self.bundle['reviews']['M01'] = dict(status='PASS', reviewer='synthetic-test-reviewer',
                                            role='engineering_reviewer', input_digest=self.result()['input_digest'])
        row = next(r for r in self.result()['rules'] if r['id'] == 'M01')
        self.assertEqual(row['status'], 'UNKNOWN')

    def test_review_invalidated_by_requirement_change(self):
        def freeze(data):
            data['baseline_status'] = 'FROZEN'
            for item in data['requirements']:
                item.update(status='FROZEN', decision='SYNTHETIC TEST ONLY')
        self.change('requirements', freeze)
        digest = self.result()['input_digest']
        (self.root / 'test-review.txt').write_text('SYNTHETIC TEST ONLY')
        artifact = dict(path='test-review.txt', sha256=hashlib.sha256(b'SYNTHETIC TEST ONLY').hexdigest())
        self.bundle['reviews']['M01'] = dict(status='PASS', reviewer='synthetic-test-reviewer',
             role='engineering_reviewer', input_digest=digest, artifacts=[artifact])
        self.assertEqual(next(r for r in self.result()['rules'] if r['id'] == 'M01')['status'], 'PASS')
        self.change('requirements', lambda d: d.update(test_change='invalidate old evidence'))
        self.assertEqual(next(r for r in self.result()['rules'] if r['id'] == 'M01')['status'], 'UNKNOWN')

    def test_review_cannot_override_failed_drc(self):
        digest = self.result()['input_digest']
        (self.root / 'test-review.txt').write_text('SYNTHETIC TEST ONLY')
        artifact = dict(path='test-review.txt', sha256=hashlib.sha256(b'SYNTHETIC TEST ONLY').hexdigest())
        for rule in gate.MANUAL:
            self.bundle['reviews'][rule[0]] = dict(status='PASS', reviewer='synthetic-test-reviewer',
                 role='engineering_reviewer', input_digest=digest, artifacts=[artifact])
        r = self.result()
        self.assertEqual(next(row for row in r['rules'] if row['id'] == 'A04')['status'], 'FAIL')
        self.assertEqual(next(row for row in r['rules'] if row['id'] == 'M01')['status'], 'UNKNOWN')
        self.assertEqual(r['layout_start'], 'BLOCKED')
        self.assertFalse(r['final_release'])

    def test_empty_design_is_not_a_clean_design(self):
        self.change('schematic', lambda d: d['result']['netlist'].update(components={}))
        self.assertEqual(self.result()['layout_start'], 'BLOCKED')
        self.assertEqual(next(r for r in self.result()['rules'] if r['id'] == 'A02')['status'], 'FAIL')

    def test_artifact_mutation_invalidates_review(self):
        (self.root / 'test-review.txt').write_text('changed')
        self.bundle['reviews']['M01'] = dict(status='PASS', reviewer='synthetic-test-reviewer',
             role='engineering_reviewer', input_digest=self.result()['input_digest'],
             artifacts=[dict(path='test-review.txt', sha256=hashlib.sha256(b'original').hexdigest())])
        self.assertEqual(next(r for r in self.result()['rules'] if r['id'] == 'M01')['status'], 'UNKNOWN')

    def test_all_synthetic_checks_only_allow_review_not_release(self):
        # Deliberately synthetic inputs test the verdict path, not circuit validity.
        def synthetic_schematic(data):
            s = data['result']
            s['passed'], s['drc'] = True, []
            for device in s['devices']:
                for pin in device['pins']:
                    pin['pinType'] = 'Passive'
            for component in s['netlist']['components'].values():
                ref = component['props']['Designator']
                if ref == 'C9':
                    component['pinInfoMap']['1']['net'] = 'USB_VBUS_RAW'
                if ref == 'J2':
                    for pin, net in [('1', 'VBAT'), ('2', 'GND'), ('3', 'BAT_NTC')]:
                        component['pinInfoMap'][pin]['net'] = net
        self.change('schematic', synthetic_schematic)
        self.change('pcb', lambda d: d['result'].update(componentIds=['SYNTHETIC-TEST-ID']))
        def synthetic_requirements(data):
            data['baseline_status'] = 'FROZEN'
            for item in data['requirements']:
                item.update(status='FROZEN', decision='SYNTHETIC TEST ONLY')
        self.change('requirements', synthetic_requirements)
        def synthetic_constraints(data):
            data['status'] = 'FROZEN'
            for key in ('board_outline', 'stackup', 'copper_thickness_um', 'antenna_keepout',
                        'coordinate_system', 'connector_poses', 'max_component_heights'):
                data[key] = 'SYNTHETIC TEST ONLY'
            for case in data['power_cases']:
                case.update(inputs='SYNTHETIC', calculations='SYNTHETIC',
                            datasheet_locators='SYNTHETIC', verdict='PASS')
            data['net_classes'] = {'synthetic': {'fixture': 'SYNTHETIC TEST ONLY'}}
        self.change('constraints', synthetic_constraints)
        (self.root / 'test-review.txt').write_text('SYNTHETIC TEST ONLY')
        digest = self.result()['input_digest']
        for rule in gate.MANUAL:
            self.bundle['reviews'][rule[0]] = dict(status='PASS', reviewer='synthetic-test-reviewer',
                role='engineering_reviewer', input_digest=digest,
                artifacts=[dict(path='test-review.txt', sha256=hashlib.sha256(b'SYNTHETIC TEST ONLY').hexdigest())])
        r = self.result()
        self.assertEqual(r['layout_start'], 'READY_FOR_ENGINEERING_REVIEW')
        self.assertFalse(r['final_release'])
        self.assertEqual(r['pcb_output'], 'NOT_EVALUATED')


if __name__ == '__main__':
    unittest.main()
