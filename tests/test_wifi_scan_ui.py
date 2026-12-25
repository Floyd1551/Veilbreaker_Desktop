import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import tempfile
import unittest
from pathlib import Path

from PySide6.QtWidgets import QApplication

from veilbreaker import core, wifi_scan
from veilbreaker.gui import MainWindow
from veilbreaker.jobs import demo_payload
from veilbreaker.references import by_slug
from veilbreaker.wifi_scan_ui import ChannelChart, WiFiScanPanel

FIXTURES = Path(__file__).parent / 'fixtures' / 'wifi_scan'


def scan_from(name, connected=None):
    aps = wifi_scan.parse_netsh_bssids((FIXTURES / name).read_text(encoding='utf-8'))
    congestion = wifi_scan.channel_congestion(aps)
    return {'source': 'windows_netsh_bssid', 'scanned_utc': '2026-12-22T10:00:00Z', 'aps': aps,
            'congestion': congestion, 'summary': wifi_scan.scan_summary(aps, congestion, connected),
            'connected': list(connected) if connected else None}


class WiFiScanUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_band_picker_hidden_without_a_scan(self):
        panel = WiFiScanPanel()
        panel.show_scan(None)
        self.assertTrue(panel.band.isHidden())
        panel.show_scan(scan_from('netsh-win11.txt'))
        self.assertFalse(panel.band.isHidden())

    def test_panel_empty_state(self):
        panel = WiFiScanPanel()
        panel.show_scan(None)
        self.assertEqual(panel.headline.text(), 'Not run. Select Nearby Wi-Fi under Run diagnostic, then run.')
        self.assertEqual(panel.table.rowCount(), 0)

    def test_panel_shows_headline_table_and_bands(self):
        panel = WiFiScanPanel()
        panel.show_scan(scan_from('netsh-win10-noband.txt'))
        self.assertIn('access points', panel.headline.text())
        self.assertIn('not dBm', panel.next_step.text())
        self.assertEqual(panel.table.rowCount(), 4)
        self.assertEqual([panel.band.itemText(i) for i in range(panel.band.count())], ['2.4 GHz', '5 GHz'])
        headers = [panel.table.horizontalHeaderItem(i).text() for i in range(panel.table.columnCount())]
        self.assertEqual(headers, ['Network', 'BSSID', 'Band', 'Band source', 'Channel', 'Signal quality %',
                                   'Radio', 'Security'])
        sources = {panel.table.item(r, 1).text(): panel.table.item(r, 3).text() for r in range(4)}
        self.assertEqual(sources['aa:bb:cc:00:00:02'], 'inferred from channel')
        self.assertEqual(sources['aa:bb:cc:00:00:04'], 'Not reported')
        bands = {panel.table.item(r, 1).text(): panel.table.item(r, 2).text() for r in range(4)}
        self.assertEqual(bands['aa:bb:cc:00:00:04'], 'Not reported')

    def test_hidden_network_label(self):
        panel = WiFiScanPanel()
        panel.show_scan(scan_from('netsh-win11.txt'))
        names = [panel.table.item(r, 0).text() for r in range(panel.table.rowCount())]
        self.assertIn('(hidden network)', names)

    def test_chart_rows_for_band(self):
        chart = ChannelChart()
        rows = [{'band': '2.4 GHz', 'channel': 1, 'aps': 2, 'overlapping_aps': 1, 'strongest_signal_pct': 50},
                {'band': '2.4 GHz', 'channel': 6, 'aps': 3, 'overlapping_aps': 0, 'strongest_signal_pct': 70},
                {'band': '5 GHz', 'channel': 36, 'aps': 1, 'overlapping_aps': 0, 'strongest_signal_pct': 80}]
        chart.set_rows(rows, '2.4 GHz', connected_channel=6)
        self.assertEqual(chart.bars(), [(1, 2, 1), (6, 3, 0)])
        self.assertIn('channel 6', chart.accessibleName())
        chart.resize(600, 260)
        chart.grab()

    def test_band_switch_updates_chart(self):
        panel = WiFiScanPanel()
        panel.show_scan(scan_from('netsh-win11.txt', connected=('2.4 GHz', 6)))
        panel.band.setCurrentText('5 GHz')
        self.assertEqual(panel.chart.bars(), [(36, 1, 0)])

    def test_result_section_and_collector_card_exist(self):
        with tempfile.TemporaryDirectory() as folder:
            window = MainWindow(core.AppConfig(data_dir=folder))
            self.assertIn('wifi_scan', window.flags)
            self.assertIn('Nearby Wi-Fi', [window.tabs.tabText(i) for i in range(window.tabs.count())])
            payload = demo_payload()
            payload['metrics'] = dict(payload['metrics'], wifi_scan=scan_from('netsh-win11.txt'))
            window.display_payload(payload)
            self.assertEqual(window.wifi_scan_panel.table.rowCount(), 3)
            window.flags['wifi_scan'].setChecked(True)
            self.assertIn('nearby Wi-Fi scan', window.run_plan.text())
            window.show_readiness_badges({'selected': ['wifi_scan'], 'rows': [
                {'item': 'netsh', 'state': 'Available'}, {'item': 'Wi-Fi scan', 'state': 'Untested'}]})
            self.assertEqual(window.collector_badges['wifi_scan'].text(), 'Connection untested')
            window.display_payload(demo_payload())
            self.assertIn('Not run', window.wifi_scan_panel.headline.text())
            window.close()

    def test_article_registered(self):
        article = by_slug('nearby-wi-fi-scan-reading-channel-congestion')
        self.assertIn('Reviewed 2026-12-22', article.body)
        self.assertIn('BSSID', article.keywords)


if __name__ == '__main__':
    unittest.main()
