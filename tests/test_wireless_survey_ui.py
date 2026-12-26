import csv
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtWidgets import QApplication, QCheckBox

from veilbreaker import core
from veilbreaker.wireless_profiles import PROFILES, channels

APP = QApplication.instance() or QApplication([])


def noaa_rows():
    rows = []
    for channel in channels(PROFILES['noaa']):
        busy = 50.0 if channel.name == 'WX3' else 0.0
        rows.append({'name': channel.name, 'centre_mhz': channel.centre_mhz, 'low_mhz': channel.low_mhz,
                     'high_mhz': channel.high_mhz, 'grid': channel.grid, 'busy_pct': busy,
                     'peak_excess_db': 20.0 if busy else 1.0, 'sweeps': 4, 'coverage': 'full',
                     'state': 'Active' if busy else 'Quiet in this capture'})
    return rows


def write_csv(folder):
    path = Path(folder) / 'hackrf_survey_noaa_162_163_abc.csv'
    lines = []
    for sweep in range(4):
        values = ', '.join('-60' if sweep % 2 == 0 and i in (94, 95, 96) else '-80' for i in range(200))
        lines.append(f'2026-12-23, 10:00:0{sweep}, 162000000, 163000000, 5000.00, 20, {values}')
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return path


def survey_result(csv_path, reference=True, position=True):
    noaa = [{'channel': r['name'], 'centre_mhz': r['centre_mhz'], 'state': 'Heard' if r['busy_pct'] else 'Not detected in this capture',
             'busy_pct': r['busy_pct'],
             'candidates': [{'call_sign': 'KEC61', 'site': 'Huntsville', 'distance_km': 18.3, 'bearing_deg': 90, 'power_w': 1000.0}]
             if r['busy_pct'] and reference and position else []} for r in noaa_rows()]
    return {'schema': 1, 'duration': 'standard', 'threshold_db': 10.0, 'floor_percentile': 20,
            'level_unit': 'relative dB (uncalibrated receiver)', 'noaa_reference': reference, 'position_known': position,
            'notes': ['Survey length: Standard (about 120 s with every profile selected); actual time is recorded per range.'],
            'profiles': [
                {'key': 'noaa', 'title': PROFILES['noaa'].title, 'status': 'complete', 'error': None, 'band_level_only': False,
                 'ranges': [{'min_mhz': 162, 'max_mhz': 163, 'bin_width_hz': 5000, 'sweeps': 4, 'elapsed_s': 1.0, 'csv': str(csv_path)}],
                 'channels': noaa_rows(), 'band_level': None, 'noaa': noaa},
                {'key': 'land_mobile', 'title': PROFILES['land_mobile'].title, 'status': 'complete', 'error': None,
                 'band_level_only': True,
                 'ranges': [{'min_mhz': 150, 'max_mhz': 174, 'bin_width_hz': 100000, 'sweeps': 4, 'elapsed_s': 1.0, 'csv': 'missing.csv'}],
                 'channels': [], 'band_level': {'busy_pct': 12.5, 'peak_excess_db': 31.2, 'sweeps': 4}, 'noaa': None},
            ]}


def ble_result():
    devices = [{'short_address': 'AC:23:3F:xx:xx:xx', 'address_type': 'random', 'random_address': True, 'name': 'Jesse phone',
                'company_ids': ['0x004C'], 'services': [], 'appearance': 64, 'tx_power': None, 'rssi_min': -70,
                'rssi_median': -65, 'rssi_max': -60, 'adverts': 3, 'first_s': 1.0, 'last_s': 5.0,
                'category': 'phone or computer', 'category_rule': 'appearance category 1'},
               {'short_address': '11:22:33:xx:xx:xx', 'address_type': None, 'random_address': None, 'name': None,
                'company_ids': [], 'services': ['0x181A'], 'appearance': None, 'tx_power': -4, 'rssi_min': -80,
                'rssi_median': -80, 'rssi_max': -80, 'adverts': 1, 'first_s': 2.0, 'last_s': 2.0,
                'category': 'sensor', 'category_rule': 'service 0x181A'}]
    return {'schema': 1, 'scan_seconds': 20, 'passive': True, 'device_count': 2, 'beacon_count': 0,
            'category_counts': {'phone or computer': 1, 'sensor': 1}, 'strongest_rssi_dbm': -60,
            'rssi_unit': 'dBm, adapter-reported, uncalibrated', 'devices': devices, 'notes': ['About 2 devices.']}


class BandActivityPanelTests(unittest.TestCase):
    def setUp(self):
        from veilbreaker.wireless_survey_ui import BandActivityPanel
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.csv = write_csv(self.folder)
        self.panel = BandActivityPanel()
        self.addCleanup(self.panel.deleteLater)

    def test_profile_picker_hidden_without_a_survey(self):
        self.panel.show_survey(None, None)
        self.assertTrue(self.panel.profile.isHidden())

    def test_empty(self):
        self.panel.show_survey(None, None)
        self.assertEqual(self.panel.headline.text(),
                         'No band survey in this run. Select Band survey in the run options; it needs a spectrum receiver.')
        self.assertEqual(self.panel.profile.count(), 0)

    def test_lists_profiles_and_noaa(self):
        self.panel.show_survey(survey_result(self.csv), self.folder)
        self.assertEqual([self.panel.profile.itemData(i) for i in range(self.panel.profile.count())], ['noaa', 'land_mobile'])
        self.panel.select_profile('noaa')
        self.assertEqual(self.panel.table.rowCount(), 7)
        self.assertFalse(self.panel.table.isHidden())
        self.assertEqual([self.panel.table.item(r, 0).text() for r in range(7)],
                         ['WX2', 'WX4', 'WX5', 'WX3', 'WX6', 'WX7', 'WX1'])
        self.assertEqual([s[2] for s in self.panel.chart.spans if s[3]], ['WX3'])
        card = self.panel.noaa_card.text()
        self.assertIn('WX3', card)
        self.assertIn('Heard', card)
        self.assertIn('KEC61', card)
        self.assertIn('candidate transmitter, not confirmed: Veilbreaker does not decode the station identification', card)
        self.assertNotIn('absent', card.lower())
        self.assertTrue(self.panel.chart.frequencies)
        self.assertIn('relative dB (uncalibrated)', self.panel.chart.axis_label)

    def test_noaa_without_reference_or_position(self):
        self.panel.show_survey(survey_result(self.csv, reference=False), self.folder)
        self.panel.select_profile('noaa')
        self.assertIn('Import a NOAA transmitter list in Configuration › Offline data to list candidate transmitters.',
                      self.panel.noaa_card.text())
        self.panel.show_survey(survey_result(self.csv, position=False), self.folder)
        self.panel.select_profile('noaa')
        self.assertIn('This run has no position, so no candidate transmitters are listed.', self.panel.noaa_card.text())

    def test_land_mobile_is_band_level_only(self):
        self.panel.show_survey(survey_result(self.csv), self.folder)
        self.panel.select_profile('land_mobile')
        self.assertTrue(self.panel.chart.isHidden())
        self.assertTrue(self.panel.table.isHidden())
        text = self.panel.band_level_card.text()
        self.assertIn('Band-level numbers only. Activity on individual channels in these bands is not shown: they carry '
                      'police, fire and other public-safety radio.', text)
        self.assertIn('12.5', text)
        self.assertIn('12.5% of the band', text)
        self.assertNotIn('12.5% of sweeps', text)
        self.assertIn('31.2', text)
        self.assertNotRegex(text, r'1[5-7]\d\.\d+ MHz|4[5-6]\d\.\d+ MHz')

    def test_missing_sweep_file_is_reported(self):
        result = survey_result(self.csv)
        result['profiles'][0]['ranges'][0]['csv'] = str(self.folder / 'gone.csv')
        self.panel.show_survey(result, self.folder)
        self.panel.select_profile('noaa')
        self.assertEqual(self.panel.chart.frequencies, [])
        self.assertEqual(self.panel.table.rowCount(), 7)

    def test_sweep_file_found_by_name_in_moved_evidence(self):
        result = survey_result(self.csv)
        result['profiles'][0]['ranges'][0]['csv'] = '/elsewhere/old/' + self.csv.name
        self.panel.show_survey(result, self.folder)
        self.panel.select_profile('noaa')
        self.assertTrue(self.panel.chart.frequencies)

    def test_failed_profile_shows_reason(self):
        result = survey_result(self.csv)
        result['profiles'][0].update(status='failed', error='hackrf_sweep timed out after 75 s', channels=[], noaa=None)
        self.panel.show_survey(result, self.folder)
        self.panel.select_profile('noaa')
        self.assertIn('hackrf_sweep timed out after 75 s', self.panel.status.text())
        self.assertEqual(self.panel.table.rowCount(), 0)


class BluetoothPanelTests(unittest.TestCase):
    def setUp(self):
        from veilbreaker.wireless_survey_ui import BluetoothPanel
        self.panel = BluetoothPanel()
        self.addCleanup(self.panel.deleteLater)

    def test_empty(self):
        self.panel.show_scan(None)
        self.assertEqual(self.panel.headline.text(), 'No Bluetooth scan in this run. Select Nearby Bluetooth in the run options.')
        self.assertFalse(self.panel.export_button.isEnabled())

    def test_table(self):
        self.panel.show_scan(ble_result())
        self.assertEqual(self.panel.table.rowCount(), 2)
        self.assertEqual(self.panel.table.item(0, 0).text(), 'AC:23:3F:xx:xx:xx')
        headers = [self.panel.table.horizontalHeaderItem(i).text() for i in range(self.panel.table.columnCount())]
        self.assertIn('RSSI median (dBm, adapter-reported, uncalibrated)', headers)
        self.assertTrue(self.panel.export_button.isEnabled())

    def test_export_leaves_names_out_unless_ticked(self):
        self.panel.show_scan(ble_result())
        self.assertFalse(self.panel.include_names.isChecked())
        self.assertEqual(self.panel.include_names.text(), 'Include device names')
        self.assertEqual(self.panel.include_names.toolTip(),
                         "Names such as 'Jesse's iPhone' identify people. Leave this off for reports you share.")
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'ble.csv'
            self.panel.export_to(target)
            text = target.read_text(encoding='utf-8')
            self.assertNotIn('Jesse phone', text)
            self.assertNotIn('name', next(csv.reader(io.StringIO(text))))
            self.panel.include_names.setChecked(True)
            self.panel.export_to(target)
            self.assertIn('Jesse phone', target.read_text(encoding='utf-8'))


class WirelessSettingsTests(unittest.TestCase):
    def test_round_trip(self):
        from veilbreaker.wireless_survey_ui import WirelessSurveySettings
        settings = WirelessSurveySettings()
        self.addCleanup(settings.deleteLater)
        cfg = core.AppConfig()
        cfg.wireless = core.parse_wireless({'profiles': ['noaa', 'ism2400'], 'duration': 'quick', 'threshold_db': 12, 'ble_seconds': 30})
        settings.load(cfg)
        self.assertEqual(settings.values(), {'profiles': ['noaa', 'ism2400'], 'duration': 'quick', 'threshold_db': 12.0,
                                             'ble_seconds': 30})
        self.assertEqual(settings.checks['land_mobile'].text(), 'Land-mobile radio (band-level only)')


class MainWindowWirelessTests(unittest.TestCase):
    def setUp(self):
        from veilbreaker.gui import MainWindow
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        config_path = self.folder / 'config.json'
        patcher = patch.object(core, 'default_config_path', return_value=config_path)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.window = MainWindow(core.AppConfig(data_dir=str(self.folder / 'data')))
        self.addCleanup(self.window.deleteLater)
        self.addCleanup(self.window.close)

    def test_sections_and_flags(self):
        from veilbreaker.gui import CONFIGURATION_GROUPS, RESULT_GROUPS
        self.assertIn(('Wireless survey', ('Band activity', 'Nearby Bluetooth')), RESULT_GROUPS)
        self.assertEqual(CONFIGURATION_GROUPS[1], ('Receiver', ('RF receiver', 'Wireless survey')))
        self.assertIsInstance(self.window.flags['band_survey'], QCheckBox)
        self.assertIsInstance(self.window.flags['ble_scan'], QCheckBox)
        self.window.show_result('Band activity')
        self.window.show_result('Nearby Bluetooth')
        self.window.show_configuration('Wireless survey')

    def test_run_plan_mentions_both(self):
        self.window.flags['band_survey'].setChecked(True)
        self.window.flags['ble_scan'].setChecked(True)
        self.window.update_run_plan()
        self.assertIn('band survey', self.window.run_plan.text())
        self.assertIn('passive Bluetooth scan', self.window.run_plan.text())

    def test_display_payload_fills_both_panels(self):
        from veilbreaker.jobs import demo_payload
        csv_path = write_csv(self.folder)
        payload = demo_payload()
        payload['metrics'] = dict(payload['metrics'])
        payload['artifact_dir'] = str(self.folder)
        payload['metrics']['band_survey'] = survey_result(csv_path)
        payload['metrics']['ble_scan'] = ble_result()
        self.window.display_payload(payload)
        self.assertEqual(self.window.band_activity_panel.profile.count(), 2)
        self.assertEqual(self.window.bluetooth_panel.table.rowCount(), 2)
        # Rows show titles since the 1.0 review (G-17); the raw key is in the tooltip.
        shown = {self.window.metrics.item(r, 0).toolTip().removeprefix('Key: '): self.window.metrics.item(r, 1).text()
                 for r in range(self.window.metrics.rowCount())}
        self.assertEqual(shown['band_survey'], 'Shown in the Band activity section')
        self.assertEqual(shown['ble_scan'], 'Shown in the Nearby Bluetooth section')

    def test_save_persists_wireless_settings(self):
        settings = self.window.wireless_settings
        settings.checks['tv'].setChecked(False)
        settings.duration.setCurrentIndex(settings.duration.findData('thorough'))
        self.window.save_wireless_settings()
        saved = json.loads(core.default_config_path().read_text(encoding='utf-8'))
        self.assertNotIn('tv', saved['wireless']['profiles'])
        self.assertEqual(saved['wireless']['duration'], 'thorough')
        self.assertEqual(self.window.config.wireless.duration, 'thorough')


if __name__ == '__main__':
    unittest.main()
