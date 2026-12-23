"""Geographic and antenna-downtilt calculators: independent reference values."""
import math
import unittest

from veilbreaker import field_tools, tool_registry
from veilbreaker.cell_matching import distance_bearing as matching_distance_bearing
from veilbreaker.geodesy import distance_bearing, format_ddm, format_dms, utm

try:
    import pyproj
except ImportError:  # optional terrain dependency
    pyproj = None


def calc(tool_id, **inputs):
    return field_tools.calculate(tool_id, inputs)


class GeodesyTests(unittest.TestCase):
    def test_matching_reuses_the_same_distance_function(self):
        self.assertIs(matching_distance_bearing, distance_bearing)

    def test_quarter_meridian_on_the_mean_sphere(self):
        distance, bearing = distance_bearing(0, 0, 0, 90)
        self.assertAlmostEqual(distance, math.pi / 2 * 6371008.8, places=3)
        self.assertAlmostEqual(bearing, 0.0, places=9)

    def test_dms_rounding_carries_into_minutes_and_degrees(self):
        self.assertEqual(format_dms(34.7302, 'lat'), '34° 43′ 48.72″ N')
        self.assertEqual(format_dms(-86.5861, 'lon'), '86° 35′ 09.96″ W')
        self.assertEqual(format_dms(10.999999999, 'lat'), '11° 00′ 00.00″ N')
        self.assertEqual(format_ddm(-33.5, 'lat'), '33° 30.0000′ S')

    def test_utm_reference_points(self):
        zone, band, easting, northing = utm(0.0, 3.0)
        self.assertEqual((zone, band), (31, 'N'))
        self.assertAlmostEqual(easting, 500000.0, places=3)
        self.assertAlmostEqual(northing, 0.0, places=3)
        zone, band, easting, northing = utm(0.0, 0.0)
        self.assertEqual(zone, 31)
        self.assertAlmostEqual(easting, 166021.443, places=2)

    def test_utm_zone_exceptions_and_limits(self):
        self.assertEqual(utm(60.0, 5.0)[0], 32)      # Norway
        self.assertEqual(utm(78.0, 10.0)[0], 33)     # Svalbard
        self.assertEqual(utm(78.0, 25.0)[0], 35)
        self.assertEqual(utm(-45.0, 180.0)[0], 60)
        self.assertEqual(utm(83.9, 0.0)[1], 'X')
        self.assertEqual(utm(-80.0, 0.0)[1], 'C')
        self.assertIsNone(utm(84.0, 0.0))
        self.assertIsNone(utm(-80.5, 0.0))

    @unittest.skipIf(pyproj is None, 'pyproj not installed')
    def test_utm_matches_pyproj_within_a_millimetre(self):
        for lat, lon in ((34.7302, -86.5861), (-33.8688, 151.2093), (47.6, -122.33), (64.0, -150.0),
                         (-79.9, 2.9), (83.5, 40.0), (1e-6, -177.0), (25.0, -80.9)):
            zone, _band, easting, northing = utm(lat, lon)
            south = lat < 0
            crs = pyproj.CRS.from_dict({'proj': 'utm', 'zone': zone, 'south': south, 'ellps': 'WGS84'})
            x, y = pyproj.Transformer.from_crs('EPSG:4326', crs, always_xy=True).transform(lon, lat)
            with self.subTest(lat=lat, lon=lon):
                self.assertLess(abs(x - easting), 0.001)
                self.assertLess(abs(y - northing), 0.001)


class GeoCalculatorTests(unittest.TestCase):
    def test_registered_with_categories(self):
        records = {r.target_id: r.category for r in tool_registry.build_registry() if r.kind == 'calculator'}
        for key in ('distance_bearing', 'coordinates', 'dms_to_decimal'):
            self.assertEqual(records[key], 'Satellite & GNSS')
        self.assertEqual(records['downtilt'], 'RF')

    def test_distance_and_bearings(self):
        result = calc('distance_bearing', lat1=34.7302, lon1=-86.5861, lat2=33.5186, lon2=-86.8104)
        out = result['outputs']
        distance, bearing = distance_bearing(-86.5861, 34.7302, -86.8104, 33.5186)
        self.assertAlmostEqual(out['Great-circle distance (km)'], distance / 1000)
        self.assertAlmostEqual(out['Initial bearing (° true)'], bearing)
        back = distance_bearing(-86.8104, 33.5186, -86.5861, 34.7302)[1]
        self.assertAlmostEqual(out['Bearing back from point 2 (° true)'], back)
        self.assertTrue(185 < out['Initial bearing (° true)'] < 195)  # Birmingham is SSW of Huntsville
        self.assertIn('magnetic', result['limitations'])

    def test_coincident_points_have_no_bearing(self):
        result = calc('distance_bearing', lat1=10, lon1=20, lat2=10, lon2=20)
        self.assertEqual(result['outputs'], {'Great-circle distance (km)': 0.0})
        self.assertIn('Bearing undefined: the points coincide.', result['result_notes'])

    def test_coordinate_formats(self):
        result = calc('coordinates', latitude=34.7302, longitude=-86.5861)
        zone, band, easting, northing = utm(34.7302, -86.5861)
        self.assertEqual(result['outputs'], {'UTM zone': zone, 'UTM easting (m)': easting, 'UTM northing (m)': northing})
        notes = result['result_notes']
        self.assertIn('DMS: 34° 43′ 48.72″ N, 86° 35′ 09.96″ W', notes)
        self.assertIn(f'UTM: {zone}{band} {easting:.1f} E {northing:.1f} N (WGS 84)', notes)
        self.assertTrue(any(note.startswith('DDM: 34° 43.8120′ N') for note in notes))

    def test_coordinates_outside_utm(self):
        result = calc('coordinates', latitude=85, longitude=0)
        self.assertEqual(result['outputs'], {})
        self.assertTrue(any('Outside UTM' in note for note in result['result_notes']))

    def test_dms_to_decimal(self):
        out = calc('dms_to_decimal', degrees=86, minutes=35, seconds=9.96, hemisphere=-1)['outputs']
        self.assertAlmostEqual(out['Decimal degrees'], -86.5861, places=9)
        with self.assertRaisesRegex(ValueError, 'Hemisphere'):
            calc('dms_to_decimal', degrees=1, minutes=0, seconds=0, hemisphere=0.5)

    def test_downtilt_geometry(self):
        out = calc('downtilt', antenna_height=30, target_height=1.5, ground_difference=0, distance=1, beamwidth=10)['outputs']
        tilt = math.degrees(math.atan(28.5 / 1000))
        self.assertAlmostEqual(out['Downtilt to target (°)'], tilt)
        self.assertAlmostEqual(out['Inner −3 dB edge (km)'], 28.5 / math.tan(math.radians(tilt + 5)) / 1000)
        self.assertNotIn('Outer −3 dB edge (km)', out)
        result = calc('downtilt', antenna_height=30, target_height=1.5, ground_difference=0, distance=0.2, beamwidth=6)
        tilt = math.degrees(math.atan(28.5 / 200))
        self.assertAlmostEqual(result['outputs']['Outer −3 dB edge (km)'], 28.5 / math.tan(math.radians(tilt - 3)) / 1000)

    def test_downtilt_requires_antenna_above_target(self):
        with self.assertRaisesRegex(ValueError, 'not above'):
            calc('downtilt', antenna_height=5, target_height=10, ground_difference=0, distance=1, beamwidth=10)

    def test_snapshot_text_includes_notes(self):
        text = field_tools.format_snapshot(calc('coordinates', latitude=-33.8688, longitude=151.2093))
        self.assertIn('33° 52′ 07.68″ S', text)


if __name__ == '__main__':
    unittest.main()
