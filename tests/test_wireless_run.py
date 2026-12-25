import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from veilbreaker import band_survey, ble_scan, core, readiness, survey, survey_metrics


class FakeBandSurvey:
    calls = []

    def __init__(self, sdr_config, wireless_config, artifact_dir, root, *, position=None, reference=None, **kwargs):
        FakeBandSurvey.calls.append({'position': position, 'reference': reference, 'profiles': wireless_config.profiles})

    def collect(self):
        FakeBandSurvey.calls.append('band_survey')
        return {'band_survey': {'schema': 1, 'profiles': []}, 'band_survey_noaa_heard': 2}, ['n']


class FakeBLE:
    def __init__(self, seconds, **kwargs):
        self.seconds = seconds

    def collect(self):
        return {'ble_scan': {'devices': [{'short_address': 'AC:23:3F:xx:xx:xx', 'name': 'Thermo'}]},
                'ble_device_count': 1, 'ble_passive': True}, []


class WirelessRunTests(unittest.TestCase):
    def setUp(self):
        FakeBandSurvey.calls = []
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.app = core.VeilbreakerApplication(core.AppConfig(data_dir=tmp.name))
        self.addCleanup(self.app.close)

    def run_with(self, passive=None, **options):
        with patch.object(self.app, 'collect_passive', return_value=(dict(passive or {}), [])), \
                patch.object(band_survey, 'BandSurveyCollector', FakeBandSurvey), \
                patch.object(ble_scan, 'BLEScanCollector', FakeBLE):
            return self.app.run(**options)

    def stored(self, result, name):
        path = self.app.config.artifacts_dir / result.run_id / name
        return json.loads(path.read_text(encoding='utf-8')) if path.exists() else None

    def test_band_survey_metrics_and_notes(self):
        result = self.run_with(band_survey=True)
        metrics = self.stored(result, 'metrics.json')
        self.assertEqual(metrics['band_survey_noaa_heard'], 2)
        self.assertEqual(metrics['band_survey']['schema'], 1)
        self.assertIn('band_survey: n', result.notes)
        self.assertIsNone(self.stored(result, 'sdr_summaries.json'))

    def test_sdr_runs_before_band_survey(self):
        def fake_hackrf(collector):
            FakeBandSurvey.calls.append('hackrf')
            return {}, [], []
        with patch.object(core.HackRFCollector, 'collect', fake_hackrf):
            self.run_with(sdr=True, band_survey=True)
        self.assertEqual([c for c in FakeBandSurvey.calls if isinstance(c, str)], ['hackrf', 'band_survey'])

    def test_position_is_passed(self):
        self.run_with({'gps_lat': 34.7, 'gps_lon': -86.6}, band_survey=True)
        self.assertEqual(FakeBandSurvey.calls[0]['position'], (34.7, -86.6))
        self.run_with(band_survey=True)
        self.assertIsNone(FakeBandSurvey.calls[2]['position'])

    def test_ble_scan_keeps_names_in_run_evidence(self):
        result = self.run_with(ble_scan=True)
        metrics = self.stored(result, 'metrics.json')
        self.assertEqual(metrics['ble_scan']['devices'][0]['name'], 'Thermo')
        self.assertEqual(metrics['ble_device_count'], 1)


class WirelessFlagTests(unittest.TestCase):
    def test_survey_flags(self):
        self.assertTrue({'band_survey', 'ble_scan'} <= survey.FLAGS)
        steps = survey.validate_steps([{'label': 'A', 'options': {'band_survey': True, 'ble_scan': True}}])
        self.assertTrue(steps[0]['options']['band_survey'])
        self.assertTrue(steps[0]['options']['ble_scan'])

    def test_flow_labels(self):
        from veilbreaker.survey_flow_ui import INPUT_NAMES as OPTION_LABELS
        self.assertEqual(OPTION_LABELS['band_survey'], 'Band survey')
        self.assertEqual(OPTION_LABELS['ble_scan'], 'Nearby Bluetooth')

    def test_cli_flags(self):
        args = core.build_parser().parse_args(['run', '--band-survey', '--ble-scan'])
        self.assertTrue(args.band_survey)
        self.assertTrue(args.ble_scan)
        args = core.build_parser().parse_args(['run'])
        self.assertFalse(args.band_survey)
        self.assertFalse(args.ble_scan)

    def test_metrics_registered(self):
        expected = {
            'ble_device_count': ('Bluetooth devices (lower bound)', 'devices'),
            'ble_strongest_rssi_dbm': ('Strongest Bluetooth signal', 'dBm'),
            'band_survey_noaa_heard': ('NOAA channels heard', 'channels'),
            'band_survey_ism2400_busiest_pct': ('2.4 GHz busiest channel', '%'),
            'band_survey_ism915_busiest_pct': ('902–928 MHz busiest channel', '%'),
            'band_survey_land_mobile_busy_pct': ('Land mobile band activity', '%'),
        }
        for key, value in expected.items():
            self.assertEqual(survey_metrics.METRICS[key], value)

    def test_metric_types(self):
        normal = core.MetricNormalizer()
        metrics = normal.normalize({'ble_device_count': '3', 'band_survey_noaa_heard': '1',
                                    'band_survey_ism2400_busiest_pct': '42.5', 'ble_strongest_rssi_dbm': '-60'})
        self.assertEqual(metrics['ble_device_count'], 3)
        self.assertEqual(metrics['band_survey_noaa_heard'], 1)
        self.assertEqual(metrics['band_survey_ism2400_busiest_pct'], 42.5)
        self.assertEqual(metrics['ble_strongest_rssi_dbm'], -60)


class WirelessReadinessTests(unittest.TestCase):
    def rows(self, options, system):
        with tempfile.TemporaryDirectory() as folder, patch('platform.system', return_value=system):
            return {row['item']: row for row in readiness.check_selected(core.AppConfig(data_dir=folder), options)['rows']}

    def test_bluetooth_rows(self):
        mac = self.rows({'ble_scan': True}, 'Darwin')
        self.assertEqual(mac['Bluetooth adapter']['state'], 'Missing')
        self.assertEqual(mac['Bluetooth adapter']['detail'], 'macOS does not support passive Bluetooth scanning.')
        self.assertIn(mac['Bluetooth library']['state'], ('Available', 'Missing'))
        linux = self.rows({'ble_scan': True}, 'Linux')
        self.assertEqual(linux['Bluetooth adapter']['state'], 'Untested')
        self.assertIn('BlueZ 5.56', linux['Bluetooth adapter']['detail'])
        windows = self.rows({'ble_scan': True}, 'Windows')
        self.assertEqual(windows['Bluetooth adapter']['detail'],
                         'Passive scanning is supported by Windows; the adapter must be on.')

    def test_band_survey_rows(self):
        rows = self.rows({'band_survey': True}, 'Linux')
        for item in ('hackrf_info', 'hackrf_sweep', 'Band profiles', 'Receiver connection'):
            self.assertIn(item, rows)
        self.assertIn('NOAA Weather Radio', rows['Band profiles']['detail'])


if __name__ == '__main__':
    unittest.main()
