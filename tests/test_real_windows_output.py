"""Anonymized netsh and tracert output captured on a Windows 11 PC (2026-12-22).

SSID, BSSID and ISP router addresses were replaced; spacing and trailing blanks are as captured.
"""
import unittest
from pathlib import Path
from unittest.mock import patch

from veilbreaker import core, path_trace, wifi_scan
from veilbreaker.core import PingResult

FIX = Path(__file__).parent / 'fixtures'


def cmd(stdout):
    return core.CommandResult(argv=[], returncode=0, stdout=stdout, stderr='', elapsed_s=1.0)


class RealWindowsOutputTests(unittest.TestCase):
    def test_single_network_scan_parses(self):
        aps = wifi_scan.parse_netsh_bssids((FIX / 'wifi_scan' / 'netsh-win11-single.txt').read_text(encoding='utf-8'))
        self.assertEqual(len(aps), 1)
        self.assertEqual((aps[0]['ssid'], aps[0]['channel'], aps[0]['band'], aps[0]['signal_pct']),
                         ('ExampleNet', 36, '5 GHz', 96.0))

    def test_single_network_headline_is_singular(self):
        text = (FIX / 'wifi_scan' / 'netsh-win11-single.txt').read_text(encoding='utf-8')
        with patch('platform.system', return_value='Windows'), \
             patch.object(core, 'command_exists', return_value=True), \
             patch.object(core, 'run_command', return_value=cmd(text)):
            metrics, _ = wifi_scan.WiFiScanCollector(None, '02:00:5e:10:00:01').collect()
        headline = metrics['wifi_scan']['summary']['headline']
        self.assertIn('1 access point on 1 network is in range.', headline)
        self.assertIn('shared with or overlapped by 0 others.', headline)
        self.assertNotIn('1 access points', headline)
        self.assertEqual(metrics['wifi_scan_connected_channel_aps'], 0)

    def test_one_other_is_singular(self):
        aps = [{'ssid': 'A', 'bssid': '02:00:00:00:00:01', 'signal_pct': 90.0, 'channel': 1, 'band': '2.4 GHz'},
               {'ssid': 'B', 'bssid': '02:00:00:00:00:02', 'signal_pct': 50.0, 'channel': 11, 'band': '2.4 GHz'},
               {'ssid': 'B', 'bssid': '02:00:00:00:00:03', 'signal_pct': 40.0, 'channel': 3, 'band': '2.4 GHz'}]
        summary = wifi_scan.scan_summary(aps, wifi_scan.channel_congestion(aps), connected=('2.4 GHz', 1))
        self.assertIn('3 access points on 2 networks are in range.', summary['headline'])
        self.assertIn('overlapped by 1 other.', summary['headline'])

    def test_silent_hops_are_not_counted_as_clean(self):
        text = (FIX / 'path_trace' / 'tracert-win11-silent-hops.txt').read_text(encoding='utf-8')
        with patch('platform.system', return_value='Windows'), \
             patch.object(core, 'command_exists', return_value=True), \
             patch.object(core, 'run_command', return_value=cmd(text)), \
             patch.object(path_trace, 'ping_hop', return_value=(PingResult(True, 10, 10, 0.0, 12, 12, 13, 0.4), 'reported')):
            metrics, notes = path_trace.PathTraceCollector('8.8.8.8').collect()
        trace = metrics['path_trace']
        self.assertTrue(trace['destination_reached'])
        self.assertEqual(metrics['path_trace_hops'], 13)
        self.assertEqual([r['hop'] for r in trace['rows'] if r['address'] is None], [5, 6, 7, 8, 9])
        self.assertEqual(trace['onset']['kind'], 'none')
        self.assertEqual(trace['summary']['headline'],
                         'No sustained loss on the 8 hops that answered, to 8.8.8.8. 5 hops did not answer the trace.')
        self.assertEqual(metrics['path_trace_destination_loss_pct'], 0.0)

    def test_all_hops_answering_keeps_short_headline(self):
        rows = [{'hop': 1, 'address': '192.168.1.1', 'loss_pct': 0.0}, {'hop': 2, 'address': '8.8.8.8', 'loss_pct': 0.0}]
        s = path_trace.trace_summary(rows, {'kind': 'none'}, '8.8.8.8', True)
        self.assertEqual(s['headline'], 'No sustained loss on 2 hops to 8.8.8.8.')

    def test_one_silent_hop_is_singular(self):
        rows = [{'hop': 1, 'address': '192.168.1.1', 'loss_pct': 0.0}, {'hop': 2, 'address': None, 'loss_pct': None},
                {'hop': 3, 'address': '8.8.8.8', 'loss_pct': 0.0}]
        s = path_trace.trace_summary(rows, {'kind': 'none'}, '8.8.8.8', True)
        self.assertEqual(s['headline'], 'No sustained loss on the 2 hops that answered, to 8.8.8.8. 1 hop did not answer the trace.')


if __name__ == '__main__':
    unittest.main()
