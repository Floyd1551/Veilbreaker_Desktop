"""Named field areas preserve entered bounds and historical availability checks."""
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from veilbreaker.field_areas import FieldAreaStore, MAX_SNAPSHOT_BYTES


BOUNDS = [-87.1234567890123, 34.30123456789, -86.20123456789, 35.20123456789]
OPTIONS = {'sample_grid': 21, 'verify_integrity': True, 'verify_cell': False, 'verify_map': True}


def preview(bounds=BOUNDS):
    return {
        'bounds': list(bounds), 'checked_utc': '2026-12-20T10:00:00Z',
        'check_options': dict(OPTIONS),
        'map': {'status': 'bounds contain area', 'note': 'Extent only', 'packs': [
            {'name': 'CONUS', 'source': 'Source', 'sha256': 'b' * 64, 'source_date': '2026-10-19'}]},
        'terrain': {'status': 'bounds have gaps', 'note': 'Sparse checks', 'gap_count': 1,
                    'gaps': [[-87, 34.5, -86.9, 34.6]], 'packs': []},
        'cell': {'status': 'records found', 'note': 'Estimated positions', 'count': 2,
                 'dataset_id': 'c' * 32, 'sha256': 'd' * 64,
                 'groups': [{'radio': 'LTE', 'mcc': 311, 'mnc': 480, 'count': 2}]},
        'structures': {'status': 'no structure extent overlaps', 'note': 'Extent only', 'packs': []},
        'integrity': {'checked_utc': '2026-12-20T10:00:01Z', 'complete': True, 'packs': []},
    }


class FieldAreaStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / 'nested' / 'field-areas.sqlite'
        self.store = FieldAreaStore(self.path)

    def tearDown(self):
        self.temp.cleanup()

    def test_missing_reads_leave_disk_untouched(self):
        self.assertEqual(self.store.list(), [])
        self.assertIsNone(self.store.get('00000000-0000-0000-0000-000000000000'))
        self.assertFalse(self.path.parent.exists())

    def test_precise_bounds_options_and_complete_snapshot_reopen(self):
        snapshot = preview()
        saved = self.store.save('  Huntsville field visit  ', BOUNDS, OPTIONS, snapshot)
        self.assertEqual(saved['revision'], 1)
        self.assertEqual(saved['name'], 'Huntsville field visit')
        self.assertEqual(saved['bounds'], BOUNDS)
        self.assertEqual(saved['options'], OPTIONS)
        self.assertEqual(saved['snapshot'], snapshot)
        reopened = FieldAreaStore(self.path)
        self.assertEqual(reopened.get(saved['area_id']), saved)
        self.assertEqual(reopened.list(), [saved])
        snapshot['map']['packs'][0]['sha256'] = 'changed after saving'
        self.assertEqual(reopened.get(saved['area_id'])['snapshot']['map']['packs'][0]['sha256'], 'b' * 64)

    def test_update_increments_revision_retains_creation_and_clears_snapshot(self):
        saved = self.store.save('First area', BOUNDS, OPTIONS, preview())
        changed = self.store.save('Renamed area', [-88, 34, -87, 35], OPTIONS,
                                  area_id=saved['area_id'], expected_revision=1)
        self.assertEqual(changed['revision'], 2)
        self.assertEqual(changed['created_utc'], saved['created_utc'])
        self.assertIsNone(changed['snapshot'])
        self.assertEqual(changed['bounds'], [-88, 34, -87, 35])
        self.assertEqual(len(self.store.list()), 1)

    def test_existing_preview_report_keeps_timestamp_and_provenance(self):
        from veilbreaker.area_coverage import area_preview
        from veilbreaker.area_coverage_report import report_html
        report = area_preview(BOUNDS, [], [], Path(self.temp.name) / 'cell-references')
        saved = self.store.save('Offline field area', BOUNDS, OPTIONS, report)
        restored = FieldAreaStore(self.path).get(saved['area_id'])
        self.assertEqual(restored['snapshot'], report)
        self.assertNotIn('check_options', restored['snapshot'])
        html = report_html(restored['snapshot'])
        self.assertIn(report['checked_utc'], html)
        self.assertIn('no active cell reference', html)

    def test_concurrent_creation_and_updates_keep_independent_records(self):
        from concurrent.futures import ThreadPoolExecutor
        def create(index):
            return FieldAreaStore(self.path).save(f'Area {index}', BOUNDS, OPTIONS)
        with ThreadPoolExecutor(max_workers=4) as executor:
            records = list(executor.map(create, range(8)))
        self.assertEqual(len(self.store.list()), 8)
        self.assertEqual(len({record['area_id'] for record in records}), 8)
        selected = records[0]
        def update(name):
            try:
                return FieldAreaStore(self.path).save(name, BOUNDS, OPTIONS,
                    area_id=selected['area_id'], expected_revision=selected['revision'])
            except ValueError:
                return None
        with ThreadPoolExecutor(max_workers=2) as executor:
            updated = list(executor.map(update, ('First edit', 'Second edit')))
        self.assertEqual(sum(value is not None for value in updated), 1)
        self.assertEqual(self.store.get(selected['area_id'])['revision'], 2)
        self.assertEqual(len(self.store.list()), 8)

    def test_stale_update_and_delete_do_not_overwrite_newer_profile(self):
        first = self.store.save('First area', BOUNDS, OPTIONS)
        second_dialog = FieldAreaStore(self.path)
        observed = second_dialog.get(first['area_id'])
        current = self.store.save('Updated elsewhere', BOUNDS, OPTIONS,
                                  area_id=first['area_id'], expected_revision=first['revision'])
        before = self.path.read_bytes()
        with self.assertRaisesRegex(ValueError, 'changed'):
            second_dialog.save('Stale edit', BOUNDS, OPTIONS,
                               area_id=observed['area_id'], expected_revision=observed['revision'])
        with self.assertRaisesRegex(ValueError, 'changed'):
            second_dialog.delete(observed['area_id'], expected_revision=observed['revision'])
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.store.get(first['area_id']), current)

    def test_deletion_removes_only_selected_profile_and_missing_update_stays_missing(self):
        first = self.store.save('Shared name', BOUNDS, OPTIONS)
        second = self.store.save('Shared name', BOUNDS, OPTIONS)
        self.store.delete(first['area_id'], expected_revision=first['revision'])
        self.assertIsNone(self.store.get(first['area_id']))
        self.assertEqual(self.store.list(), [second])
        with self.assertRaisesRegex(ValueError, 'no longer exists'):
            self.store.save('Deleted area', BOUNDS, OPTIONS, area_id=first['area_id'], expected_revision=1)
        self.assertEqual(self.store.list(), [second])

    def test_full_resolution_scan_option_is_saved(self):
        saved = self.store.save('Full scan', BOUNDS, dict(OPTIONS, sample_grid='full'))
        self.assertEqual(saved['options']['sample_grid'], 'full')

    def test_invalid_inputs_do_not_create_or_modify_store(self):
        invalid = [
            ('', BOUNDS, OPTIONS, None),
            ('x' * 161, BOUNDS, OPTIONS, None),
            ('Invalid bounds', [0, 0, 0, 1], OPTIONS, None),
            ('Nonfinite', [0, 0, float('inf'), 1], OPTIONS, None),
            ('Boolean bound', [False, 0, 1, 1], OPTIONS, None),
            ('Missing option', BOUNDS, {}, None),
            ('Wrong boolean', BOUNDS, dict(OPTIONS, verify_map=1), None),
            ('Wrong grid', BOUNDS, dict(OPTIONS, sample_grid=True), None),
            ('Unsupported grid', BOUNDS, dict(OPTIONS, sample_grid=51), None),
            ('Unsupported scan name', BOUNDS, dict(OPTIONS, sample_grid='Full'), None),
            ('Extra option', BOUNDS, dict(OPTIONS, extra=False), None),
        ]
        for args in invalid:
            with self.subTest(name=args[0]), self.assertRaises(ValueError):
                self.store.save(*args)
        self.assertFalse(self.path.parent.exists())
        self.store.save('Existing', BOUNDS, OPTIONS)
        before = self.path.read_bytes()
        for args in invalid:
            with self.subTest(name=args[0]), self.assertRaises(ValueError):
                self.store.save(*args)
        self.assertEqual(self.path.read_bytes(), before)

    def test_snapshot_validation_keeps_previous_record(self):
        saved = self.store.save('Area', BOUNDS, OPTIONS, preview())
        bad_bounds = preview([-90, 30, -89, 31])
        blank_time = dict(preview(), checked_utc=' ')
        missing_layer = preview()
        del missing_layer['map']
        bad_layer = dict(preview(), cell=[])
        bad_note = preview()
        bad_note['cell']['note'] = None
        different_options = dict(preview(), check_options=dict(OPTIONS, verify_map=False))
        nonfinite = dict(preview(), provenance={'unexpected': float('nan')})
        invalid_key = dict(preview(), provenance={1: 'non-string JSON key'})
        invalid_value = dict(preview(), provenance={'value': ('tuple',)})
        before = self.path.read_bytes()
        for value in ([], bad_bounds, blank_time, missing_layer, bad_layer, bad_note,
                      different_options, nonfinite, invalid_key, invalid_value):
            with self.subTest(snapshot=repr(value)[:60]), self.assertRaises(ValueError):
                self.store.save('Area', BOUNDS, OPTIONS, value,
                                area_id=saved['area_id'], expected_revision=saved['revision'])
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.store.get(saved['area_id']), saved)

    def test_snapshot_size_cap_is_checked_before_disk_creation(self):
        large = dict(preview(), notes='x' * MAX_SNAPSHOT_BYTES)
        with self.assertRaisesRegex(ValueError, 'size limit'):
            self.store.save('Area', BOUNDS, OPTIONS, large)
        self.assertFalse(self.path.parent.exists())

    def test_invalid_ids_and_revisions_fail_without_modifying_store(self):
        saved = self.store.save('Area', BOUNDS, OPTIONS)
        before = self.path.read_bytes()
        for bad_id in ('../area', '', 'no-id', 2, '00000000000000000000000000000000'):
            with self.subTest(area_id=bad_id):
                with self.assertRaises(ValueError):
                    self.store.get(bad_id)
                with self.assertRaises(ValueError):
                    self.store.save('Edit', BOUNDS, OPTIONS, area_id=bad_id, expected_revision=1)
                with self.assertRaises(ValueError):
                    self.store.delete(bad_id, expected_revision=1)
        for revision in (None, 0, -1, True, '1'):
            with self.subTest(revision=revision), self.assertRaises(ValueError):
                self.store.save('Edit', BOUNDS, OPTIONS, area_id=saved['area_id'], expected_revision=revision)
        with self.assertRaises(ValueError):
            self.store.save('New', BOUNDS, OPTIONS, expected_revision=1)
        self.assertEqual(self.path.read_bytes(), before)

    def test_unknown_database_and_corrupt_saved_record_are_reported(self):
        self.path.parent.mkdir()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('CREATE TABLE unrelated (name TEXT)')
        before = self.path.read_bytes()
        with self.assertRaisesRegex(ValueError, 'format'):
            self.store.list()
        with self.assertRaisesRegex(ValueError, 'format'):
            self.store.save('Area', BOUNDS, OPTIONS)
        self.assertEqual(self.path.read_bytes(), before)
        self.path.unlink()
        saved = self.store.save('Area', BOUNDS, OPTIONS)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('UPDATE field_areas SET document = ? WHERE area_id = ?', ('[]', saved['area_id']))
        with self.assertRaisesRegex(ValueError, 'invalid'):
            self.store.get(saved['area_id'])
        with self.assertRaisesRegex(ValueError, 'invalid'):
            self.store.list()


if __name__ == '__main__':
    unittest.main()
