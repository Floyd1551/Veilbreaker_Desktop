import json
import tempfile
import unittest
from pathlib import Path

try:
    import rasterio  # noqa: F401
    from tests.test_terrain_raster import make_dem
except ImportError:
    rasterio = None

from veilbreaker.regional_packs import RegionalPackStore


def structures(path, duplicate=False):
    features = [dict(type='Feature', geometry=dict(type='Point', coordinates=[-96.95, 32.95]),
                     properties=dict(structure_id='ASR-100', owner='Example owner', height_agl_m=35,
                                     carrier='Unverified claim'))]
    if duplicate:
        features.append(features[0])
    path.write_text(json.dumps(dict(type='FeatureCollection', features=features)), encoding='utf-8')


class RegionalPackTests(unittest.TestCase):
    @unittest.skipIf(rasterio is None, 'terrain dependency unavailable')
    def test_terrain_install_coverage_verify_and_remove(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'dem.tif'
            make_dem(source)
            store = RegionalPackStore(root / 'packs')
            metadata = dict(name='Dallas test DEM', source='Synthetic source', license='Test only',
                            source_date='2026-10-27', vertical_datum='NAVD88', units='m')
            row = store.install_local('terrain', source, metadata, lambda: False)
            self.assertEqual(row['kind'], 'terrain')
            self.assertEqual(row['vertical_datum'], 'NAVD88')
            self.assertEqual(row['bounds_wgs84'], [-97.0, 32.99, -96.99, 33.0])
            self.assertEqual(row['coverage_note'], 'Raster bounds; no-data gaps may exist.')
            self.assertEqual(len(store.list_packs()), 1)
            self.assertEqual(store.list_packs()[0]['status'], 'available')
            self.assertTrue(store.verify(row['pack_id']))
            pack_file = store.data_path(row['pack_id'])
            self.assertTrue(pack_file.is_file())
            pack_file.write_bytes(b'changed')
            self.assertFalse(store.verify(row['pack_id']))
            self.assertEqual(store.list_packs()[0]['status'], 'changed-size')
            store.remove(row['pack_id'])
            self.assertEqual(store.list_packs(), [])
            self.assertTrue(source.is_file())

    @unittest.skipIf(rasterio is None, 'terrain dependency unavailable')
    def test_truncated_terrain_is_rejected_and_existing_pack_kept(self):
        # An interrupted copy keeps a readable header but loses raster data. It
        # must not become a checksummed "available" pack that fails later in LOS.
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'dem.tif'
            make_dem(source)
            store = RegionalPackStore(root / 'packs')
            metadata = dict(name='Dallas test DEM', source='Synthetic source', license='Test only',
                            source_date='2026-10-27', vertical_datum='NAVD88', units='m')
            original = store.install_local('terrain', source, metadata, lambda: False)
            data = source.read_bytes()
            for cut in (len(data) // 2, len(data) - 16):
                with self.subTest(kept_bytes=cut):
                    truncated = root / f'truncated-{cut}.tif'
                    truncated.write_bytes(data[:cut])
                    with self.assertRaisesRegex(ValueError, 'truncated or unreadable'):
                        store.install_local('terrain', truncated, metadata, lambda: False)
            self.assertEqual([row['pack_id'] for row in store.list_packs()], [original['pack_id']])
            self.assertTrue(store.verify(original['pack_id']))
            self.assertEqual(list((root / 'packs').glob('.staging-*')), [])

    @unittest.skipIf(rasterio is None, 'terrain dependency unavailable')
    def test_terrain_read_check_can_be_cancelled(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'dem.tif'
            make_dem(source)
            store = RegionalPackStore(root / 'packs')
            metadata = dict(name='Dallas test DEM', source='Synthetic source', license='Test only',
                            source_date='2026-10-27', vertical_datum='NAVD88', units='m')
            phases = []
            def progress(value):
                phases.append(value.get('phase'))
            cancel = lambda: 'check' in phases
            with self.assertRaisesRegex(ValueError, 'cancelled'):
                store.install_local('terrain', source, metadata, cancel, progress)
            self.assertEqual(store.list_packs(), [])
            self.assertEqual(list((root / 'packs').glob('.staging-*')), [])

    def test_structures_are_separate_references_with_declared_extent(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'towers.geojson'
            structures(source)
            store = RegionalPackStore(root / 'packs')
            meta = dict(name='Dallas structures', source='Operator fixture', license='Test only',
                        source_date='2026-10-27', bounds_wgs84=[-97.1, 32.8, -96.8, 33.1])
            row = store.install_local('structures', source, meta, lambda: False)
            self.assertEqual(row['record_count'], 1)
            self.assertIn('not completeness', row['coverage_note'])
            nearby = store.query_structures(row['pack_id'], [-97, 32.9, -96.9, 33])
            self.assertEqual(nearby[0]['structure_id'], 'ASR-100')
            self.assertNotIn('carrier', nearby[0])
            self.assertEqual(store.query_structures(row['pack_id'], [-95, 32, -94, 33]), [])
            self.assertEqual(store.list_packs()[0]['status'], 'available')

    def test_bad_or_cancelled_install_keeps_existing_pack(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'towers.geojson'
            structures(source)
            store = RegionalPackStore(root / 'packs')
            meta = dict(name='Dallas structures', source='Operator fixture', license='Test only',
                        source_date='2026-10-27', bounds_wgs84=[-97.1, 32.8, -96.8, 33.1])
            original = store.install_local('structures', source, meta, lambda: False)
            structures(source, duplicate=True)
            with self.assertRaisesRegex(ValueError, 'duplicate'):
                store.install_local('structures', source, meta, lambda: False)
            with self.assertRaisesRegex(ValueError, 'cancelled'):
                store.install_local('structures', source, meta, lambda: True)
            self.assertEqual([row['pack_id'] for row in store.list_packs()], [original['pack_id']])
            self.assertEqual(len(list((root / 'packs').glob('.staging-*'))), 0)

    def install_two(self, root):
        source = root / 'towers.geojson'
        structures(source)
        store = RegionalPackStore(root / 'packs')
        meta = dict(name='Dallas structures', source='Operator fixture', license='Test only',
                    source_date='2026-10-27', bounds_wgs84=[-97.1, 32.8, -96.8, 33.1])
        first = store.install_local('structures', source, meta, lambda: False)
        second = store.install_local('structures', source, dict(meta, name='Second copy'), lambda: False)
        return store, first, second

    def test_corrupt_manifest_is_isolated_from_other_packs(self):
        with tempfile.TemporaryDirectory() as folder:
            store, first, second = self.install_two(Path(folder))
            (store.root / first['pack_id'] / 'manifest.json').write_text('{"schema_version": 1, "pack_id"', encoding='utf-8')
            rows = {row['pack_id']: row for row in store.list_packs()}
            self.assertEqual(rows[first['pack_id']]['status'], 'invalid manifest')
            self.assertEqual(rows[second['pack_id']]['status'], 'available')
            for call in (store.data_path, store.verify):
                with self.subTest(call=call.__name__), self.assertRaises(ValueError):
                    call(first['pack_id'])
            with self.assertRaises(ValueError):
                store.query_structures(first['pack_id'], [-97, 32.9, -96.9, 33])
            self.assertEqual(len(store.query_structures(second['pack_id'], [-97, 32.9, -96.9, 33])), 1)

    def test_same_size_corruption_is_caught_before_use(self):
        # Size alone cannot show a flipped byte; verify and structure queries hash.
        with tempfile.TemporaryDirectory() as folder:
            store, first, _second = self.install_two(Path(folder))
            path = store.root / first['pack_id'] / 'structures.geojson'
            data = bytearray(path.read_bytes())
            index = data.index(b'ASR-100') + 4
            data[index] = ord('9')
            path.write_bytes(bytes(data))
            row = {row['pack_id']: row for row in store.list_packs()}[first['pack_id']]
            self.assertEqual(row['status'], 'available', 'list_packs checks size only')
            self.assertFalse(store.verify(first['pack_id']))
            with self.assertRaisesRegex(ValueError, 'checksum'):
                store.query_structures(first['pack_id'], [-97, 32.9, -96.9, 33])

    def test_interrupted_install_leftovers_are_not_packs(self):
        # A crash can leave staging folders and download files behind.
        with tempfile.TemporaryDirectory() as folder:
            store, first, second = self.install_two(Path(folder))
            (store.root / ('.staging-' + 'a' * 32)).mkdir()
            (store.root / ('.staging-' + 'a' * 32) / 'structures.geojson').write_text('{}', encoding='utf-8')
            (store.root / '.download-0123.geojson').write_bytes(b'partial')
            self.assertEqual(sorted(row['pack_id'] for row in store.list_packs()), sorted([first['pack_id'], second['pack_id']]))
            self.assertTrue(all(row['status'] == 'available' for row in store.list_packs()))

    def test_install_reclaims_day_old_leftovers_only(self):
        # Terrain leftovers can be gigabytes; a transfer still running keeps
        # touching its files, so only leftovers untouched for a day are removed.
        import os
        import time
        with tempfile.TemporaryDirectory() as folder:
            store, first, _second = self.install_two(Path(folder))
            old_staging = store.root / ('.staging-' + 'b' * 32)
            old_staging.mkdir()
            (old_staging / 'terrain.tif').write_bytes(b'x' * 1024)
            old_download = store.root / '.download-old.tif'
            old_download.write_bytes(b'x' * 1024)
            fresh_download = store.root / '.download-fresh.tif'
            fresh_download.write_bytes(b'x')
            stale = time.time() - 2 * 86400
            for path in (old_staging / 'terrain.tif', old_staging, old_download):
                os.utime(path, (stale, stale))
            outside = Path(folder) / '.staging-elsewhere'
            outside.mkdir()
            os.utime(outside, (stale, stale))
            source = Path(folder) / 'towers.geojson'
            meta = dict(name='Third', source='Operator fixture', license='Test only',
                        source_date='2026-10-27', bounds_wgs84=[-97.1, 32.8, -96.8, 33.1])
            store.install_local('structures', source, meta, lambda: False)
            self.assertFalse(old_staging.exists())
            self.assertFalse(old_download.exists())
            self.assertTrue(fresh_download.exists())
            self.assertTrue(outside.exists())
            self.assertTrue(store.verify(first['pack_id']))

    def test_structure_crs_and_overbroad_extent_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'towers.geojson'
            structures(source)
            data = json.loads(source.read_text(encoding='utf-8'))
            data['crs'] = {'type': 'name', 'properties': {'name': 'EPSG:3857'}}
            source.write_text(json.dumps(data), encoding='utf-8')
            store = RegionalPackStore(root / 'packs')
            meta = dict(name='Bad structures', source='Operator fixture', license='Test only',
                        source_date='2026-10-27', bounds_wgs84=[-97.1, 32.8, -96.8, 33.1])
            with self.assertRaisesRegex(ValueError, 'WGS84'):
                store.install_local('structures', source, meta, lambda: False)
            structures(source)
            with self.assertRaisesRegex(ValueError, 'regional'):
                store.install_local('structures', source, dict(meta, bounds_wgs84=[-180, -90, 180, 90]), lambda: False)


if __name__ == '__main__':
    unittest.main()
