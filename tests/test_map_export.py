import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import csv
import io
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

from veilbreaker import map_export
from veilbreaker.map_data import build_map_data
from veilbreaker.references import by_slug
from veilbreaker.survey_spatial import add_manual_features

KML = '{http://www.opengis.net/kml/2.2}'


def fix(**changes):
    return dict(dict(status='available', latitude_deg=32.7, longitude_deg=-97.1, horizontal_accuracy_m=5,
                     fix_age_ms=1000, observation_id='o1', fix_utc='2026-12-22T10:00:00Z'), **changes)


def model_fixture(label_r3='=HYPERLINK("x")'):
    model = build_map_data([dict(run_id='r1', label='Site A', locations=[fix()]),
                            dict(run_id='r3', label=label_r3, locations=[fix(latitude_deg=32.8, observation_id='o3')])])
    add_manual_features(model, {'placements': {'r2': {'kind': 'geographic', 'latitude': 32.75, 'longitude': -97.2,
                                                      'placed_utc': '2026-12-22T11:00:00Z'}}},
                        [{'run_id': 'r2', 'label': 'Basement'}])
    model['run_metrics'] = {'r1': {'rsrp': -95, 'sinr': 12.5}}
    model['run_context'] = {'r1': {'rsrp': {'sources': ['cellular_modem']}}}
    return model


def ids(model):
    return [f['id'] for f in model['features']['features']]


def by_run(rows, run_id):
    return next(r for r in rows if r['run_id'] == run_id)


class MapExportTests(unittest.TestCase):
    def setUp(self):
        self.model = model_fixture()
        self.rows = map_export.export_rows(self.model, ids(self.model))

    def test_rows_keep_kinds_and_absent_metrics(self):
        gps, manual = by_run(self.rows, 'r1'), by_run(self.rows, 'r2')
        self.assertEqual((gps['position_source'], gps['position_kind']), ('GPS fix', 'measured'))
        self.assertEqual((manual['position_source'], manual['position_kind']), ('Operator placement', 'operator-confirmed'))
        self.assertEqual(manual['measurements'], {})
        self.assertEqual(manual['time_utc'], '2026-12-22T11:00:00Z')
        self.assertEqual(gps['time_utc'], '2026-12-22T10:00:00Z')
        rsrp = gps['measurements']['rsrp']
        self.assertEqual((rsrp['value'], rsrp['unit'], rsrp['kind']), (-95, 'dBm', 'measured'))
        self.assertIn('modem', rsrp['provenance'].lower())
        self.assertEqual((gps['latitude'], gps['longitude']), (32.7, -97.1))

    def test_calculated_and_estimated_metrics_keep_their_kind(self):
        model = model_fixture()
        model['run_metrics'] = {'r1': {'rsrp': -95, 'band_survey_ism2400_busiest_pct': 40.0, 'ble_device_count': 7}}
        rows = map_export.export_rows(model, ids(model))
        measurements = by_run(rows, 'r1')['measurements']
        self.assertEqual(measurements['rsrp']['kind'], 'measured')
        self.assertEqual(measurements['band_survey_ism2400_busiest_pct']['kind'], 'calculated')
        self.assertEqual(measurements['ble_device_count']['kind'], 'estimated (lower bound)')
        header = next(csv.reader(io.StringIO(map_export.to_csv(rows))))
        self.assertIn('band_survey_ism2400_busiest_pct (%, calculated)', header)
        self.assertIn('rsrp (dBm)', header)
        self.assertIn('2.4 GHz busiest channel: 40 % (calculated)', map_export.to_kml(rows, None, model))

    def test_rows_follow_feature_ids(self):
        first = ids(self.model)[:1]
        self.assertEqual([r['run_id'] for r in map_export.export_rows(self.model, first)], ['r1'])

    def test_csv_neutralises_formula_text_not_negative_numbers(self):
        text = map_export.to_csv(self.rows)
        self.assertIn("'=HYPERLINK", text)
        self.assertIn(',-95,', text)
        self.assertIn(',-97.1,', text)

    def test_csv_blank_means_not_measured(self):
        table = list(csv.DictReader(io.StringIO(map_export.to_csv(self.rows))))
        self.assertIn('rsrp (dBm)', table[0])
        self.assertIn('rsrp source', table[0])
        manual = next(r for r in table if r['run_id'] == 'r2')
        self.assertEqual(manual['rsrp (dBm)'], '')
        self.assertEqual(manual['position_kind'], 'operator-confirmed')
        self.assertEqual(next(r for r in table if r['run_id'] == 'r1')['sinr (dB)'], '12.5')

    def test_kml_is_wellformed_and_ordered_lon_lat(self):
        root = ET.fromstring(map_export.to_kml(self.rows, 'rsrp', self.model))
        self.assertEqual(root.find(f'{KML}Document/{KML}name').text, 'Veilbreaker survey export')
        coords = root.findall(f'.//{KML}coordinates')
        self.assertEqual(coords[0].text, '-97.1,32.7,0')
        self.assertEqual(len(root.findall(f'.//{KML}Placemark')), 3)
        color = root.find(f'.//{KML}Placemark/{KML}Style/{KML}IconStyle/{KML}color')
        self.assertRegex(color.text, r'^ff[0-9a-f]{6}$')

    def test_kml_color_is_abgr(self):
        self.assertEqual(map_export.kml_color('#112233'), 'ff332211')

    def test_kml_escapes_markup(self):
        model = model_fixture(label_r3='<b>&amp; "x"')
        text = map_export.to_kml(map_export.export_rows(model, ids(model)), None, model)
        root = ET.fromstring(text)
        names = [p.find(f'{KML}name').text for p in root.iter(f'{KML}Placemark')]
        self.assertIn('<b>&amp; "x"', names)
        self.assertNotIn('<b>&amp;', text)

    def test_kml_operator_placement_disclaimer(self):
        root = ET.fromstring(map_export.to_kml(self.rows, None, self.model))
        placemark = next(p for p in root.iter(f'{KML}Placemark') if p.find(f'{KML}name').text == 'Basement')
        self.assertTrue(placemark.find(f'{KML}description').text.startswith('Operator placement — not a GPS fix'))
        gps = next(p for p in root.iter(f'{KML}Placemark') if p.find(f'{KML}name').text == 'Site A')
        self.assertIn('RSRP', gps.find(f'{KML}description').text)

    def test_geojson_additive_measurements_keep_existing_properties(self):
        data = json.loads(map_export.to_geojson(self.model, ids(self.model)))
        gps = next(f for f in data['features'] if f['properties']['run_id'] == 'r1')
        self.assertEqual(gps['properties']['measurements']['rsrp']['value'], -95)
        self.assertEqual(gps['properties']['quality'], self.model['features']['features'][0]['properties']['quality'])
        self.assertNotIn('measurements', self.model['features']['features'][0]['properties'])

    def test_map_window_offers_three_formats(self):
        from PySide6.QtWidgets import QApplication
        from veilbreaker.map_ui import MapWindow
        app = QApplication.instance() or QApplication([])
        window = MapWindow(None, self.model, lambda _: None, enable_web=False, restore_pack=False)
        try:
            with tempfile.TemporaryDirectory() as folder:
                outputs = {}
                for name, chosen in (('a.kml', 'KML for Google Earth (*.kml)'),
                                     ('a.csv', 'CSV for QGIS or spreadsheets (*.csv)'),
                                     ('a.geojson', 'GeoJSON (*.geojson)')):
                    path = str(Path(folder) / name)
                    with patch('veilbreaker.map_ui.QFileDialog.getSaveFileName', return_value=(path, chosen)) as dialog:
                        window.export()
                    filters = dialog.call_args[0][3]
                    outputs[name] = Path(path).read_text(encoding='utf-8')
                for label in ('GeoJSON (*.geojson)', 'KML for Google Earth (*.kml)', 'CSV for QGIS or spreadsheets (*.csv)'):
                    self.assertIn(label, filters)
                self.assertTrue(outputs['a.kml'].startswith('<?xml'))
                self.assertTrue(outputs['a.csv'].startswith('run_id,'))
                self.assertEqual(json.loads(outputs['a.geojson'])['type'], 'FeatureCollection')
            self.assertIn('Export map data…', [b.text() for b in window.findChildren(__import__('PySide6.QtWidgets', fromlist=['QPushButton']).QPushButton)])
        finally:
            window.close()

    def test_article_registered(self):
        article = by_slug('exporting-survey-maps-to-google-earth-and-qgis')
        self.assertIn('Reviewed 2026-12-22', article.body)
        for word in ('KML', 'Google Earth', 'QGIS', 'GeoJSON', 'CSV', 'GIS'):
            self.assertIn(word, article.keywords)


if __name__ == '__main__':
    unittest.main()
