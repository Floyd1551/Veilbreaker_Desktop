"""Follow-ups to the minor findings deferred from the field-capabilities review."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import csv
import io
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from veilbreaker import core, map_export, path_trace, wifi_scan
from veilbreaker.core import PingResult

ROOT = Path(__file__).parents[1]
FIX = Path(__file__).parent / 'fixtures'


def cmd(stdout):
    return core.CommandResult(argv=[], returncode=0, stdout=stdout, stderr='', elapsed_s=1.0)


class FollowUpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_m1_timeout_keeps_partial_bytes_output(self):
        error = subprocess.TimeoutExpired(['traceroute'], 1, output=b' 1  10.0.0.1  1.0 ms\n', stderr=b'late')
        with patch('subprocess.run', side_effect=error):
            result = core.run_command(['traceroute', '-n', 'x'], 1)
        self.assertTrue(result.timed_out)
        self.assertIn('10.0.0.1', result.stdout)
        self.assertEqual(result.stderr, 'late')

    def test_m2_any_unit_after_a_number_is_read(self):
        chinese = path_trace._hop_line('  1    <1 毫秒    <1 毫秒    <1 毫秒 192.168.1.1')
        self.assertEqual(chinese['rtts_ms'], [0.5, 0.5, 0.5])
        mangled = path_trace._hop_line('  2     9 \u00ac\u0431     8 \u00ac\u0431    10 \u00ac\u0431  10.20.0.1')
        self.assertEqual((mangled['address'], mangled['rtts_ms']), ('10.20.0.1', [9.0, 8.0, 10.0]))
        attached = path_trace._hop_line('  3  12毫秒  *  13毫秒  10.0.0.3')
        self.assertEqual(attached['rtts_ms'], [12.0, None, 13.0])

    def test_m3_ipv6_zone_id_is_restricted(self):
        self.assertEqual(path_trace.valid_target('fe80::1%eth0'), 'fe80::1%eth0')
        for bad in ('fe80::1% & calc', 'fe80::1%a b', 'fe80::1%;x'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                path_trace.valid_target(bad)

    def test_m5_marker_not_duplicated_on_one_bin(self):
        from test_spectrum_traces_view import SpectrumTraceViewTests
        view = SpectrumTraceViewTests.loaded_view(self)
        view.add_marker(102.0)
        view.add_marker(102.0)
        self.assertEqual(len(view.markers), 1)

    def test_m6_csv_states_measurement_scope(self):
        from test_map_export import ids, model_fixture
        model = model_fixture()
        table = list(csv.DictReader(io.StringIO(map_export.to_csv(map_export.export_rows(model, ids(model))))))
        self.assertEqual(next(r for r in table if r['run_id'] == 'r1')['measurement_scope'], 'per run, not per point')
        self.assertEqual(next(r for r in table if r['run_id'] == 'r2')['measurement_scope'], '')

    def test_m7_sign_off_is_the_last_protocol_section(self):
        protocol = (ROOT / 'docs/qualification/field-acceptance-protocol-1.0.md').read_text(encoding='utf-8')
        headings = re.findall(r'^## (\d+)\. (.+)$', protocol, re.M)
        self.assertEqual([int(n) for n, _ in headings], sorted(int(n) for n, _ in headings))
        self.assertEqual(headings[-1][1], 'Sign-off')
        sheet = (ROOT / 'docs/qualification/field-acceptance-results-template.md').read_text(encoding='utf-8')
        self.assertIn('### 10. Field capabilities', sheet)

    def test_m8_ssid_text_does_not_trigger_permission_note(self):
        text = (FIX / 'wifi_scan' / 'netsh-win11.txt').read_text(encoding='utf-8')
        text = re.sub(r'(SSID 1 : ).*', r'\1Location Permission Cafe', text, count=1)
        self.assertIsNone(wifi_scan.netsh_failure_note(text))
        denied = (FIX / 'wifi_scan' / 'netsh-location-denied.txt').read_text(encoding='utf-8')
        self.assertIsNotNone(wifi_scan.netsh_failure_note(denied))

    def test_m9_metrics_table_points_to_sections(self):
        from veilbreaker.gui import MainWindow
        from veilbreaker.jobs import demo_payload
        with tempfile.TemporaryDirectory() as folder:
            window = MainWindow(core.AppConfig(data_dir=folder))
            payload = demo_payload()
            payload['metrics'] = dict(payload['metrics'], wifi_scan={'aps': [], 'congestion': [], 'summary': {}},
                                      path_trace={'rows': [], 'onset': {}, 'summary': {}})
            window.display_payload(payload)
            # Rows show titles since the 1.0 review (G-17); the raw key is in the tooltip.
            cells = {window.metrics.item(r, 0).toolTip().removeprefix('Key: '): window.metrics.item(r, 1).text()
                     for r in range(window.metrics.rowCount())}
            window.close()
        self.assertEqual(cells['wifi_scan'], 'Shown in the Nearby Wi-Fi section')
        self.assertEqual(cells['path_trace'], 'Shown in the Path trace section')

    def test_m10_cancel_after_trace_skips_hop_pings(self):
        text = (FIX / 'path_trace' / 'tracert-en.txt').read_text(encoding='utf-8')
        with patch('platform.system', return_value='Windows'), \
             patch.object(core, 'command_exists', return_value=True), \
             patch.object(core, 'run_command', return_value=cmd(text)), \
             patch.object(path_trace, 'ping_hop', return_value=(PingResult(True, 10, 10, 0.0), 'reported')) as ping:
            metrics, notes = path_trace.PathTraceCollector('8.8.8.8', cancelled=lambda: True).collect()
        ping.assert_not_called()
        self.assertTrue(any('Cancelled' in note for note in notes))
        self.assertEqual(metrics['path_trace']['onset']['kind'], 'unknown')

    def test_m10_run_passes_cancellation(self):
        with tempfile.TemporaryDirectory() as folder:
            app = core.VeilbreakerApplication(core.AppConfig(data_dir=folder))
            seen = {}

            def fake_init(collector, target, cancelled=None):
                seen['cancelled'] = cancelled

            stop = lambda: False
            try:
                with patch.object(app, 'collect_passive', return_value=({}, [])), \
                     patch.object(path_trace.PathTraceCollector, '__init__', fake_init), \
                     patch.object(path_trace.PathTraceCollector, 'collect', return_value=({}, [])):
                    app.run(path_trace=True, cancelled=stop)
            finally:
                app.close()
        self.assertIs(seen['cancelled'], stop)


if __name__ == '__main__':
    unittest.main()
