"""Starlink collector behaviour with SYNTHETIC grpcurl output and stubbed backends.

These check that missing tools, unreachable terminals, malformed or incomplete
status and inferred state are reported honestly. They are not terminal
qualification (see docs/hardware-support.md).
"""
import json
import unittest
from unittest.mock import patch

from veilbreaker import core
from veilbreaker.core import CommandResult, StarlinkCollector, StarlinkConfig

DISH_STATUS = {
    'dishGetStatus': {
        'deviceInfo': {'id': 'ut-synthetic', 'hardwareVersion': 'rev4', 'softwareVersion': 'synthetic'},
        'deviceState': {'uptimeS': '3600'},
        'popPingDropRate': 0.01,
        'popPingLatencyMs': 38.5,
        'obstructionStats': {'fractionObstructed': 0.004},
        'alerts': {'roaming': False},
    }
}


def collector(**overrides):
    config = StarlinkConfig(enabled=True, backend='grpcurl', timeout_s=0.5)
    for key, value in overrides.items():
        setattr(config, key, value)
    return StarlinkCollector(config)


def grpcurl(result):
    return patch.multiple('veilbreaker.core', command_exists=lambda name: name == 'grpcurl',
                          run_command=lambda argv, timeout: result)


def analyze(metrics):
    return core.ProfessionalVeilbreakerEngine().analyze(metrics)


class StarlinkStateTests(unittest.TestCase):
    def test_reported_connected_state_is_registered(self):
        status = json.loads(json.dumps(DISH_STATUS))
        status['dishGetStatus']['state'] = 'CONNECTED'
        with grpcurl(CommandResult([], 0, json.dumps(status), '', 0.1)):
            metrics, notes = collector().collect()
        self.assertEqual(metrics['starlink_state'], 'CONNECTED')
        self.assertIs(metrics['satellite_registered'], True)
        self.assertEqual(metrics['starlink_state_basis'], 'reported')

    def test_dish_status_without_outage_is_inferred_connected_and_labelled(self):
        with grpcurl(CommandResult([], 0, json.dumps(DISH_STATUS), '', 0.1)):
            metrics, notes = collector().collect()
        self.assertEqual(metrics['starlink_state'], 'CONNECTED')
        self.assertEqual(metrics['starlink_state_basis'], 'inferred_no_outage')
        self.assertTrue(any('inferred' in n for n in notes), notes)

    def test_outage_cause_becomes_reported_state(self):
        status = json.loads(json.dumps(DISH_STATUS))
        status['dishGetStatus']['outage'] = {'cause': 'OBSTRUCTED'}
        with grpcurl(CommandResult([], 0, json.dumps(status), '', 0.1)):
            metrics, _ = collector().collect()
        self.assertEqual(metrics['starlink_state'], 'OBSTRUCTED')
        self.assertIs(metrics['satellite_registered'], False)
        self.assertEqual(metrics['starlink_state_basis'], 'reported_outage')

    def test_unrecognised_response_is_not_assumed_connected(self):
        with grpcurl(CommandResult([], 0, '{}', '', 0.1)):
            metrics, notes = collector().collect()
        self.assertEqual(metrics.get('starlink_state'), 'UNKNOWN')
        self.assertIsNone(metrics.get('satellite_registered'))
        self.assertTrue(any('not recognised' in n for n in notes), notes)

    def test_unknown_state_is_not_reported_as_unregistered(self):
        metrics = collector()._canonicalize({'pop_ping_latency_ms': 40}, backend='test')
        self.assertEqual(metrics['starlink_state'], 'UNKNOWN')
        self.assertIsNone(metrics['satellite_registered'])

    def test_unknown_state_does_not_raise_critical_registration_finding(self):
        metrics = collector()._canonicalize({'pop_ping_latency_ms': 40}, backend='test')
        report = analyze(metrics)
        self.assertNotIn('SAT-001', [f.finding_id for f in report.findings])

    def test_reported_non_connected_state_still_raises_findings(self):
        metrics = collector()._canonicalize({'state': 'SEARCHING'}, backend='test')
        self.assertIs(metrics['satellite_registered'], False)
        ids = [f.finding_id for f in analyze(metrics).findings]
        self.assertIn('SAT-001', ids)
        self.assertIn('STARLINK-001', ids)


class StarlinkFailureTests(unittest.TestCase):
    def test_missing_backends_fall_back_to_probe_only(self):
        with patch.multiple('veilbreaker.core', command_exists=lambda name: False), \
             patch('importlib.util.find_spec', return_value=None), \
             patch('socket.create_connection', side_effect=OSError(113, 'No route to host')):
            metrics, notes = collector(backend='auto').collect()
        self.assertEqual(metrics['starlink_management_reachable'], False)
        self.assertNotIn('satellite_registered', metrics)
        self.assertTrue(any('backend unavailable' in n for n in notes))
        self.assertTrue(any('No route to host' in n for n in notes))

    def test_unreachable_terminal_is_noted(self):
        failure = CommandResult([], 14, '', 'Failed to dial target host "192.168.100.1:9200": context deadline exceeded', 0.5)
        with grpcurl(failure):
            metrics, notes = collector().collect()
        self.assertEqual(metrics, {})
        self.assertTrue(any('context deadline exceeded' in n for n in notes), notes)

    def test_timeout_is_named(self):
        with grpcurl(CommandResult([], 124, '', '', 0.5, timed_out=True)):
            metrics, notes = collector().collect()
        self.assertEqual(metrics, {})
        self.assertTrue(any('timed out after 0.5 s' in n for n in notes), notes)

    def test_non_json_output_is_noted(self):
        with grpcurl(CommandResult([], 0, 'ERROR: unknown service', '', 0.1)):
            metrics, notes = collector().collect()
        self.assertEqual(metrics, {})
        self.assertTrue(any('non-JSON' in n for n in notes), notes)

    def test_python_backend_failure_falls_back_to_grpcurl(self):
        class BrokenModule:
            class ChannelContext:
                def __init__(self, target):
                    pass

                def close(self):
                    pass

            @staticmethod
            def status_data(context):
                raise RuntimeError('proto mismatch')
        status = json.loads(json.dumps(DISH_STATUS))
        status['dishGetStatus']['state'] = 'CONNECTED'
        import importlib
        real_import = importlib.import_module
        load = lambda name, *args: BrokenModule if name == 'starlink_grpc' else real_import(name, *args)
        with patch('importlib.util.find_spec', return_value=object()), \
             patch('importlib.import_module', side_effect=load), \
             grpcurl(CommandResult([], 0, json.dumps(status), '', 0.1)):
            metrics, notes = collector(backend='auto').collect()
        self.assertEqual(metrics['starlink_backend'], 'grpcurl-reflection')
        self.assertTrue(any('proto mismatch' in n for n in notes))
        self.assertTrue(any('Fell back to grpcurl' in n for n in notes))

    def test_location_is_not_collected_without_opt_in(self):
        metrics = collector()._canonicalize({'state': 'CONNECTED'}, location={'latitude': 1.0, 'longitude': 2.0})
        self.assertNotIn('starlink_lat', metrics)


if __name__ == '__main__':
    unittest.main()
