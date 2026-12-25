"""Pinned facts for the field library content: each article exists and keeps its key values."""
import unittest

from veilbreaker.references import ARTICLES, by_slug

ENVIRONMENT_ARTICLES = ('propagation-absorption-reflection-diffraction-and-scattering', 'multipath-and-fading',
                        'body-foliage-and-moisture-losses')
# Reviewed 2026-12-23 outside the environmental-effect set; tested in test_radar_tools.
DECEMBER_23_ARTICLES = ('mmwave-presence-radar', 'surveying-other-wireless-bands', 'noaa-weather-radio', 'bluetooth-low-energy-advertising')
WIRELESS_ARTICLES = {'surveying-other-wireless-bands': 'not proof of absence', 'noaa-weather-radio': '162.400',
                     'bluetooth-low-energy-advertising': 'passive'}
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
                    'rf-thermal-noise-and-receiver-noise-figure', *ENVIRONMENT_ARTICLES, *DECEMBER_23_ARTICLES):
                self.assertEqual(article.reviewed, '2026-12-21', article.slug)


class WirelessSurveyArticleTests(ContentCase):
    def test_structure_and_key_fragment(self):
        for slug, fragment in WIRELESS_ARTICLES.items():
            article = by_slug(slug)
            with self.subTest(slug=slug):
                self.assertEqual((article.group, article.reviewed), ('RF fundamentals', '2026-12-23'))
                for heading in ('What you can observe', 'What you can measure', 'Assumptions to state', 'Practical next test',
                                'In Veilbreaker', 'Limitations', 'Sources'):
                    self.assertIn(heading, article.body)
                self.assertIn(fragment, article.body)
                self.assertNotIn('absent', article.body.casefold().replace('not proof of absence', ''))

    def test_titles_and_links(self):
        self.assertEqual(by_slug('surveying-other-wireless-bands').title, 'Surveying other wireless bands')
        self.assertEqual(by_slug('noaa-weather-radio').title, 'NOAA Weather Radio')
        self.assertEqual(by_slug('bluetooth-low-energy-advertising').title, 'Bluetooth Low Energy advertising')
        self.assertIn('veilbreaker://result/Band%20activity', by_slug('surveying-other-wireless-bands').body)
        self.assertIn('veilbreaker://result/Nearby%20Bluetooth', by_slug('bluetooth-low-energy-advertising').body)
        self.assertIn('veilbreaker://configuration/Offline%20data', by_slug('noaa-weather-radio').body)


class EnvironmentalEffectReferenceTests(ContentCase):
    """V1_FIELD_PLATFORM phase C: observe, measure, assumptions, next test, source and date."""

    def test_each_article_follows_the_phase_c_structure(self):
        for slug in ENVIRONMENT_ARTICLES:
            article = by_slug(slug)
            with self.subTest(slug=slug):
                self.assertEqual((article.group, article.reviewed), ('RF fundamentals', '2026-12-23'))
                body = article.body.casefold()
                for part in ('what you can observe', 'what you can measure', 'next test', 'in veilbreaker',
                             'limitations', 'sources'):
                    self.assertIn(part, body)

    def test_worked_values(self):
        self.assert_fragments({
            'propagation-absorption-reflection-diffraction-and-scattering': (
                'λ / (8 sin ψ)', '30.8 cm', '9.0 cm', '3.7 cm', '6.9 + 20 log10', '11.7 dB', '15.5 dB', '18.9 dB',
                '6.0 dB', 'ITU-R P.526', 'none is a universal penalty'),
            'multipath-and-fading': ('21.4 cm', '6.2 cm', '2.6 cm', '17.1 m', '9.5%', '11 Hz', '70 Hz', '240 m', '1.4 km',
                                     'about 36 samples'),
            'body-foliage-and-moisture-losses': ('0.45 × f<sup>0.284</sup> × d', '1.33 × f<sup>0.284</sup> × d<sup>0.588</sup>',
                                                 '5.8 dB', '9.9 dB', '17.0 dB', '230 MHz–95 GHz', 'facing away', 'Moisture'),
        }, group='RF fundamentals')

    def test_observation_workflow_is_referenced(self):
        for slug in ENVIRONMENT_ARTICLES:
            with self.subTest(slug=slug):
                self.assertIn('observation', by_slug(slug).body)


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
                                       'recheck before operational use', 'veilbreaker://configuration/Spectrum%20receivers',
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


class DeepenedReferenceTests(ContentCase):
    """Worked examples and field tables added on 2026-12-23. Values were computed, not copied."""

    def test_networking_depth(self):
        self.assert_fragments({
            'ipv4-cidr-and-ipv6-address-charts': ('255.255.255.192', '100.64.0.0/10', '169.254.0.0/16', 'RFC 6598',
                                                  'fe80::/10', '64:ff9b::/96', '192.168.10.64/26', '.65–.126'),
            'ethernet-frame-mtu-and-wire-time': ('123.04', '1.2304', '94.93%', '1,488,095', '1522', '1542'),
            'networking-dhcp-dns-mtu-and-test-sequence': ('169.254', 'ping -f -l 1472', 'ping -M do -s 1472', 'nslookup',
                                                          'Discover, Offer, Request',
                                                          'veilbreaker://reference/path-trace-finding-where-loss-begins'),
        }, 'Networking')

    def test_power_fiber_depth(self):
        self.assert_fragments({
            'poe-power-source-and-powered-device': ('71.3 W', '0.35² × 20 = 2.45 W', '0.6² × 12.5 = 4.5 W', 'Class 8'),
            'fiber-optics-loss-and-power-budget': ('3.5 dB/km', '0.75 dB', '0.3 dB', '3.1 dB', '2.55 dB', '1550 nm'),
        }, 'Power and fiber')

    def test_rf_depth(self):
        self.assert_fragments({
            'propagation-fresnel-obstacles-and-materials': ('17.32', '8.04 m', '4.82 m', '12.74', '0.37 m', '13.25 m',
                                                            'veilbreaker://reference/terrain-path-assessment-and-line-of-sight'),
            'rf-thermal-noise-and-receiver-noise-figure': ('1.18 dB', '4.18 dB', '−86 dBm', 'F1 + (F2 − 1)/G1'),
        }, 'RF fundamentals')

    def test_cellular_depth(self):
        self.assert_fragments({
            'cellular-channel-numbering': ('739.0 MHz', '2600.55 MHz', '3489.42 MHz', 'n77', '66436', '68586'),
            'serving-cell-matching-and-the-cell-reference': (
                'reference match', 'not found', 'conflicting references', 'incomplete identity',
                'unsupported technology', 'reference unavailable', '54632', 'MCC 310',
                'Cell references / assess path…', 'veilbreaker://configuration/Offline%20data'),
        }, 'Cellular')

    def test_worked_channel_examples_match_the_inspector(self):
        from veilbreaker.cell_channel_tools import inspect_channel, lte_earfcn_to_mhz, nr_arfcn_to_mhz
        self.assertEqual(lte_earfcn_to_mhz(12, 5110), 739.0)
        self.assertEqual(nr_arfcn_to_mhz(520110), 2600.55)
        self.assertEqual(nr_arfcn_to_mhz(632628), 3489.42)
        self.assertEqual(inspect_channel('NR', 632628)['bands'], (77, 78))

    def test_matching_statuses_named_in_the_article_exist_in_code(self):
        from pathlib import Path
        import veilbreaker.cell_matching as matching
        source = Path(matching.__file__).read_text(encoding='utf-8')
        for status in ('reference match', 'not found', 'conflicting references', 'incomplete identity',
                       'unsupported technology', 'reference unavailable'):
            self.assertIn(f"'{status}'", source)

    def test_field_procedure_depth(self):
        self.assert_fragments({
            'survey-coverage-ap-identity-and-das': ('BSSID', 'interpolat', 'same device'),
            'terrain-path-assessment-and-line-of-sight': (
                'k = 4/3', 'sampled terrain obstructed', 'no sampled terrain obstruction', 'selected clearance met',
                'insufficient clearance', 'unknown frequency', 'incomplete', 'bare-earth', '100 km',
                'Assess selected path…'),
            'evidence-integrity-and-verification': ('evidence-manifest.json', 'Integrity mismatch',
                                                    'does not authenticate the author', 'veilbreaker verify',
                                                    'Verify evidence ZIP…', 'SHA-256'),
        })

    def test_terrain_statuses_named_in_the_article_exist_in_code(self):
        from veilbreaker.terrain_profile import assess_profile
        clear = assess_profile([0, 500, 1000], [100, 100, 100], 10, 10, 5800, 4 / 3)
        blocked = assess_profile([0, 500, 1000], [100, 140, 100], 10, 10, None, 1.0)
        gap = assess_profile([0, 500, 1000], [100, None, 100], 10, 10)
        self.assertEqual((clear['status'], clear['fresnel_status']), ('no sampled terrain obstruction', 'selected clearance met'))
        self.assertEqual((blocked['status'], blocked['fresnel_status']), ('sampled terrain obstructed', 'unknown frequency'))
        self.assertEqual(gap['status'], 'incomplete')
