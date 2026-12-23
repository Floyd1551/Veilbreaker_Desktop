import json
import re
import tempfile
import unittest
import zipfile
from pathlib import Path

from veilbreaker import core
from veilbreaker.survey_report import report_html, wireless_html

import test_wireless_survey_ui as fx

REFERENCE = {'transmitters': [{'call_sign': 'KEC61', 'frequency_mhz': 162.475, 'site': 'Huntsville', 'latitude': 34.7,
                               'longitude': -86.4, 'power_w': 1000.0, 'source': ''}]}


def point_metrics(csv='x.csv', ble=True):
    metrics = {'band_survey': fx.survey_result(csv), 'band_survey_noaa_heard': 1, 'latency_ms': 20.0}
    if ble:
        metrics.update(ble_scan=fx.ble_result(), ble_device_count=2)
    return metrics


def session(steps):
    return {'name': 'Survey', 'site_id': 'Site', 'scenario': 'Field', 'created_utc': 'now', 'survey_id': 'survey-x',
            'status': 'complete', 'steps': steps}


def step(label, metrics, run_id):
    return {'label': label, 'status': 'complete', 'run_id': run_id, 'options': {'band_survey': True, 'ble_scan': True},
            'metrics': metrics}


class WirelessReportTests(unittest.TestCase):
    def points(self):
        return [{'label': 'Lobby', 'placement': {'kind': 'geographic', 'latitude': 34.7, 'longitude': -86.6},
                 'metrics': point_metrics()},
                {'label': 'Roof', 'placement': None, 'metrics': point_metrics(ble=False)}]

    def test_contents(self):
        html = wireless_html(session([]), self.points(), REFERENCE)
        self.assertIn('<h2>Wireless survey</h2>', html)
        self.assertIn('NOAA channels heard', html)
        self.assertIn('WX3 162.475 MHz', html)
        self.assertIn('KEC61', html)
        self.assertIn('18.3 km', html)
        self.assertIn('candidate transmitter, not confirmed', html)
        self.assertIn('phone or computer 1', html)
        self.assertIn('sensor 1', html)
        self.assertIn('Lobby', html)
        self.assertIn('Roof', html)
        self.assertIn('relative dB (uncalibrated)', html)
        self.assertNotIn('absent', html.lower())

    def test_report_has_no_names_or_addresses(self):
        steps = [step(p['label'], p['metrics'], f'run-{i}') for i, p in enumerate(self.points())]
        html = report_html(session(steps), wireless=self.points())
        self.assertIn('Wireless survey', html)
        self.assertNotIn('Jesse phone', html)
        self.assertNotIn('AC:23:3F', html)
        self.assertNotIn('11:22:33', html)
        self.assertIn('Shown in the Wireless survey section', html)

    def test_land_mobile_is_band_level(self):
        html = wireless_html(session([]), self.points(), REFERENCE)
        self.assertIn('Land mobile', html)
        self.assertIn('12.5%', html)
        self.assertIn('12.5% of the band', html)
        mhz = set(re.findall(r'(\d+(?:\.\d+)?) MHz', html))
        self.assertTrue(mhz <= {'162.400', '162.425', '162.450', '162.475', '162.500', '162.525', '162.550',
                                '150', '174', '450', '470'}, mhz)

    def test_points_derived_from_session(self):
        steps = [step('Lobby', point_metrics(), 'run-1')]
        self.assertIn('Lobby', wireless_html(session(steps)))

    def test_empty(self):
        self.assertEqual(wireless_html(session([step('A', {'latency_ms': 1.0}, 'r')])), '')
        self.assertNotIn('Wireless survey', report_html(session([step('A', {'latency_ms': 1.0}, 'r')])))


class WirelessExportTests(unittest.TestCase):
    def test_survey_export_has_no_names_or_addresses(self):
        from veilbreaker.survey import export_session
        with tempfile.TemporaryDirectory() as folder:
            cfg = core.AppConfig(data_dir=folder)
            metrics = point_metrics()
            store = core.VeilbreakerStore(cfg.db_path)
            try:
                report = core.ProfessionalVeilbreakerEngine().analyze(metrics)
                store.save_run('run-1', 'Site', 'Field', metrics, report, '', None)
            finally:
                store.close()
            path = cfg.root / 'surveys' / 'survey-x.json'
            path.parent.mkdir(parents=True)
            data = session([{'label': 'Lobby', 'status': 'complete', 'run_id': 'run-1', 'options': {}}])
            data['schema_version'] = 1
            path.write_text(json.dumps(data), encoding='utf-8')
            with zipfile.ZipFile(export_session(cfg, path)) as archive:
                for name in ('comparison.csv', 'survey_report.html'):
                    text = archive.read(name).decode('utf-8-sig')
                    self.assertNotIn('Jesse phone', text, name)
                    self.assertNotIn('AC:23:3F', text, name)
                self.assertIn('Wireless survey', archive.read('survey_report.html').decode())


class WirelessCompareTests(unittest.TestCase):
    def test_visit_comparison_has_no_names_or_addresses(self):
        from veilbreaker.survey_compare import compare_visits
        visits = []
        for name in ('a', 'b'):
            data = session([step('Lobby', point_metrics(), f'run-{name}')])
            data['survey_id'] = 'survey-' + name
            visits.append(data)
        text = json.dumps(compare_visits(*visits))
        self.assertNotIn('Jesse phone', text)
        self.assertNotIn('AC:23:3F', text)
        self.assertIn('Shown in the Wireless survey section', text)


if __name__ == '__main__':
    unittest.main()
