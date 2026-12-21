"""Calculator charts are drawn from the calculators' own maths, never invented."""
import math
import unittest
from unittest import mock

from veilbreaker import field_tools
from veilbreaker.calculator_charts import NOTICE, chart_data


def defaults(tool_id, **changes):
    values = {field.key: field.default for field in field_tools.REGISTRY[tool_id].fields}
    values.update(changes)
    return values


def snapshot(tool_id, **changes):
    return field_tools.calculate(tool_id, defaults(tool_id, **changes))


CURVE_OUTPUTS = {
    'fspl': 'Free-space path loss (dB)',
    'noise': 'Thermal noise (dBm)',
    'cable_loss': 'Total feed loss (dB)',
    'return_loss': 'Reflected power (%)',
    'vswr': 'Reflected power (%)',
    'polarization': 'Relative received power (%)',
    'tcp_bdp': 'Bandwidth-delay product (bytes)',
    'tcp_window_rate': 'Window-limited rate (Mbit/s)',
}


def finite_points(chart):
    values = list(chart['x']) + list(chart['y']) + list(chart['marker'])
    return all(math.isfinite(value) for value in values)


class SweepChartTests(unittest.TestCase):
    def test_marker_matches_calculator_output(self):
        for tool_id, output in CURVE_OUTPUTS.items():
            with self.subTest(tool=tool_id):
                result = snapshot(tool_id)
                chart = chart_data(result)
                self.assertEqual(chart['kind'], 'curve')
                expected = result['outputs'][output]
                self.assertTrue(math.isclose(chart['marker'][1], expected, rel_tol=1e-9, abs_tol=1e-12))
                self.assertEqual(len(chart['x']), len(chart['y']))
                self.assertGreater(len(chart['x']), 10)

    def test_every_sweep_point_comes_from_calculate(self):
        chart = chart_data(snapshot('fspl', frequency=2400, distance=1))
        for x, y in zip(chart['x'], chart['y']):
            expected = field_tools.calculate('fspl', {'frequency': 2400, 'distance': x})['outputs']['Free-space path loss (dB)']
            self.assertTrue(math.isclose(y, expected, rel_tol=1e-12))
        self.assertIn(1.0, chart['x'])
        self.assertTrue(chart['log_x'])
        self.assertIn('+6 dB per doubling of distance', chart['annotations'])

    def test_invalid_sweep_points_are_skipped(self):
        # 1 MHz: free-space loss is negative (outside the model) below about 0.024 km.
        chart = chart_data(snapshot('fspl', frequency=1, distance=0.05))
        self.assertIsNotNone(chart)
        self.assertTrue(finite_points(chart))
        self.assertLess(len(chart['x']), 41)
        for x in chart['x']:
            field_tools.calculate('fspl', {'frequency': 1, 'distance': x})
        result = snapshot('fspl')
        with mock.patch.object(field_tools, 'calculate', side_effect=ValueError('outside model')):
            self.assertIsNone(chart_data(result))

    def test_extreme_inputs_give_finite_points(self):
        cases = [('vswr', {'vswr': 1}), ('vswr', {'vswr': 10000}), ('polarization', {'angle': 90}),
                 ('return_loss', {'return_loss': 0.01}), ('return_loss', {'return_loss': 120}),
                 ('tcp_window_rate', {'rtt': 0.001}), ('cable_loss', {'length': 0}),
                 ('noise', {'bandwidth': 0.000001}), ('tcp_bdp', {'bandwidth': 1_000_000, 'rtt': 1_000_000})]
        for tool_id, changes in cases:
            with self.subTest(tool=tool_id, **changes):
                chart = chart_data(snapshot(tool_id, **changes))
                self.assertIsNotNone(chart)
                self.assertTrue(finite_points(chart))
                if chart['log_x']:
                    self.assertTrue(all(x > 0 for x in chart['x']))
                if chart['log_y']:
                    self.assertTrue(all(y > 0 for y in chart['y']))

    def test_window_rate_shows_path_ceiling(self):
        chart = chart_data(snapshot('tcp_window_rate', path_rate=50))
        self.assertEqual(chart['cap'], 50)
        self.assertEqual(chart['cap_label'], 'Path rate ceiling')
        self.assertTrue(chart['log_x'] and chart['log_y'])

    def test_noise_annotation_states_receiver_noise(self):
        result = snapshot('noise')
        chart = chart_data(result)
        receiver = format(result['outputs']['Input-referred receiver noise (dBm)'], '.4g')
        self.assertTrue(any(receiver in note for note in chart['annotations']))

    def test_non_chart_tools_return_none(self):
        self.assertIsNone(chart_data(snapshot('cascade_nf')))
        self.assertIsNone(chart_data(snapshot('fiber_budget')))
        self.assertIsNone(chart_data(None))

    def test_notice_and_summary(self):
        for tool_id in CURVE_OUTPUTS:
            with self.subTest(tool=tool_id):
                chart = chart_data(snapshot(tool_id))
                self.assertEqual(NOTICE, 'Calculated from entered values · not a measurement')
                self.assertEqual(chart['notice'], NOTICE)
                self.assertIn(format(chart['marker'][1], '.4g'), chart['summary'])


if __name__ == '__main__':
    unittest.main()
