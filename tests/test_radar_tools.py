import unittest

from veilbreaker import field_tools
from veilbreaker.radar_tools import REGISTRY, calculate
from veilbreaker.references import by_slug
from veilbreaker.tool_registry import build_registry


class RadarToolTests(unittest.TestCase):
    def test_radome_values(self):
        out = calculate('radome', {'frequency': 24.125, 'permittivity': 2.0, 'order': 1})['outputs']
        self.assertAlmostEqual(out['Radome thickness (mm)'], 4.393, delta=0.001)
        self.assertAlmostEqual(out['Radome-to-antenna spacing (mm)'], 6.213, delta=0.001)
        self.assertAlmostEqual(out['Wavelength in material (mm)'], 8.787, delta=0.001)
        out60 = calculate('radome', {'frequency': 60, 'permittivity': 2.6, 'order': 1})['outputs']
        self.assertAlmostEqual(out60['Radome thickness (mm)'], 1.549, delta=0.001)
        self.assertAlmostEqual(out60['Radome-to-antenna spacing (mm)'], 2.498, delta=0.001)
        doubled = calculate('radome', {'frequency': 60, 'permittivity': 2.6, 'order': 2})['outputs']
        self.assertAlmostEqual(doubled['Radome thickness (mm)'], 2 * out60['Radome thickness (mm)'], places=9)
        self.assertAlmostEqual(doubled['Radome-to-antenna spacing (mm)'], 2 * out60['Radome-to-antenna spacing (mm)'], places=9)
        with self.assertRaisesRegex(ValueError, 'whole number'):
            calculate('radome', {'frequency': 60, 'permittivity': 2.6, 'order': 1.5})
        snapshot = calculate('radome', {'frequency': 24.125, 'permittivity': 2.0, 'order': 1})
        self.assertEqual(snapshot['kind'], 'calculated estimate')
        self.assertIn('299,792,458', snapshot['method'])
        self.assertIn('loss tangent', snapshot['limitations'])

    def test_range_resolution_values(self):
        self.assertAlmostEqual(calculate('fmcw_range_resolution', {'bandwidth': 250})['outputs']['Range resolution (cm)'], 59.96, delta=0.005)
        self.assertAlmostEqual(calculate('fmcw_range_resolution', {'bandwidth': 6000})['outputs']['Range resolution (cm)'], 2.498, delta=0.0005)
        with self.assertRaises(ValueError):
            calculate('fmcw_range_resolution', {'bandwidth': 0})

    def test_registered_in_rf(self):
        self.assertEqual(set(REGISTRY), {'radome', 'fmcw_range_resolution'})
        for key in REGISTRY:
            self.assertIn(key, field_tools.REGISTRY)
            self.assertEqual(field_tools.calculate(key, {f.key: f.default for f in REGISTRY[key].fields})['tool_id'], key)
        records = {record.target_id: record for record in build_registry() if record.kind == 'calculator'}
        self.assertEqual(records['radome'].category, 'RF')
        self.assertEqual(records['fmcw_range_resolution'].category, 'RF')

    def test_article_structure(self):
        article = by_slug('mmwave-presence-radar')
        self.assertEqual(article.reviewed, '2026-12-23')
        body = article.body
        for heading in ('What you can observe', 'What you can measure', 'Assumptions to state', 'Practical next test',
                        'In Veilbreaker', 'Limitations', 'Sources'):
            self.assertIn(heading, body)
        for fragment in ('24.0–24.25 GHz', '±60°', '59.96 cm', '2.50 cm', '4.39 mm', 'community-documented',
                         'do not install them'):
            self.assertIn(fragment, body)
        self.assertIn('radome', article.related_tools)
        self.assertIn('fmcw_range_resolution', article.related_tools)
        for word in ('transmit', 'jam'):
            self.assertNotIn(word, body.casefold())


if __name__ == '__main__':
    unittest.main()
