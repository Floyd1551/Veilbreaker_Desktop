"""Independent snapshot and real-painter tests for planning schematics."""
import copy
import os
import unittest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QFont, QFontDatabase, QImage, QPainter
from PySide6.QtWidgets import QApplication
from pathlib import Path

from veilbreaker.planning_diagrams import PlanningDiagram, diagram_data, diagram_rects


def snapshots():
    # Literal snapshots exercise the presentation boundary without calling the calculators.
    examples = (
        ('rf_loss_stack', dict(cable=2, connectors=1, splitters=3, attenuators=0, other=0), {
            'Total passive loss (dB)': 6,
            'Power delivered (%)': 25.1188643150958,
            'Linear loss ratio': 3.98107170553497}),
        ('sinr_margin', dict(signal=-80, noise=-90, interference=-90, required_sinr=10), {
            'Combined interference and noise (dBm)': -86.98970004336019,
            'SNR (dB)': 10,
            'SINR (dB)': 6.9897000433601875,
            'Margin above required SINR (dB)': -3.0102999566398125}),
        ('doppler_shift', dict(frequency=1000, radial_speed=30), {
            'One-way Doppler shift (Hz)': 100.06922855944562,
            'Fractional shift (ppm)': 0.10006922855944561,
            'Received frequency (MHz)': 1000.0001000692286}),
        ('power_density', dict(eirp=30, distance=10), {
            'Power density (W/m²)': 0.0007957747154594768,
            'Power density (mW/cm²)': 0.00007957747154594768,
            'Plane-wave electric field (V/m)': 0.5475324}),
        ('propagation_delay', dict(length=299.792458, velocity_factor=1), {
            'Propagation speed (m/s)': 299792458,
            'One-way propagation delay (µs)': 1,
            'Propagation-only two-way delay (µs)': 2,
            'Delay per metre (ns/m)': 3.3356409519815204}),
        ('optical_attenuator', dict(tx_min=0, tx_max=2, rx_sensitivity=-20, rx_max=-3,
                                   loss_min=1, loss_max=4, reserve=3), {
            'Weakest receive power (dBm)': -4,
            'Strongest receive power (dBm)': 1,
            'Minimum attenuation to avoid overload (dB)': 4,
            'Maximum attenuation preserving reserve (dB)': 13,
            'Attenuator window headroom (dB)': 9}),
    )
    return {key: dict(tool_id=key, version=1, title=key, kind='calculated estimate',
                      inputs=values, input_labels={}, outputs=outputs,
                      method='Synthetic input model for presentation tests.',
                      limitations='Schematic; no measured equipment or propagation.')
            for key, values, outputs in examples}


class PlanningDiagramDataTests(unittest.TestCase):
    def setUp(self):
        self.examples = snapshots()

    def test_loss_chain_retains_individual_components_and_snapshot_total(self):
        data = diagram_data(self.examples['rf_loss_stack'])
        self.assertEqual(data['losses'], [('Cable', 2), ('Connectors', 1), ('Splitters', 3),
                                         ('Attenuators', 0), ('Other', 0)])
        self.assertEqual(data['total_loss'], 6)
        self.assertEqual(data['delivered_percent'], 25.1188643150958)
        # The diagram presents the saved result, rather than recalculating a second answer.
        self.examples['rf_loss_stack']['outputs']['Total passive loss (dB)'] = 6.123456789012345
        self.assertEqual(diagram_data(self.examples['rf_loss_stack'])['total_loss'], 6.123456789012345)

    def test_sinr_presents_combined_noise_and_interference_and_shortfall(self):
        data = diagram_data(self.examples['sinr_margin'])
        self.assertEqual(data['powers'], [('Signal', -80), ('Noise', -90), ('Interference', -90),
                                         ('I + N', -86.98970004336019)])
        self.assertEqual(data['required_sinr'], 10)
        self.assertEqual(data['margin'], -3.0102999566398125)
        self.assertTrue(data['shortfall'])
        self.assertIn('shortfall', ' '.join(data['summary']).lower())

    def test_doppler_motion_direction_and_signed_shift_are_not_radar_doubled(self):
        sample = self.examples['doppler_shift']
        self.assertEqual(diagram_data(sample)['motion'], 'closing')
        self.assertEqual(diagram_data(sample)['shift_hz'], 100.06922855944562)
        sample['inputs']['radial_speed'] = -30
        sample['outputs']['One-way Doppler shift (Hz)'] = -100.06922855944562
        self.assertEqual(diagram_data(sample)['motion'], 'receding')
        self.assertEqual(diagram_data(sample)['shift_hz'], -100.06922855944562)
        sample['inputs']['radial_speed'] = 0
        sample['outputs']['One-way Doppler shift (Hz)'] = 0
        self.assertEqual(diagram_data(sample)['motion'], 'stationary')

    def test_inverse_square_comparison_identifies_selected_distance(self):
        data = diagram_data(self.examples['power_density'])
        self.assertEqual(data['distance_m'], 10)
        self.assertEqual(data['relative_density'], [(0.5, 4), (1, 1), (2, 0.25)])
        self.assertEqual(data['density_w_m2'], 0.0007957747154594768)
        self.assertIn('far-field', data['description'].lower())

    def test_cable_transit_preserves_one_way_and_propagation_only_round_trip(self):
        data = diagram_data(self.examples['propagation_delay'])
        self.assertEqual(data['length_m'], 299.792458)
        self.assertEqual(data['one_way_us'], 1)
        self.assertEqual(data['two_way_us'], 2)
        self.assertIn('propagation-only', data['description'].lower())

    def test_optical_window_compares_raw_receive_interval_to_reserved_limits(self):
        data = diagram_data(self.examples['optical_attenuator'])
        self.assertEqual(data['receive_interval'], (-4, 1))
        self.assertEqual(data['allowable_rx'], (-17, -3))
        self.assertEqual(data['attenuation_interval'], (4, 13))
        self.assertTrue(data['feasible'])
        self.assertEqual(data['headroom'], 9)

    def test_optical_infeasible_interval_is_preserved_without_choosing_component(self):
        sample = self.examples['optical_attenuator']
        sample['inputs']['loss_max'] = 19
        sample['outputs'].update({'Weakest receive power (dBm)': -19,
                                 'Maximum attenuation preserving reserve (dB)': -2,
                                 'Attenuator window headroom (dB)': -6})
        data = diagram_data(sample)
        self.assertFalse(data['feasible'])
        self.assertEqual(data['attenuation_interval'], (4, -2))
        self.assertIn('No feasible attenuator', ' '.join(data['summary']))

    def test_optical_canonical_negative_headroom_overrides_rounded_equal_bounds(self):
        sample = self.examples['optical_attenuator']
        sample['inputs'].update(tx_min=-.4, tx_max=.1, rx_sensitivity=-.8, rx_max=-.2,
                                loss_min=0, loss_max=5e-324, reserve=.1)
        sample['outputs'].update({
            'Weakest receive power (dBm)': -.4,
            'Strongest receive power (dBm)': .1,
            'Minimum attenuation to avoid overload (dB)': .3,
            'Maximum attenuation preserving reserve (dB)': .3,
            'Attenuator window headroom (dB)': -5e-324,
        })
        data = diagram_data(sample)
        self.assertFalse(data['feasible'])
        self.assertTrue(data['shortfall'])
        self.assertEqual(data['headroom'], -5e-324)
        self.assertIn('No feasible attenuator', data['description'])
        self.assertIn('-5e-324', data['description'])

    def test_exact_numeric_facts_and_model_are_accessible_and_detached(self):
        for sample in self.examples.values():
            with self.subTest(tool=sample['tool_id']):
                original = copy.deepcopy(sample)
                data = diagram_data(sample)
                self.assertEqual(sample, original)
                self.assertEqual(data['status_label'], 'Schematic · calculated estimate')
                for label, value in original['outputs'].items():
                    self.assertIn(label, data['description'])
                    self.assertIn(str(value), data['description'])
                self.assertIn(original['method'], data['description'])
                self.assertIn(original['limitations'], data['description'])
                sample['inputs'].clear()
                sample['outputs'].clear()
                self.assertEqual(data['inputs'], original['inputs'])
                self.assertEqual(data['outputs'], original['outputs'])

    def test_unsupported_missing_and_nonfinite_facts_never_draw_a_misleading_diagram(self):
        for sample in (None, {}, {'tool_id': 'fspl'}, {'tool_id': 'power_density'}):
            self.assertIsNone(diagram_data(sample))
        for change in ('kind', 'missing', 'nan', 'bool'):
            sample = copy.deepcopy(self.examples['sinr_margin'])
            if change == 'kind':
                sample['kind'] = 'measured'
            elif change == 'missing':
                del sample['outputs']['SINR (dB)']
            else:
                sample['inputs']['signal'] = float('nan') if change == 'nan' else True
            self.assertIsNone(diagram_data(sample))


class PlanningDiagramPainterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        # Windows' offscreen plugin has no system font discovery. Use real glyphs
        # when available so native render checks also exercise text fitting.
        if not QFontDatabase.families():
            font_path = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts' / 'segoeui.ttf'
            if font_path.is_file():
                QFontDatabase.addApplicationFont(str(font_path))
                cls.app.setFont(QFont('Segoe UI', 9))

    def test_geometry_and_real_render_fit_narrow_and_wide_canvases(self):
        for width in (220, 270, 480, 900):
            for sample in snapshots().values():
                with self.subTest(width=width, tool=sample['tool_id']):
                    widget = PlanningDiagram()
                    try:
                        widget.resize(width, 230)
                        widget.set_snapshot(sample)
                        widget.show()
                        self.app.processEvents()
                        canvas = QRectF(0, 0, width, widget.height())
                        for region in diagram_rects(width, widget.height()).values():
                            self.assertTrue(canvas.contains(region), region)
                        image = QImage(widget.size(), QImage.Format.Format_ARGB32)
                        image.fill(QColor('#ff00ff'))
                        painter = QPainter(image)
                        widget.render(painter, widget.rect().topLeft())
                        painter.end()
                        self.assertFalse(image.isNull())
                        self.assertNotEqual(image.pixelColor(width // 2, 15), QColor('#ff00ff'))
                        # Native drawing must produce content throughout the graph area.
                        background = image.pixelColor(5, 70)
                        graph = diagram_rects(width, widget.height())['plot']
                        colored = sum(image.pixelColor(x, y) != background
                                      for x in range(int(graph.left()), int(graph.right()), 2)
                                      for y in range(int(graph.top()), int(graph.bottom()), 2))
                        self.assertGreater(colored, 25)
                        self.assertFalse(widget.grab().isNull())
                        self.assertIn('Schematic', widget.accessibleName())
                        self.assertIn('calculated estimate', widget.accessibleDescription())
                    finally:
                        widget.close()

    def test_clear_or_unsupported_snapshot_clears_visibility_and_accessible_stale_result(self):
        widget = PlanningDiagram()
        try:
            widget.set_snapshot(snapshots()['sinr_margin'])
            self.assertIsNotNone(widget.data)
            self.assertIn('-3.0102999566398125', widget.accessibleDescription())
            for sample in (None, {'tool_id': 'fspl'}):
                widget.set_snapshot(sample)
                self.assertIsNone(widget.data)
                self.assertTrue(widget.isHidden())
                self.assertEqual(widget.accessibleDescription(), '')
        finally:
            widget.close()


if __name__ == '__main__':
    unittest.main()
