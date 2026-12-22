"""Regression tests for the final-review findings on the field-capabilities branch."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import copy
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

from veilbreaker import core, path_trace, survey_metrics, wifi_scan
from veilbreaker.core import PingResult

FIX = Path(__file__).parent / 'fixtures'
KML = '{http://www.opengis.net/kml/2.2}'
GERMAN_PING = '''Ping wird ausgeführt für 10.0.0.1 mit 32 Bytes Daten:
Antwort von 10.0.0.1: Bytes=32 Zeit=9ms TTL=64
Zeitüberschreitung der Anforderung.
Antwort von 10.0.0.1: Bytes=32 Zeit=11ms TTL=64
Zeitüberschreitung der Anforderung.

Ping-Statistik für 10.0.0.1:
    Pakete: Gesendet = 4, Empfangen = 2, Verloren = 2
    (50% Verlust),
'''


def rows(losses, addresses=None):
    addresses = addresses or [f'10.0.0.{i}' for i in range(1, len(losses) + 1)]
    return [{'hop': i, 'address': a, 'loss_pct': loss} for i, (a, loss) in enumerate(zip(addresses, losses), 1)]


def cmd(stdout, returncode=0, timed_out=False):
    return core.CommandResult(argv=[], returncode=returncode, stdout=stdout, stderr='', elapsed_s=1.0,
                              timed_out=timed_out)


class PathTraceUnknownLossTests(unittest.TestCase):
    """C1/I7: unknown loss is never reported as 'no sustained loss'."""

    def test_no_known_loss_is_unknown(self):
        data = rows([None, None, None])
        onset = path_trace.loss_onset(data, True)
        self.assertEqual(onset['kind'], 'unknown')
        summary = path_trace.trace_summary(data, onset, '8.8.8.8', True)
        self.assertNotIn('No sustained loss', summary['headline'])
        self.assertIn('could not be measured', summary['headline'])

    def test_last_hop_unknown_is_unknown(self):
        data = rows([0, 0, None])
        self.assertEqual(path_trace.loss_onset(data, True)['kind'], 'unknown')

    def test_loss_only_at_last_hop_of_unreached_trace_is_unknown(self):
        data = rows([0, 0, 60])
        onset = path_trace.loss_onset(data, False)
        self.assertEqual(onset['kind'], 'unknown')
        self.assertIsNone(onset['onset_hop'])
        self.assertIn('hop 3', path_trace.trace_summary(data, onset, '8.8.8.8', False)['headline'])
        self.assertEqual(path_trace.loss_onset(data, True)['kind'], 'path')


class HopPingTests(unittest.TestCase):
    """C2: per-hop pings outlast full loss, and localized output still yields loss."""

    def run_ping(self, system, result):
        with patch('platform.system', return_value=system), \
             patch.object(core, 'command_exists', return_value=True), \
             patch.object(core, 'run_command', return_value=result) as run:
            out = path_trace.ping_hop('10.0.0.1')
        return out, run

    def test_timeout_covers_full_loss(self):
        for system in ('Windows', 'Linux'):
            with self.subTest(system=system):
                _out, run = self.run_ping(system, cmd(''))
                argv, timeout = run.call_args[0][0], run.call_args[0][1]
                wait_s = float(argv[argv.index('-w' if system == 'Windows' else '-W') + 1])
                wait_s = wait_s / 1000 if system == 'Windows' else wait_s
                self.assertGreaterEqual(timeout, path_trace.PING_COUNT * wait_s + 5)
                self.assertEqual(argv[-1], '10.0.0.1')

    def test_localized_windows_output_calculates_loss_when_finished(self):
        (ping, basis), _run = self.run_ping('Windows', cmd(GERMAN_PING.replace('Gesendet = 4', 'Gesendet = 10')
                                                             .replace('Pakete:', 'Pakete:'), returncode=0))
        self.assertEqual((ping.transmitted, ping.received), (path_trace.PING_COUNT, 2))
        self.assertEqual(ping.loss_pct, 80.0)
        self.assertEqual(basis, 'calculated from echo replies')

    def test_timed_out_ping_leaves_loss_unknown(self):
        (ping, basis), _run = self.run_ping('Windows', cmd(GERMAN_PING, returncode=1, timed_out=True))
        self.assertIsNone(ping.loss_pct)
        self.assertIsNone(basis)

    def test_english_summary_is_reported(self):
        text = 'Reply from 10.0.0.1: bytes=32 time=9ms TTL=64\n    Packets: Sent = 10, Received = 9, Lost = 1 (10% loss),\n'
        (ping, basis), _run = self.run_ping('Windows', cmd(text))
        self.assertEqual(ping.loss_pct, 10.0)
        self.assertEqual(basis, 'reported')

    def test_aggregate_keeps_basis(self):
        hops = [{'hop': 1, 'address': '10.0.0.1', 'rtts_ms': [1.0]}]
        out = path_trace.aggregate(hops, {'10.0.0.1': PingResult(True, 10, 8, 20.0)},
                                   {'10.0.0.1': 'calculated from echo replies'})
        self.assertEqual(out[0]['loss_basis'], 'calculated from echo replies')


class PathTraceCollectorReviewTests(unittest.TestCase):
    def collect(self, pings):
        text = (FIX / 'path_trace' / 'tracert-en.txt').read_text(encoding='utf-8')
        with patch('platform.system', return_value='Windows'), \
             patch.object(core, 'command_exists', return_value=True), \
             patch.object(core, 'run_command', return_value=cmd(text)), \
             patch.object(path_trace, 'ping_hop', side_effect=lambda a: pings(a)):
            return path_trace.PathTraceCollector('8.8.8.8').collect()

    def test_all_hop_loss_unknown_gives_no_onset_and_unknown_summary(self):
        metrics, _notes = self.collect(lambda a: (PingResult(False), None))
        self.assertNotIn('path_trace_loss_onset_hop', metrics)
        self.assertNotIn('path_trace_destination_loss_pct', metrics)
        self.assertEqual(metrics['path_trace']['onset']['kind'], 'unknown')
        self.assertNotIn('No sustained loss', metrics['path_trace']['summary']['headline'])

    def test_destination_loss_only_when_reached(self):
        text = 'Tracing route to 8.8.8.8 over a maximum of 20 hops\n  1  1 ms  1 ms  1 ms  10.0.0.1\n  2  *  *  *  Request timed out.\n'
        with patch('platform.system', return_value='Windows'), \
             patch.object(core, 'command_exists', return_value=True), \
             patch.object(core, 'run_command', return_value=cmd(text)), \
             patch.object(path_trace, 'ping_hop', return_value=(PingResult(True, 10, 10, 0.0), 'reported')):
            metrics, _notes = path_trace.PathTraceCollector('8.8.8.8').collect()
        self.assertFalse(metrics['path_trace']['destination_reached'])
        self.assertNotIn('path_trace_destination_loss_pct', metrics)

    def test_metric_label_names_destination(self):
        self.assertEqual(survey_metrics.METRICS['path_trace_destination_loss_pct'][0], 'Loss at destination')


class WiFiConnectedChannelTests(unittest.TestCase):
    """I1/I2: connected AP found in the scan; unknown busiest stays absent."""

    def collect(self, system, name, **kwargs):
        text = (FIX / 'wifi_scan' / name).read_text(encoding='utf-8')
        with patch('platform.system', return_value=system), \
             patch.object(core, 'command_exists', return_value=True), \
             patch.object(core, 'run_command', return_value=cmd(text)) as run:
            out = wifi_scan.WiFiScanCollector(**kwargs).collect()
        return out, run

    def test_linux_connected_from_in_use_row(self):
        (metrics, _notes), run = self.collect('Linux', 'nmcli-terse.txt')
        self.assertEqual(metrics['wifi_scan']['connected'], ['5 GHz', 36])
        self.assertIn('wifi_scan_connected_channel_aps', metrics)
        self.assertEqual(run.call_args[0][0][-2:], ['--rescan', 'no'])

    def test_windows_connected_from_bssid(self):
        (metrics, _notes), _run = self.collect('Windows', 'netsh-win11.txt', connected_bssid='AA:BB:CC:00:00:02')
        self.assertEqual(metrics['wifi_scan']['connected'], ['2.4 GHz', 6])
        self.assertIn('wifi_scan_connected_channel_aps', metrics)

    def test_busiest_absent_when_no_ap_placed(self):
        aps = [{'ssid': 'A', 'bssid': f'aa:00:00:00:00:0{i}', 'channel': 1, 'band': None, 'band_source': None,
                'signal_pct': 50.0, 'radio_type': '802.11ax', 'authentication': 'WPA2'} for i in (1, 2)]
        with patch('platform.system', return_value='Windows'), \
             patch.object(core, 'command_exists', return_value=True), \
             patch.object(core, 'run_command', return_value=cmd('x')), \
             patch.object(wifi_scan, 'netsh_failure_note', return_value=None), \
             patch.object(wifi_scan, 'parse_netsh_bssids', return_value=aps):
            metrics, _notes = wifi_scan.WiFiScanCollector().collect()
        self.assertEqual(metrics['wifi_scan_ap_count'], 2)
        self.assertNotIn('wifi_scan_busiest_channel_aps', metrics)

    def test_run_passes_connected_bssid(self):
        with tempfile.TemporaryDirectory() as folder:
            app = core.VeilbreakerApplication(core.AppConfig(data_dir=folder))
            seen = {}

            def fake_init(collector, connected=None, connected_bssid=None):
                seen['bssid'] = connected_bssid

            try:
                with patch.object(app, 'collect_passive', return_value=({'wifi_bssid': 'aa:bb:cc:00:00:02'}, [])), \
                     patch.object(wifi_scan.WiFiScanCollector, '__init__', fake_init), \
                     patch.object(wifi_scan.WiFiScanCollector, 'collect', return_value=({}, [])):
                    app.run(wifi_scan=True)
            finally:
                app.close()
        self.assertEqual(seen['bssid'], 'aa:bb:cc:00:00:02')


class SurveyNewFlagTests(unittest.TestCase):
    """I3/I4: the new flags work in the next-point banner and in visit comparison."""

    def test_banner_names_new_inputs(self):
        from veilbreaker.survey_flow_ui import point_inputs
        self.assertEqual(point_inputs({'wifi_scan': True, 'path_trace': True, 'active': False}),
                         'Nearby Wi-Fi, Path trace')
        self.assertEqual(point_inputs({'unknown_future': True}), 'unknown_future')
        self.assertEqual(point_inputs({}), 'Passive host observations')

    def test_old_visit_compares_with_new_visit(self):
        from veilbreaker.survey_compare import compare_visits
        old = {'survey_id': 'a', 'site_id': 'S', 'scenario': 'general', 'steps': [
            {'label': 'Roof', 'run_id': 'a-1', 'status': 'complete', 'metrics': {'latency_ms': 5.0},
             'options': {k: False for k in ('active', 'guided', 'cellular', 'starlink', 'sdr', 'throughput')}}]}
        new = copy.deepcopy(old)
        new['survey_id'] = 'b'
        new['steps'][0]['options'].update(wifi_scan=False, path_trace=False)
        new['steps'][0]['metrics'] = {'latency_ms': 7.0}
        row = compare_visits(old, new, True)['rows'][0]
        self.assertEqual(row['delta'], 2.0)
        new['steps'][0]['options']['path_trace'] = True
        self.assertIn('Test selections differ', compare_visits(old, new, True)['rows'][0]['notes'])


class MapExportReviewTests(unittest.TestCase):
    """I5/I6: questionable positions are labelled; KML descriptions are HTML-safe and well-formed."""

    def model(self, **location):
        from veilbreaker.map_data import build_map_data
        base = dict(status='available', latitude_deg=32.7, longitude_deg=-97.1, horizontal_accuracy_m=5,
                    fix_age_ms=1000, observation_id='o1', fix_utc='2026-12-22T10:00:00Z')
        model = build_map_data([dict(run_id='r1', label='Site\x01 A', locations=[dict(base, **location)])])
        model['run_metrics'] = {'r1': {'rsrp': -95}}
        model['run_context'] = {'r1': {'rsrp': {'sources': ['carrier_reported'], 'carrier': '<b>Evil</b>'}}}
        return model

    def test_mock_fix_is_not_measured(self):
        from veilbreaker import map_export
        model = self.model(mock=True)
        row = map_export.export_rows(model, [f['id'] for f in model['features']['features']])[0]
        self.assertNotEqual(row['position_kind'], 'measured')
        self.assertIn('mock', row['position_kind'].lower())

    def test_kml_description_is_html_escaped_and_wellformed(self):
        from veilbreaker import map_export
        model = self.model()
        with patch.object(map_export, 'provenance_label', return_value='carrier <b>Evil</b> <img src=http://x>'):
            rows = map_export.export_rows(model, [f['id'] for f in model['features']['features']])
        root = ET.fromstring(map_export.to_kml(rows, None, model))
        description = root.find(f'.//{KML}Placemark/{KML}description').text
        self.assertNotIn('<b>', description)
        self.assertNotIn('<img', description)
        self.assertIn('&lt;b&gt;Evil', description)
        self.assertIn('<br>', description)
        self.assertEqual(root.find(f'.//{KML}Placemark/{KML}name').text, 'Site A')


if __name__ == '__main__':
    unittest.main()
