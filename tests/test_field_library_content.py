"""Pinned facts for the field library content: each article exists and keeps its key values."""
import unittest

from veilbreaker.references import ARTICLES, by_slug

GUIDE_HEADINGS = ('Symptom', 'Checks', 'What it means', 'In Veilbreaker', 'Escalate')


class ContentCase(unittest.TestCase):
    def assert_fragments(self, expected, group=None):
        for slug, fragments in expected.items():
            with self.subTest(article=slug):
                article = by_slug(slug)
                if group is not None:
                    self.assertEqual(article.group, group)
                body = article.body.casefold()
                for fragment in fragments:
                    self.assertIn(fragment.casefold(), body, fragment)
                if slug.startswith('troubleshooting-'):
                    for heading in GUIDE_HEADINGS:
                        self.assertIn(f'<h3>{heading}</h3>'.casefold(), body)


class RFContentTests(ContentCase):
    def test_rf_content(self):
        self.assert_fragments({
            'frequency-wavelength-and-band-names': ('299.792458 / f (MHz)', 'HF', '3–30 MHz', 'VHF', '30–300 MHz', 'UHF',
                                                    '300 MHz–3 GHz', 'SHF', 'veilbreaker://tool/wavelength'),
            'antennas-gain-beamwidth-and-polarization': ('dBi = dBd + 2.15', 'beamwidth', 'polarization'),
            'coax-cables-and-connectors': ('velocity factor', 'datasheet', 'N-type', 'SMA', 'RP-SMA'),
            'vswr-return-loss-and-matching': ('2:1', '9.54 dB', '11.1%', '1.5:1', '4%'),
            'path-loss-and-fade-margin': ('32.44', '20 log10', '6 dB', 'fade margin'),
            'troubleshooting-interference-and-noise': ('noise floor', 'Spectrum', 'veilbreaker://result/Spectrum'),
            'rf-power-and-decibels': ('0 dBm = 1 mW', '30 dBm = 1 W', 'dBW = dBm − 30', 'ITU-R P.525'),
        }, 'RF fundamentals')

    def test_interference_guide_is_receive_side(self):
        body = by_slug('troubleshooting-interference-and-noise').body.casefold()
        for word in ('transmit', 'jam'):
            self.assertNotIn(word, body)

    def test_rf_new_articles_are_reviewed(self):
        for article in ARTICLES:
            if article.group == 'RF fundamentals' and article.slug not in (
                    'rf-power-and-decibels', 'propagation-fresnel-obstacles-and-materials',
                    'rf-thermal-noise-and-receiver-noise-figure'):
                self.assertEqual(article.reviewed, '2026-12-21', article.slug)


class CellularWifiContentTests(ContentCase):
    def test_cellular_content(self):
        self.assert_fragments({
            'troubleshooting-cellular-strong-signal-but-slow': ('SINR', 'RSRQ', 'veilbreaker://tool/signal_guide'),
            'troubleshooting-cellular-no-service': ('SIM', 'APN', 'registration'),
            'troubleshooting-cellular-modem-not-detected': ('veilbreaker modem drivers', 'veilbreaker://configuration/Readiness'),
            'wireless-measurements-rssi-rsrp-rsrq-and-sinr': ('−140 to −44 dBm', 'modem-specific', 'recheck before operational use',
                                                             'No single universal threshold'),
        }, 'Cellular')

    def test_bundled_band_article_is_rendered_from_data(self):
        from veilbreaker.cell_visibility import channel_plan
        plan = channel_plan()
        article = by_slug('cellular-bands-in-bundled-data')
        self.assertEqual(article.group, 'Cellular')
        self.assertIn(plan['version'], article.body)
        self.assertIn(plan['source'], article.body)
        self.assertIn('veilbreaker://tool/cell_channel', article.body)
        for row in plan['ranges']:
            prefix = 'B' if row['radio'] == 'LTE' else 'n'
            self.assertIn(f"<td>{prefix}{row['band']}</td><td>{row['min']}–{row['max']}</td>", article.body)

    def test_wifi_content(self):
        self.assert_fragments({
            'wi-fi-channels-and-widths': ('1, 6 and 11', 'DFS', '5925–7125 MHz', 'preferred scanning channels',
                                          'veilbreaker://tool/wifi_channels'),
            'wi-fi-generations-and-standards': ('802.11n', '802.11ac', '802.11ax', '802.11be', 'Wi-Fi 6E'),
            'troubleshooting-wi-fi-connected-but-slow': (),
            'troubleshooting-wi-fi-drops-and-roaming': ('BSSID',),
        }, 'Wi-Fi')


class SatelliteSdrContentTests(ContentCase):
    def test_satellite_content(self):
        self.assert_fragments({
            'starlink-terminal-basics': ('obstruction', '192.168.100.1', 'veilbreaker://configuration/Starlink'),
            'troubleshooting-starlink-obstructed-or-dropping': ('Starlink support',),
            'troubleshooting-starlink-high-latency': (),
            'gnss-basics-for-surveys': ('1575.42 MHz', 'HDOP', 'multipath', '3D fix', 'veilbreaker://result/Location'),
        }, 'Satellite and GNSS')

    def test_sdr_content(self):
        self.assert_fragments({
            'sdr-basics-sample-rate-gain-and-overload': ('sample rate', 'DC', 'overload', 'LNA', 'VGA'),
            'hackrf-one-receive-use': ('1 MHz to 6 GHz', '20 Msps', '8-bit', 'half-duplex', '−5 dBm',
                                       'recheck before operational use', 'veilbreaker://configuration/HackRF',
                                       'receive only'),
            'reading-a-spectrum-display': ('median', 'maximum', 'noise floor', 'veilbreaker://result/Spectrum'),
            'troubleshooting-sdr-not-found': ('udev', 'Zadig', 'WinUSB', 'veilbreaker://configuration/Readiness'),
        }, 'SDR')


class NetworkingPowerFieldContentTests(ContentCase):
    def test_networking_content(self):
        self.assert_fragments({
            'tcp-throughput-window-bdp-and-loss': ('1.22', 'Mathis', 'veilbreaker://tool/tcp_window_rate'),
            'latency-jitter-and-packet-loss': ('jitter', 'percentile'),
            'troubleshooting-network-layer-by-layer': ('link', 'gateway', 'DNS', 'MTU', 'veilbreaker://tool/subnet'),
            'common-ports-for-field-diagnostics': ('53', '67', '123', '443', '5201', '9200'),
        }, 'Networking')

    def test_power_fiber_content(self):
        self.assert_fragments({
            'fiber-connectors-and-inspection': ('LC', 'SC', 'APC', 'UPC', 'green', 'blue', 'inspect', '1310', '1550', '850'),
            'field-power-batteries-and-runtime': ('Wh = Ah × V', 'LiFePO4', '3.2 V', 'veilbreaker://tool/battery_runtime'),
        }, 'Power and fiber')

    def test_field_procedure_content(self):
        self.assert_fragments({
            'evidence-first-field-method': ('one variable', 'repeat', 'veilbreaker://workspace/Evidence'),
            'site-survey-checklist': ('veilbreaker://workspace/Surveys',),
            'glossary-of-units-and-abbreviations': ('dBm', 'dBi', 'EIRP', 'RSRP', 'MTU', 'HDOP'),
        }, 'Field procedures')


if __name__ == '__main__':
    unittest.main()
