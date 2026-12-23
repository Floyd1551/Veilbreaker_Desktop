"""Full-resolution terrain no-data scan: every pixel inside the area is read."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from veilbreaker.regional_packs import RegionalPackStore
from tests.test_terrain_raster import make_dem, rasterio

if rasterio is not None:
    import numpy as np
    from rasterio.transform import from_origin
    from veilbreaker.terrain_area_sample import sample_area, scan_area

AREA = [-97, 32.99, -96.99, 33]   # exactly the 100 x 100 fixture raster


@unittest.skipIf(rasterio is None, 'terrain dependencies unavailable')
class TerrainAreaScanTests(unittest.TestCase):
    def install(self, store, source, datum='NAVD88'):
        store.install_local('terrain', source, dict(name=source.stem, source='Fixture', license='Test',
                            source_date='2026-10-29', vertical_datum=datum, units='m'), lambda: False)

    def store(self, root, nodata=False):
        source = Path(root) / 'dem.tif'
        make_dem(source, nodata)
        store = RegionalPackStore(Path(root) / 'packs')
        self.install(store, source)
        return store

    def test_every_pixel_is_counted(self):
        with tempfile.TemporaryDirectory() as folder:
            result = scan_area(self.store(folder, nodata=True), AREA, lambda: False)
        self.assertEqual(result['status'], 'scanned')
        self.assertEqual((result['pixels'], result['valid'], result['nodata']), (10000, 9000, 1000))
        self.assertEqual((result['filled_by_overlap'], result['unchecked']), (0, 0))
        self.assertEqual(result['pack_count'], 1)
        self.assertIn('Every terrain pixel', result['note'])
        lon, lat = result['examples'][0]
        self.assertTrue(-96.9955 < lon < -96.9945 and 32.99 < lat < 33)

    def test_partial_area_counts_only_pixels_whose_centres_fall_inside(self):
        with tempfile.TemporaryDirectory() as folder:
            result = scan_area(self.store(folder, nodata=True), [-97, 32.99, -96.995, 33], lambda: False)
        self.assertEqual((result['pixels'], result['nodata']), (5000, 500))

    def test_isolated_hole_missed_by_the_sparse_grid_is_found(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'hole.tif'
            data = np.full((100, 100), 100, dtype='float32'); data[17, 63] = -9999
            with rasterio.open(source, 'w', driver='GTiff', width=100, height=100, count=1, dtype='float32',
                               crs='EPSG:4326', transform=from_origin(-97, 33, .0001, .0001), nodata=-9999) as ds:
                ds.write(data, 1)
            store = RegionalPackStore(Path(folder) / 'packs'); self.install(store, source)
            self.assertEqual(sample_area(store, AREA, lambda: False)['missing'], 0)
            result = scan_area(store, AREA, lambda: False)
        self.assertEqual(result['nodata'], 1)
        self.assertEqual(result['examples'], [[-96.99365, 32.99825]])

    def test_overlapping_pack_fills_holes_and_mixed_datums_are_reported(self):
        with tempfile.TemporaryDirectory() as folder:
            store = self.store(folder, nodata=True)
            second = Path(folder) / 'second.tif'; make_dem(second)
            self.install(store, second, datum='Other')
            result = scan_area(store, AREA, lambda: False)
        self.assertEqual((result['pixels'], result['nodata'], result['filled_by_overlap']), (20000, 0, 1000))
        self.assertFalse(result['compatible'])

    def test_cross_check_limit_reports_unchecked_holes(self):
        with tempfile.TemporaryDirectory() as folder:
            store = self.store(folder, nodata=True)
            second = Path(folder) / 'second.tif'; make_dem(second, nodata=True)
            self.install(store, second)
            with patch('veilbreaker.terrain_area_sample.MAX_CROSS_CHECKS', 300):
                result = scan_area(store, AREA, lambda: False)
        self.assertEqual(result['unchecked'], 1700)
        self.assertEqual(result['nodata'] + result['filled_by_overlap'] + result['unchecked'], 2000)
        self.assertEqual(result['filled_by_overlap'], 0)
        self.assertIn('not cross-checked', result['note'])

    def test_limits_cancellation_and_empty_store(self):
        with tempfile.TemporaryDirectory() as folder:
            store = self.store(folder)
            with patch('veilbreaker.terrain_area_sample.MAX_SCAN_PIXELS', 9999), self.assertRaisesRegex(ValueError, 'smaller area'):
                scan_area(store, AREA, lambda: False)
            with self.assertRaisesRegex(ValueError, 'cancel'):
                scan_area(store, AREA, lambda: True)
            empty = scan_area(RegionalPackStore(Path(folder) / 'none'), AREA, lambda: False)
        self.assertEqual((empty['status'], empty['pixels']), ('no terrain packs', 0))


if __name__ == '__main__':
    unittest.main()
