"""Pre-1.0 review blockers (docs/qualification/1.0-review-2026-12-25.md, wave 1)."""
import json
import tempfile
import unittest
from unittest.mock import patch

from veilbreaker import core


def finding_ids(metrics):
    return {f.finding_id for f in core.VeilbreakerLogicEngine().analyze(metrics).findings}


class UnknownYesNoValues(unittest.TestCase):
    """B-1: an unknown yes/no value stays unknown; it never becomes a measured 'no'."""

    def test_null_and_unknown_strings_are_not_false(self):
        normal = core.MetricNormalizer().normalize(
            {'modem_registered': None, 'gateway_reachable': 'unknown', 'sim_ready': 'n/a', 'dns_success': ''})
        for key in ('modem_registered', 'gateway_reachable', 'sim_ready', 'dns_success'):
            with self.subTest(key=key):
                self.assertIsNone(normal.get(key))

    def test_explicit_values_still_parse(self):
        normal = core.MetricNormalizer().normalize(
            {'modem_registered': 'no', 'gateway_reachable': 'false', 'sim_ready': 'READY', 'dns_success': 0,
             'apn_attached': True, 'gps_fix': 'down', 'ipv4_present': 1})
        self.assertEqual([normal[k] for k in ('modem_registered', 'gateway_reachable', 'sim_ready', 'dns_success',
                                              'apn_attached', 'gps_fix', 'ipv4_present')],
                         [False, False, True, False, True, False, True])

    def test_unknown_values_raise_no_critical_findings(self):
        ids = finding_ids({'modem_registered': None, 'gateway_reachable': 'unknown', 'rsrp': -90, 'sinr': 12})
        self.assertNotIn('CELL-REG-002', ids)
        self.assertNotIn('WAN-001', ids)
        self.assertIn('CELL-REG-002', finding_ids({'modem_registered': 'no'}))



BUSYBOX = """PING 192.0.2.1 (192.0.2.1): 56 data bytes
64 bytes from 192.0.2.1: seq=0 ttl=64 time=1.204 ms
64 bytes from 192.0.2.1: seq=1 ttl=64 time=1.100 ms

--- 192.0.2.1 ping statistics ---
2 packets transmitted, 2 packets received, 0% packet loss
round-trip min/avg/max = 1.100/1.152/1.204 ms
"""


class PingThatCannotRun(unittest.TestCase):
    """B-2: when ping cannot run, reachability is unknown and a note says why."""

    def collect(self, ping):
        config = core.AppConfig(public_ping_target='192.0.2.9', dns_test_host='')
        with patch.object(core, 'ping_host', side_effect=ping):
            return core.ActiveNetworkCollector(config, {'gateway_ip': '192.0.2.1'}).collect()

    def test_missing_ping_leaves_reachability_unknown(self):
        with patch.object(core, 'command_exists', return_value=False):
            result = core.ping_host('192.0.2.1')
        self.assertFalse(result.measured)
        metrics, notes = self.collect(lambda *a, **k: result)
        self.assertNotIn('gateway_reachable', metrics)
        self.assertNotIn('internet_reachable', metrics)
        self.assertTrue(any('could not run' in n for n in notes), notes)

    def test_permission_error_is_not_a_measurement(self):
        text = 'ping: socktype: SOCK_RAW\nping: socket: Operation not permitted\n'
        result = core._parse_ping_output(text, system='linux', returncode=2)
        self.assertFalse(result.measured)

    def test_total_loss_is_still_a_measurement(self):
        text = '--- 192.0.2.1 ping statistics ---\n5 packets transmitted, 0 received, 100% packet loss, time 4093ms\n'
        result = core._parse_ping_output(text, system='linux', returncode=1)
        self.assertTrue(result.measured)
        self.assertFalse(result.reachable)
        metrics, _ = self.collect(lambda *a, **k: result)
        self.assertIs(metrics['gateway_reachable'], False)

    def test_busybox_summary_is_read(self):
        result = core._parse_ping_output(BUSYBOX, system='linux', returncode=0)
        self.assertTrue(result.measured)
        self.assertTrue(result.reachable)
        self.assertEqual((result.transmitted, result.received, result.loss_pct), (2, 2, 0.0))
        self.assertEqual((result.min_ms, result.avg_ms, result.max_ms), (1.1, 1.152, 1.204))

    def test_windows_tool_failure_is_not_a_measurement(self):
        result = core._parse_ping_output('', system='windows', returncode=126)
        self.assertFalse(result.measured)
        lost = core._parse_ping_output('Request timed out.\nRequest timed out.\n', system='windows', returncode=1)
        self.assertTrue(lost.measured)
        self.assertFalse(lost.reachable)



class FinishedRunsAreNotRecovered(unittest.TestCase):
    """B-3: a finished run moved to Trash keeps its evidence when recovery runs."""

    def finished_run(self, folder):
        cfg = core.AppConfig(data_dir=folder)
        app = core.VeilbreakerApplication(cfg)
        try:
            with patch.object(app, 'collect_passive', return_value=({'host_os': 'test', 'rsrp': -90}, [])):
                result = app.run()
        finally:
            app.close()
        return cfg, result

    def test_checkpoint_is_marked_complete_after_save(self):
        with tempfile.TemporaryDirectory() as folder:
            cfg, result = self.finished_run(folder)
            state = json.loads((cfg.artifacts_dir / result.run_id / 'recovery.json').read_text(encoding='utf-8'))
            self.assertEqual(state['state'], 'complete')

    def test_trashed_run_with_a_running_checkpoint_is_left_alone(self):
        from veilbreaker import library
        from veilbreaker.recovery import recover_runs
        with tempfile.TemporaryDirectory() as folder:
            cfg, result = self.finished_run(folder)
            checkpoint = cfg.artifacts_dir / result.run_id / 'recovery.json'
            state = json.loads(checkpoint.read_text(encoding='utf-8'))
            state['state'] = 'running'   # a save that failed after the pack was written, or an older build
            checkpoint.write_text(json.dumps(state), encoding='utf-8')
            report = (cfg.artifacts_dir / result.run_id / 'report.json').read_bytes()
            entry = library.trash_run(cfg, result.run_id)
            with patch('veilbreaker.recovery.process_alive', return_value=False):
                outcome = recover_runs(cfg)
            self.assertEqual(outcome['recovered'], [])
            self.assertEqual((cfg.artifacts_dir / result.run_id / 'report.json').read_bytes(), report)
            library.restore_entry(cfg, entry)


if __name__ == '__main__':
    unittest.main()
