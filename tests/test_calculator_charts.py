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


class StepLayoutScaleChartTests(unittest.TestCase):
    def test_step_charts_end_at_calculator_output(self):
        eirp = snapshot('eirp')
        chart = chart_data(eirp)
        self.assertEqual(chart['kind'], 'steps')
        self.assertEqual([step[0] for step in chart['steps']], ['TX power', 'TX antenna gain', 'TX feed loss'])
        self.assertEqual(chart['steps'][-1][2], eirp['outputs']['EIRP (dBm)'])
        self.assertEqual(chart['final'], eirp['outputs']['EIRP (dBm)'])
        budget = snapshot('link_budget')
        chart = chart_data(budget)
        self.assertEqual(len(chart['steps']), 7)
        self.assertEqual(chart['steps'][-1][2], budget['outputs']['Estimated received power (dBm)'])
        for previous, step in zip(chart['steps'], chart['steps'][1:]):
            self.assertTrue(math.isclose(step[2], previous[2] + step[1], abs_tol=1e-9))
        latency = snapshot('latency_budget')
        chart = chart_data(latency)
        self.assertEqual(chart['kind'], 'stack')
        self.assertEqual(len(chart['segments']), 5)
        self.assertEqual(chart['total'], latency['outputs']['One-way budget (ms)'])
        mtu = snapshot('mtu_mss', encapsulation=8)
        chart = chart_data(mtu)
        self.assertEqual(chart['kind'], 'layout')
        self.assertEqual([segment[0] for segment in chart['segments']],
                         ['Encapsulation', 'IP header', 'TCP header', 'TCP payload (MSS)'])
        self.assertEqual(chart['total'], mtu['inputs']['mtu'])
        self.assertEqual(sum(segment[1] for segment in chart['segments']), mtu['inputs']['mtu'])
        self.assertEqual(chart['segments'][-1][1], mtu['outputs']['TCP MSS (bytes)'])

    def test_link_budget_shortfall(self):
        chart = chart_data(snapshot('link_budget', sensitivity=-40))
        self.assertTrue(chart['shortfall'])
        self.assertEqual(chart['reference'], -40)
        self.assertEqual(chart['reference_label'], 'Receiver sensitivity')
        self.assertFalse(chart_data(snapshot('link_budget'))['shortfall'])
        self.assertIsNone(chart_data(snapshot('eirp'))['reference'])

    def test_power_scale_marker(self):
        chart = chart_data(snapshot('power_w', power=1))
        self.assertEqual(chart['kind'], 'scale')
        self.assertEqual(chart['marker'], 30.0)
        self.assertEqual(chart['unit_marks'], [('1 pW', -90), ('1 nW', -60), ('1 µW', -30), ('1 mW', 0), ('1 W', 30), ('1 kW', 60)])
        for tool_id, value in (('power_mw', 1e-30), ('power_dbm', -300), ('power_dbm', 100), ('power_w', 1e7)):
            with self.subTest(tool=tool_id, power=value):
                chart = chart_data(snapshot(tool_id, power=value))
                self.assertTrue(math.isfinite(chart['marker']))
                self.assertIn(format(chart['marker'], '.4g'), chart['summary'])

    def test_wavelength_band(self):
        result = snapshot('wavelength', frequency=2400)
        chart = chart_data(result)
        self.assertEqual(chart['kind'], 'scale')
        self.assertEqual(chart['marker'], 2400)
        self.assertIn('UHF', chart['marker_label'])
        self.assertIn('VHF', chart_data(snapshot('wavelength', frequency=146))['marker_label'])
        self.assertIn('VHF', chart_data(snapshot('wavelength', frequency=300))['marker_label'])
        quarter = format(result['outputs']['Quarter wavelength (m)'], '.3g')
        self.assertEqual(quarter, '0.0312')
        self.assertTrue(any(quarter in note for note in chart['annotations']))
        self.assertEqual([mark[0] for mark in chart['unit_marks']][:2], ['3 kHz', '30 kHz'])
        for frequency in (0.001, 1_000_000):
            self.assertTrue(math.isfinite(chart_data(snapshot('wavelength', frequency=frequency))['marker']))

    def test_every_chart_has_notice_and_summary(self):
        for tool in field_tools.TOOLS:
            with self.subTest(tool=tool.key):
                chart = chart_data(snapshot(tool.key))
                if chart is not None:
                    self.assertEqual(chart['notice'], NOTICE)
                    self.assertTrue(chart['summary'])
                    self.assertTrue(chart['title'])


class CalculatorChartWidgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def tearDown(self):
        from PySide6.QtCore import QEvent
        from PySide6.QtWidgets import QApplication
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def test_every_chart_kind_paints(self):
        from veilbreaker.calculator_charts import CalculatorChart
        widget = CalculatorChart()
        kinds = set()
        try:
            cases = [snapshot(tool.key) for tool in field_tools.TOOLS]
            cases.append(snapshot('link_budget', sensitivity=-40))
            for result in cases:
                for width in (600, 300):
                    with self.subTest(tool=result['tool_id'], width=width):
                        widget.set_snapshot(result)
                        if widget.data is None:
                            self.assertTrue(widget.isHidden())
                            continue
                        kinds.add(widget.data['kind'])
                        widget.resize(width, 220)
                        # PySide re-raises paintEvent errors from grab().
                        self.assertFalse(widget.grab().isNull())
                        self.assertEqual(widget.accessibleName(), 'Calculated chart')
                        self.assertEqual(widget.accessibleDescription(), widget.data['summary'])
            self.assertEqual(kinds, {'curve', 'steps', 'stack', 'layout', 'scale'})
            widget.set_snapshot(None)
            self.assertIsNone(widget.data)
            self.assertTrue(widget.isHidden())
        finally:
            widget.deleteLater()

    def test_calculator_shows_chart_after_calculate_and_clears_on_edit(self):
        from veilbreaker.rf_tools_ui import RFToolsDialog
        dialog = RFToolsDialog(embedded=True)
        try:
            dialog.selector.setCurrentIndex(dialog.selector.findData('fspl'))
            dialog.run_calculation()
            self.assertIsNotNone(dialog.chart.data)
            self.assertFalse(dialog.chart.isHidden())
            dialog.inputs['distance'].setText('2')
            self.assertIsNone(dialog.chart.data)
            self.assertTrue(dialog.chart.isHidden())
        finally:
            dialog.deleteLater()

    def test_chart_and_diagram_coexist(self):
        from veilbreaker.rf_tools_ui import RFToolsDialog
        dialog = RFToolsDialog(embedded=True)
        try:
            dialog.selector.setCurrentIndex(dialog.selector.findData('polarization'))
            dialog.inputs['angle'].setText('45')
            dialog.run_calculation()
            self.assertIsNotNone(dialog.flow_diagram.data)
            self.assertIsNotNone(dialog.chart.data)
        finally:
            dialog.deleteLater()


if __name__ == '__main__':
    unittest.main()
