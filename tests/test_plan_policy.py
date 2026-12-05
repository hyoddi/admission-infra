#!/usr/bin/env python3
"""Synthetic unit tests only. These are NOT a live Terraform plan or deployment."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / 'terraform/policies/check_plan.py'
spec = importlib.util.spec_from_file_location('project_policy', FILE)
policy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(policy)


def fixture():
    resources = [{'address': 'cloudstack_firewall.ssh', 'mode': 'managed', 'type': 'cloudstack_firewall',
                  'values': {'rule': [{'protocol': 'tcp', 'ports': ['2201', '2202', '2210', '2211', '2230'],
                                      'cidr_list': ['10.0.0.10/32']}]}}]
    resources.extend({'address': a, 'mode': 'managed', 'type': 'cloudstack_instance',
                      'values': {'root_disk_size': 20}} for a in sorted(policy.VM_ADDRESSES))
    return {'format_version': '1.2', 'terraform_version': 'SYNTHETIC_TEST_FIXTURE',
            'planned_values': {'root_module': {'resources': resources}},
            'variables': {'api_key': {'value': 'SYNTHETIC_SECRET_MUST_NOT_BE_EXPORTED'}},
            '_fixture_notice': 'Handwritten unit-test data; not Terraform output'}


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.doc = fixture()

    def resources(self):
        return policy.desired_resources(self.doc)

    def rules(self):
        return self.resources()[policy.FIREWALL_ADDRESS]['values']['rule']

    def assert_denied(self, code):
        result = policy.evaluate(self.doc)
        self.assertFalse(result['passed'])
        self.assertIn(code, {v['policy'] for v in result['violations']})

    def test_approved_project_passes(self):
        result = policy.evaluate(self.doc)
        self.assertTrue(result['passed'])
        self.assertEqual(result['checked_vm_count'], 5)

    def test_world_ipv4_ssh_rejected(self):
        self.rules()[0]['cidr_list'] = ['0.0.0.0/0']
        self.assert_denied('P001')

    def test_world_ipv6_ssh_rejected(self):
        self.rules()[0]['cidr_list'] = ['::/0']
        self.assert_denied('P001')

    def test_overbroad_management_subnet_rejected(self):
        self.rules()[0]['cidr_list'] = ['10.0.0.0/24']
        self.assert_denied('P001')

    def test_empty_sources_not_treated_as_safe(self):
        self.rules()[0]['cidr_list'] = []
        self.assert_denied('P001')

    def test_ranged_ssh_ports_rejected(self):
        self.rules()[0].update(ports=['2200-2240'], cidr_list=['0.0.0.0/0'])
        self.assert_denied('P001')

    def test_public_web_rule_not_confused_with_ssh(self):
        self.rules().append({'protocol': 'tcp', 'ports': ['80', '443'], 'cidr_list': ['0.0.0.0/0']})
        self.assertTrue(policy.evaluate(self.doc)['passed'])

    def test_disk_above_boundary_rejected(self):
        self.resources()['cloudstack_instance.app01']['values']['root_disk_size'] = 21
        self.assert_denied('P002')

    def test_zero_disk_rejected(self):
        self.resources()['cloudstack_instance.app01']['values']['root_disk_size'] = 0
        self.assert_denied('P002')

    def test_missing_disk_rejected(self):
        self.resources()['cloudstack_instance.app01']['values'].pop('root_disk_size')
        self.assert_denied('P002')

    def test_unknown_after_attribute_rejected(self):
        self.doc['resource_changes'] = [{'address': 'cloudstack_instance.app01',
                                       'change': {'after_unknown': {'root_disk_size': True}}}]
        self.assert_denied('P002')

    def test_unknown_rules_rejected(self):
        self.doc['resource_changes'] = [{'address': 'cloudstack_firewall.ssh',
                                       'change': {'after_unknown': {'rule': True}}}]
        self.assert_denied('P001')

    def test_targeted_or_empty_plan_cannot_pass(self):
        self.doc['planned_values']['root_module']['resources'] = []
        with self.assertRaises(policy.InvalidPlan):
            policy.evaluate(self.doc)

    def test_errored_plan_cannot_pass(self):
        self.doc['errored'] = True
        with self.assertRaises(policy.InvalidPlan):
            policy.evaluate(self.doc)

    def test_nested_child_module_is_also_checked(self):
        self.doc['planned_values']['root_module']['child_modules'] = [
            {'resources': [{'address': 'module.extra.cloudstack_instance.large', 'mode': 'managed',
                            'type': 'cloudstack_instance', 'values': {'root_disk_size': 40}}]}]
        self.assert_denied('P002')

    def test_export_does_not_include_provider_variables(self):
        exported = policy.export_input(self.doc, 'test-hash')
        text = json.dumps(exported)
        self.assertNotIn('SYNTHETIC_SECRET', text)
        self.assertNotIn('variables', exported)
        self.assertEqual(policy.evaluate(exported), policy.evaluate(self.doc))

    def test_cli_exit_codes_and_negative_exercises(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            source = folder / 'synthetic.json'
            source.write_text(json.dumps(self.doc))
            args = [sys.executable, str(FILE), str(source), '--output', str(folder / 'result.json'),
                    '--evidence-kind', 'synthetic_fixture', '--exercise']
            self.assertEqual(subprocess.run(args, capture_output=True).returncode, 0)
            self.assertTrue(json.loads((folder / 'result.json').read_text())['passed'])
            self.assertFalse(json.loads((folder / 'world-open-ssh.result.json').read_text())['passed'])
            self.assertFalse(json.loads((folder / 'oversized-root-disk.result.json').read_text())['passed'])
            self.rules()[0]['cidr_list'] = ['0.0.0.0/0']
            source.write_text(json.dumps(self.doc))
            self.assertEqual(subprocess.run(args[:-1], capture_output=True).returncode, 2)
            source.write_text('{}')
            self.assertEqual(subprocess.run(args[:-1], capture_output=True).returncode, 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
