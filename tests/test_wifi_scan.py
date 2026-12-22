import unittest
from pathlib import Path

from veilbreaker import wifi_scan

FIXTURES = Path(__file__).parent / 'fixtures' / 'wifi_scan'


def fixture(name):
    return (FIXTURES / name).read_text(encoding='utf-8')


def ap(band, channel, signal=50.0, ssid='Net', bssid=None):
    ap.counter = getattr(ap, 'counter', 0) + 1
    return {'ssid': ssid, 'bssid': bssid or f'00:00:00:00:00:{ap.counter:02x}', 'signal_pct': signal,
            'channel': channel, 'band': band, 'band_source': 'reported' if band else None,
            'radio_type': None, 'authentication': None}


class WiFiScanParsingTests(unittest.TestCase):
    def test_netsh_aps_and_reported_band(self):
        aps = wifi_scan.parse_netsh_bssids(fixture('netsh-win11.txt'))
        self.assertEqual(len(aps), 3)
        self.assertEqual(aps[0]['bssid'], 'aa:bb:cc:00:00:01')
        self.assertEqual(aps[0]['ssid'], 'HomeNet')
        self.assertEqual((aps[0]['band'], aps[0]['band_source']), ('5 GHz', 'reported'))
        self.assertEqual(aps[0]['signal_pct'], 88.0)
        self.assertEqual(aps[0]['channel'], 36)
        self.assertEqual(aps[0]['authentication'], 'WPA2-Personal')
        self.assertEqual(aps[1]['ssid'], 'HomeNet')
        self.assertEqual(aps[2]['ssid'], '')
        self.assertEqual(aps[2]['radio_type'], '802.11n')

    def test_band_inference_rules(self):
        aps = {a['bssid']: a for a in wifi_scan.parse_netsh_bssids(fixture('netsh-win10-noband.txt'))}
        self.assertEqual((aps['aa:bb:cc:00:00:02']['band'], aps['aa:bb:cc:00:00:02']['band_source']),
                         ('2.4 GHz', 'inferred from channel'))                      # ch 6
        self.assertEqual((aps['aa:bb:cc:00:00:01']['band'], aps['aa:bb:cc:00:00:01']['band_source']),
                         ('5 GHz', 'inferred from channel'))                        # ch 36
        self.assertIsNone(aps['aa:bb:cc:00:00:04']['band'])                         # ch 1, 802.11ax: could be 6 GHz
        self.assertIsNone(aps['aa:bb:cc:00:00:04']['band_source'])
        self.assertEqual((aps['aa:bb:cc:00:00:05']['band'], aps['aa:bb:cc:00:00:05']['band_source']),
                         ('2.4 GHz', 'inferred from channel and radio type'))      # ch 1, 802.11n

    def test_infer_band_table(self):
        self.assertEqual(wifi_scan.infer_band(11, None), ('2.4 GHz', 'inferred from channel'))
        self.assertEqual(wifi_scan.infer_band(5, '802.11ax'), (None, None))
        self.assertEqual(wifi_scan.infer_band(149, '802.11ac'), ('5 GHz', 'inferred from channel and radio type'))
        self.assertEqual(wifi_scan.infer_band(149, '802.11ax'), (None, None))
        self.assertEqual(wifi_scan.infer_band(100, None), ('5 GHz', 'inferred from channel'))
        self.assertEqual(wifi_scan.infer_band(None, '802.11n'), (None, None))
        self.assertEqual(wifi_scan.infer_band(233, '802.11ax'), (None, None))

    def test_localized_netsh_is_unrecognised_not_empty(self):
        self.assertIsNone(wifi_scan.parse_netsh_bssids(fixture('netsh-german.txt')))

    def test_english_empty_list_is_recognised(self):
        text = 'Interface name : Wi-Fi\nThere are 0 networks currently visible.\n'
        self.assertEqual(wifi_scan.parse_netsh_bssids(text), [])

    def test_location_permission_message(self):
        note = wifi_scan.netsh_failure_note(fixture('netsh-location-denied.txt'))
        self.assertIn('location permission', note)
        self.assertIn('remain unknown', note)
        self.assertIsNone(wifi_scan.netsh_failure_note(fixture('netsh-win11.txt')))

    def test_nmcli_escaped_colons_and_frequency_band(self):
        aps = wifi_scan.parse_nmcli(fixture('nmcli-terse.txt'))
        self.assertEqual(len(aps), 4)
        self.assertEqual(aps[0]['bssid'], 'aa:bb:cc:00:00:01')
        self.assertEqual((aps[0]['band'], aps[0]['band_source']), ('5 GHz', 'reported'))
        self.assertEqual(aps[0]['frequency_mhz'], 5180)
        self.assertTrue(aps[0]['in_use'])
        self.assertFalse(aps[1]['in_use'])
        self.assertEqual(aps[2]['ssid'], '')
        self.assertIsNone(aps[2]['authentication'])
        self.assertEqual(aps[3]['ssid'], 'Lab:Net')
        self.assertEqual(aps[3]['band'], '6 GHz')


class WiFiScanAnalysisTests(unittest.TestCase):
    def test_congestion_counts_24ghz_overlap(self):
        aps = [ap('2.4 GHz', 1), ap('2.4 GHz', 3), ap('2.4 GHz', 6), ap('2.4 GHz', 6), ap('5 GHz', 36)]
        rows = {(r['band'], r['channel']): r for r in wifi_scan.channel_congestion(aps)}
        self.assertEqual(rows[('2.4 GHz', 6)]['aps'], 2)
        self.assertEqual(rows[('2.4 GHz', 6)]['overlapping_aps'], 1)  # channel 3
        self.assertEqual(rows[('2.4 GHz', 1)]['overlapping_aps'], 1)  # channel 3
        self.assertEqual(rows[('2.4 GHz', 3)]['overlapping_aps'], 3)  # channels 1, 6, 6
        self.assertEqual(rows[('5 GHz', 36)]['overlapping_aps'], 0)
        self.assertEqual([(r['band'], r['channel']) for r in wifi_scan.channel_congestion(aps)],
                         [('2.4 GHz', 1), ('2.4 GHz', 3), ('2.4 GHz', 6), ('5 GHz', 36)])

    def test_summary_plain_language_and_units(self):
        aps = [ap('2.4 GHz', 1), ap('2.4 GHz', 3), ap('2.4 GHz', 6), ap('2.4 GHz', 6), ap('5 GHz', 36)]
        s = wifi_scan.scan_summary(aps, wifi_scan.channel_congestion(aps), connected=('2.4 GHz', 6))
        self.assertEqual(s['connected_channel_aps'], 2)   # one other on 6 + one overlapping on 3
        self.assertEqual(s['busiest'], {'band': '2.4 GHz', 'channel': 6, 'aps': 2})
        self.assertIn('channel 6', s['headline'])
        self.assertNotIn('dBm', s['headline'])
        self.assertEqual(s['quietest_24'], 11)
        self.assertEqual(s['ap_count'], 5)
        self.assertIn('not dBm', s['next_step'])

    def test_busy_24_connection_suggests_quietest(self):
        aps = [ap('2.4 GHz', 6) for _ in range(6)] + [ap('2.4 GHz', 1)]
        s = wifi_scan.scan_summary(aps, wifi_scan.channel_congestion(aps), connected=('2.4 GHz', 6))
        self.assertEqual(s['connected_channel_aps'], 5)
        self.assertEqual(s['quietest_24'], 11)
        self.assertIn('channel 11', s['next_step'])

    def test_network_count_counts_hidden_per_bssid(self):
        aps = [ap('5 GHz', 36, ssid='A'), ap('5 GHz', 40, ssid='A'), ap('5 GHz', 44, ssid=''), ap('5 GHz', 48, ssid='')]
        s = wifi_scan.scan_summary(aps, wifi_scan.channel_congestion(aps))
        self.assertEqual(s['network_count'], 3)
        self.assertIsNone(s['connected_channel_aps'])
        self.assertIsNone(s['quietest_24'])

    def test_unknown_band_aps_are_counted_not_placed(self):
        aps = [ap(None, 1)]
        s = wifi_scan.scan_summary(aps, wifi_scan.channel_congestion(aps))
        self.assertEqual(s['unplaced'], 1)
        self.assertEqual(wifi_scan.channel_congestion(aps), [])
        self.assertIsNone(s['busiest'])

    def test_empty_scan_summary(self):
        s = wifi_scan.scan_summary([], [])
        self.assertEqual(s['ap_count'], 0)
        self.assertIn('No access points', s['headline'])


if __name__ == '__main__':
    unittest.main()
