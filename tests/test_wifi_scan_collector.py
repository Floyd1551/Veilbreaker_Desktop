import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from veilbreaker import core, readiness, survey, survey_metrics, wifi_scan

FIXTURES = Path(__file__).parent / 'fixtures' / 'wifi_scan'


def fixture(name):
    return (FIXTURES / name).read_text(encoding='utf-8')


def result(stdout, returncode=0, timed_out=False):
    return core.CommandResult(argv=[], returncode=returncode, stdout=stdout, stderr='', elapsed_s=0.1, timed_out=timed_out)


class WiFiScanCollectorTests(unittest.TestCase):
    def collect(self, system, stdout, returncode=0, connected=None):
        with patch('platform.system', return_value=system), \
             patch.object(core, 'command_exists', return_value=True), \
             patch.object(core, 'run_command', return_value=result(stdout, returncode)) as run:
            out = wifi_scan.WiFiScanCollector(connected).collect()
        return out, run

    def test_windows_collect_metrics_and_note(self):
        (metrics, notes), run = self.collect('Windows', fixture('netsh-win11.txt'), connected=('2.4 GHz', 6))
        self.assertEqual(run.call_args[0][0], ['netsh', 'wlan', 'show', 'networks', 'mode=bssid'])
        self.assertEqual(metrics['wifi_scan_ap_count'], 3)
        self.assertEqual(metrics['wifi_scan']['source'], 'windows_netsh_bssid')
        self.assertEqual(metrics['wifi_scan_busiest_channel_aps'], 1)
        self.assertEqual(metrics['wifi_scan_connected_channel_aps'], 1)  # channel 3 overlaps 6
        self.assertEqual([a['signal_pct'] for a in metrics['wifi_scan']['aps']], [88.0, 70.0, 40.0])
        self.assertIn('headline', metrics['wifi_scan']['summary'])
        self.assertTrue(any('most recent scan' in note for note in notes))

    def test_connected_channel_metric_absent_when_unknown(self):
        (metrics, _notes), _run = self.collect('Windows', fixture('netsh-win11.txt'))
        self.assertNotIn('wifi_scan_connected_channel_aps', metrics)

    def test_localized_output_leaves_metrics_unknown(self):
        (metrics, notes), _run = self.collect('Windows', fixture('netsh-german.txt'))
        self.assertEqual(metrics, {})
        self.assertTrue(any('not recognised' in note for note in notes))

    def test_permission_denied_note(self):
        (metrics, notes), _run = self.collect('Windows', fixture('netsh-location-denied.txt'), returncode=1)
        self.assertEqual(metrics, {})
        self.assertTrue(any('location permission' in note for note in notes))

    def test_linux_uses_nmcli(self):
        (metrics, _notes), run = self.collect('Linux', fixture('nmcli-terse.txt'))
        self.assertEqual(run.call_args[0][0][:3], ['nmcli', '-t', '-f'])
        self.assertIn('--rescan', run.call_args[0][0])
        self.assertEqual(metrics['wifi_scan']['source'], 'linux_nmcli')
        self.assertEqual(metrics['wifi_scan_ap_count'], 4)

    def test_other_platform_note(self):
        with patch('platform.system', return_value='Darwin'):
            metrics, notes = wifi_scan.WiFiScanCollector().collect()
        self.assertEqual(metrics, {})
        self.assertIn('not implemented for Darwin', notes[0])

    def test_ap_list_is_capped(self):
        lines = '\n'.join(f'Net:AA\\:BB\\:CC\\:00\\:{i // 256:02X}\\:{i % 256:02X}:6:2437 MHz:{i % 100}:WPA2: '
                          for i in range(250))
        (metrics, _notes), _run = self.collect('Linux', lines)
        self.assertEqual(len(metrics['wifi_scan']['aps']), 200)
        self.assertEqual(metrics['wifi_scan_ap_count'], 250)

    def test_engine_busy_channel_finding(self):
        report = core.ProfessionalVeilbreakerEngine().analyze({'wifi_scan_connected_channel_aps': 6})
        finding = next(f for f in report.findings if f.finding_id == 'WIFI-SCAN-001')
        self.assertIn('6 other access points', finding.observation)
        self.assertIn('not a measurement of airtime', finding.interpretation)

    def test_engine_silent_below_threshold(self):
        report = core.ProfessionalVeilbreakerEngine().analyze({'wifi_scan_connected_channel_aps': 4})
        self.assertNotIn('WIFI-SCAN-001', [f.finding_id for f in report.findings])

    def test_run_option_collects(self):
        with tempfile.TemporaryDirectory() as folder:
            app = core.VeilbreakerApplication(core.AppConfig(data_dir=folder))
            seen = {}

            def fake_init(collector, connected=None, connected_bssid=None):
                seen['connected'] = connected

            try:
                with patch.object(app, 'collect_passive',
                                  return_value=({'wifi_channel': 6, 'wifi_radio_type': '802.11n'}, [])), \
                     patch.object(wifi_scan.WiFiScanCollector, '__init__', fake_init), \
                     patch.object(wifi_scan.WiFiScanCollector, 'collect',
                                  return_value=({'wifi_scan_ap_count': 2, 'wifi_scan': {'aps': []}}, [])):
                    out = app.run(wifi_scan=True)
            finally:
                app.close()
            self.assertEqual(out.metrics['wifi_scan_ap_count'], 2)
            self.assertEqual(seen['connected'], ('2.4 GHz', 6))

    def test_old_session_options_without_new_flags_run(self):
        steps = survey.validate_steps([{'label': 'A', 'options': {'active': False}}])
        self.assertFalse(steps[0]['options']['wifi_scan'])
        with tempfile.TemporaryDirectory() as folder:
            app = core.VeilbreakerApplication(core.AppConfig(data_dir=folder))
            try:
                with patch.object(app, 'collect_passive', return_value=({}, [])):
                    legacy = {'active': False, 'cellular': False, 'guided': False, 'sdr': False,
                              'starlink': False, 'throughput': False}
                    app.run(**legacy)
            finally:
                app.close()

    def test_readiness_lists_scan_tool(self):
        with tempfile.TemporaryDirectory() as folder, patch('platform.system', return_value='Windows'):
            rows = readiness.check_selected(core.AppConfig(data_dir=folder), {'wifi_scan': True})['rows']
        items = [row['item'] for row in rows]
        self.assertIn('netsh', items)
        self.assertIn('Wi-Fi scan', items)

    def test_survey_metric_registered(self):
        self.assertEqual(survey_metrics.METRICS['wifi_scan_ap_count'], ('Nearby access points', 'APs'))


if __name__ == '__main__':
    unittest.main()
