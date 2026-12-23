"""Offline build: every staged OpenCellID country export becomes one bundled cell reference."""
import gzip
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from tools.prepare_offline_data import cell_exports, combine_cell_exports, prepare
from veilbreaker.cell_reference import lookup_reference, identity_key
from veilbreaker.map_smoke import synthetic_pack
from test_cell_reference import HEADER

ROW_310 = 'LTE,310,410,7,22222,0,-86.6,34.7,1500,9,1,1600000000,1700000000,0\n'
ROW_311 = 'LTE,311,480,42,12345,10,-96.8,32.8,1000,15,1,1600000000,1700000000,0\n'
ROW_312 = 'NR,312,250,9,987654321,0,-104.9,39.7,800,4,1,1600000000,1700000000,0\n'
LICENSE = 'CC BY-SA 4.0; https://creativecommons.org/licenses/by-sa/4.0/'


def stage(folder, mcc, rows, *, header=False, gz=False, date='2026-12-20'):
    text = (HEADER if header else '') + ''.join(rows)
    path = folder / (f'{mcc}.csv.gz' if gz else f'{mcc}.csv')
    if gz:
        path.write_bytes(gzip.compress(text.encode('utf-8')))
    else:
        path.write_text(text, encoding='utf-8')
    (folder / f'{mcc}.json').write_text(json.dumps({
        'source': f'OpenCellID MCC {mcc} country export (operator supplied)', 'license': LICENSE, 'date': date}))
    return path


class CellExportDiscoveryTests(unittest.TestCase):
    def test_exports_are_found_in_mcc_order_with_their_sidecars(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            stage(folder, '311', [ROW_311])
            stage(folder, '310', [ROW_310], gz=True)
            (folder / 'notes.csv').write_text('not an export')
            (folder / 'fcc-r_tower-20261025.json').write_text('{}')
            found = cell_exports(folder)
            self.assertEqual([path.name for path, _meta in found], ['310.csv.gz', '311.csv'])
            self.assertEqual(found[0][1]['source'], 'OpenCellID MCC 310 country export (operator supplied)')

    def test_export_without_sidecar_is_refused(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            stage(folder, '311', [ROW_311])
            (folder / '310.csv').write_text(ROW_310)
            with self.assertRaisesRegex(ValueError, '310.json'):
                cell_exports(folder)

    def test_same_mcc_staged_twice_is_refused(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            stage(folder, '311', [ROW_311])
            stage(folder, '311', [ROW_311], gz=True)
            with self.assertRaisesRegex(ValueError, 'MCC 311'):
                cell_exports(folder)

    def test_empty_folder_has_no_exports(self):
        with tempfile.TemporaryDirectory() as name:
            self.assertEqual(cell_exports(Path(name)), [])
            self.assertEqual(cell_exports(Path(name) / 'missing'), [])


class CombineCellExportTests(unittest.TestCase):
    def test_single_export_is_used_unchanged(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            path = stage(folder, '311', [ROW_311])
            exports = cell_exports(folder)
            combined, metadata, inputs = combine_cell_exports(exports, folder / 'work')
            self.assertEqual(combined, path)
            self.assertEqual(metadata, exports[0][1])
            self.assertEqual(inputs, [{'file': '311.csv', 'mcc': 311,
                                       'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}])

    def test_several_exports_merge_with_one_heading_and_combined_provenance(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            stage(folder, '310', [ROW_310], header=True, gz=True, date='2026-12-21')
            stage(folder, '311', [ROW_311], date='Unknown export date; file modified 2026-10-27')
            stage(folder, '312', [ROW_312], header=True)
            combined, metadata, inputs = combine_cell_exports(cell_exports(folder), folder / 'work')
            lines = combined.read_text(encoding='utf-8').splitlines()
            self.assertEqual(lines, [HEADER.strip(), ROW_310.strip(), ROW_311.strip(), ROW_312.strip()])
            self.assertEqual(metadata['source'], 'OpenCellID MCC 310, 311, 312 country exports (operator supplied)')
            self.assertEqual(metadata['license'], LICENSE)
            self.assertEqual(metadata['date'], 'MCC 310: 2026-12-21; MCC 311: Unknown export date; '
                                               'file modified 2026-10-27; MCC 312: 2026-12-20')
            self.assertEqual([row['mcc'] for row in inputs], [310, 311, 312])
            self.assertEqual(inputs[0]['file'], '310.csv.gz')

    def test_exports_with_different_licences_are_refused(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            stage(folder, '310', [ROW_310])
            stage(folder, '311', [ROW_311])
            meta = json.loads((folder / '311.json').read_text())
            (folder / '311.json').write_text(json.dumps(dict(meta, license='Other licence')))
            with self.assertRaisesRegex(ValueError, 'licen'):
                combine_cell_exports(cell_exports(folder), folder / 'work')

    def test_export_with_a_foreign_first_line_is_refused(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            stage(folder, '310', [ROW_310])
            stage(folder, '311', ['<html>login required</html>\n'])
            with self.assertRaisesRegex(ValueError, '311.csv'):
                combine_cell_exports(cell_exports(folder), folder / 'work')

    def test_merged_exports_are_bundled_as_one_searchable_reference(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            stage(folder, '310', [ROW_310])
            stage(folder, '311', [ROW_311])
            map_file = folder / 'map.pmtiles'
            map_file.write_bytes(synthetic_pack())
            (folder / 'map.json').write_text(json.dumps({'sha256': hashlib.sha256(map_file.read_bytes()).hexdigest()}))
            combined, metadata, inputs = combine_cell_exports(cell_exports(folder), folder / 'work')
            manifest = prepare(map_file, folder / 'map.json', combined, folder / 'bundle', metadata, cell_inputs=inputs)
            self.assertEqual(manifest['cell_rows'], 2)
            self.assertEqual(manifest['cell_coverage']['mccs'], [310, 311])
            self.assertEqual(manifest['cell_inputs'], inputs)
            written = json.loads((folder / 'bundle/manifest.json').read_text(encoding='utf-8'))
            self.assertEqual(written['cell_inputs'], inputs)
            root = folder / 'bundle/cell-reference'
            for row in (ROW_310, ROW_311):
                radio, mcc, mnc, tac, cell = row.split(',')[:5]
                key = identity_key({'radio': radio, 'mcc': mcc, 'mnc': mnc, 'tac': tac, 'cell_id': cell})
                self.assertEqual(len(lookup_reference(root, key, manifest['cell_dataset_id'])), 1)

    def test_single_export_bundle_has_no_combined_inputs_unless_given(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            path = stage(folder, '311', [ROW_311])
            map_file = folder / 'map.pmtiles'
            map_file.write_bytes(synthetic_pack())
            (folder / 'map.json').write_text(json.dumps({'sha256': hashlib.sha256(map_file.read_bytes()).hexdigest()}))
            manifest = prepare(map_file, folder / 'map.json', path, folder / 'bundle', cell_exports(folder)[0][1])
            self.assertNotIn('cell_inputs', manifest)


if __name__ == '__main__':
    unittest.main()
