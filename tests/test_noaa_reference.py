import hashlib
import tempfile
import unittest
from pathlib import Path

from veilbreaker.noaa_reference import FREQUENCIES, LABEL, candidates, import_reference, load_reference, parse_csv

HEADER = 'call_sign,frequency_mhz,site,latitude,longitude,power_w,source\n'
ROWS = ('TX1,162.475,East,34.7,-86.4,1000,NWS\n'
        'TX2,162.475,North,35.9,-86.6,,NWS\n'
        'TX3,162.475,Far,36.1,-86.6,300,NWS\n'
        'TX4,162.400,Other,34.7,-86.5,,NWS\n')


class NOAAReferenceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.csv = self.root / 'nwr.csv'
        self.csv.write_text(HEADER + ROWS, encoding='utf-8')

    def test_frequencies(self):
        self.assertEqual(FREQUENCIES, (162.400, 162.425, 162.450, 162.475, 162.500, 162.525, 162.550))

    def test_candidates_nearest_first_within_radius(self):
        reference = {'transmitters': parse_csv(HEADER + ROWS)}
        found = candidates(reference, 162.475, 34.7, -86.6)
        self.assertEqual([c['call_sign'] for c in found], ['TX1', 'TX2'])
        self.assertAlmostEqual(found[0]['distance_km'], 18.3, delta=0.2)
        self.assertEqual(found[0]['bearing_deg'], 90)
        self.assertEqual(found[0]['site'], 'East')
        self.assertEqual(found[0]['power_w'], 1000.0)
        self.assertIsNone(found[1]['power_w'])
        self.assertEqual(candidates(reference, 162.475, 34.7, -86.6, limit=1)[0]['call_sign'], 'TX1')
        self.assertEqual(candidates(reference, 162.550, 34.7, -86.6), [])

    def test_rejects_bad_rows(self):
        with self.assertRaisesRegex(ValueError, r'^Row 2: frequency'):
            parse_csv(HEADER + 'TX1,162.6,East,34.7,-86.4,,\n')
        with self.assertRaisesRegex(ValueError, 'latitude'):
            parse_csv(HEADER + 'TX1,162.475,East,95,-86.4,,\n')
        with self.assertRaisesRegex(ValueError, 'longitude'):
            parse_csv(HEADER + 'TX1,162.475,East,34,-186.4,,\n')
        with self.assertRaisesRegex(ValueError, 'call sign'):
            parse_csv(HEADER + 'K#1,162.475,East,34.7,-86.4,,\n')
        with self.assertRaisesRegex(ValueError, 'power'):
            parse_csv(HEADER + 'TX1,162.475,East,34.7,-86.4,-5,\n')
        with self.assertRaisesRegex(ValueError, 'column'):
            parse_csv('call_sign,frequency_mhz,site\nT1,162.475,East\n')
        with self.assertRaisesRegex(ValueError, 'no transmitters'):
            parse_csv(HEADER)

    def test_normalises_common_spreadsheet_output(self):
        text = '\ufeffCall_Sign,Frequency_MHz,Site,Latitude,Longitude,Notes\r\nkec61,162.4,Huntsville,34.7,-86.6,extra\r\n'
        rows = parse_csv(text)
        self.assertEqual(rows, [{'call_sign': 'KEC61', 'frequency_mhz': 162.4, 'site': 'Huntsville',
                                 'latitude': 34.7, 'longitude': -86.6, 'power_w': None, 'source': ''}])

    def test_import_round_trip(self):
        stored = import_reference(self.root, self.csv, 'NWS station listing, copied 2026-12-23')
        self.assertEqual(stored['sha256'], hashlib.sha256(self.csv.read_bytes()).hexdigest())
        self.assertEqual(stored['label'], LABEL)
        self.assertEqual(LABEL, 'operator-supplied reference')
        self.assertEqual(stored['file_name'], 'nwr.csv')
        self.assertEqual(stored['source'], 'NWS station listing, copied 2026-12-23')
        self.assertEqual(len(stored['transmitters']), 4)
        self.assertEqual(load_reference(self.root), stored)
        self.assertTrue((self.root / 'noaa-weather-radio' / 'transmitters.json').is_file())

    def test_missing_or_corrupt_store(self):
        self.assertIsNone(load_reference(self.root))
        path = self.root / 'noaa-weather-radio' / 'transmitters.json'
        path.parent.mkdir()
        path.write_text('{"schema": 1, "transmitters": [{"call_sign": "X"}]}', encoding='utf-8')
        self.assertIsNone(load_reference(self.root))
        path.write_text('not json', encoding='utf-8')
        self.assertIsNone(load_reference(self.root))

    def test_failed_import_writes_nothing(self):
        bad = self.root / 'bad.csv'
        bad.write_text(HEADER + 'TX1,170.0,East,34.7,-86.4,,\n', encoding='utf-8')
        with self.assertRaises(ValueError):
            import_reference(self.root, bad, 'x')
        self.assertFalse((self.root / 'noaa-weather-radio').exists())


class NOAAReferenceDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_status_before_and_after_import(self):
        from veilbreaker.noaa_reference_ui import NOAAReferenceDialog
        dialog = NOAAReferenceDialog(self.root)
        self.addCleanup(dialog.deleteLater)
        self.assertEqual(dialog.status_label.text(), 'No transmitter list imported.')
        csv = self.root / 'nwr.csv'
        csv.write_text(HEADER + ROWS, encoding='utf-8')
        digest = hashlib.sha256(csv.read_bytes()).hexdigest()
        dialog.source.setText('NWS listing')
        self.assertTrue(dialog.import_path(csv))
        self.assertEqual(dialog.status_label.text(), f'4 transmitters · SHA-256 {digest[:8]}… · source: NWS listing')

    def test_validation_error_is_shown_and_nothing_written(self):
        from veilbreaker.noaa_reference_ui import NOAAReferenceDialog
        dialog = NOAAReferenceDialog(self.root)
        self.addCleanup(dialog.deleteLater)
        bad = self.root / 'bad.csv'
        bad.write_text(HEADER + 'TX1,170.0,East,34.7,-86.4,,\n', encoding='utf-8')
        self.assertFalse(dialog.import_path(bad))
        self.assertIn('Row 2: frequency', dialog.error_label.text())
        self.assertIsNone(load_reference(self.root))
        self.assertEqual(dialog.status_label.text(), 'No transmitter list imported.')


if __name__ == '__main__':
    unittest.main()


class OfflineDataButtonTests(unittest.TestCase):
    def test_offline_data_offers_noaa_import(self):
        from PySide6.QtWidgets import QApplication, QPushButton
        from veilbreaker import core
        from veilbreaker.gui import MainWindow
        QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as folder:
            window = MainWindow(core.AppConfig(data_dir=folder))
            try:
                texts = [b.text() for b in window.findChildren(QPushButton)]
                self.assertIn('NOAA Weather Radio transmitters…', texts)
                self.assertTrue(callable(window.open_noaa_reference))
            finally:
                window.close()
                window.deleteLater()
