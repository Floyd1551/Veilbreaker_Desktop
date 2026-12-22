import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import csv
import tempfile
import unittest
from pathlib import Path

from PySide6.QtWidgets import QApplication

from veilbreaker import core
from veilbreaker.gui import MainWindow
from veilbreaker.jobs import demo_payload
from veilbreaker.references import by_slug
from veilbreaker.spectrum import SpectrumView
from veilbreaker import spectrum_traces


def sweep_summary(folder):
    path = Path(folder) / 'sweep.csv'
    rows = [('2026-12-22', '10:00:00', 100000000, 105000000, 1000000, 10, -80, -40, -80, -80, -55),
            ('2026-12-22', '10:00:01', 100000000, 105000000, 1000000, 10, -78, -42, -79, -81, -50)]
    with path.open('w', newline='', encoding='utf-8') as fh:
        csv.writer(fh).writerows(rows)
    return {'label': 'Test band', 'min_mhz': 100.0, 'max_mhz': 105.0, 'bin_width_hz': 1000000.0, 'csv_path': str(path)}


class SpectrumTraceViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def loaded_view(self):
        folder = tempfile.mkdtemp()
        view = SpectrumView()
        view.resize(800, 500)
        view.load_sweep(sweep_summary(folder))
        return view

    def test_default_modes_preserve_existing_rendering(self):
        self.assertEqual(SpectrumView().trace_modes, {'median', 'max'})

    def test_loaded_view_has_summary_and_threshold(self):
        view = self.loaded_view()
        self.assertIn('2 sweeps', view.trace_summary['headline'])
        samples = spectrum_traces.load_samples(view.summary['csv_path'], 100, 105)
        self.assertEqual(view.threshold, spectrum_traces.default_threshold(samples))
        view.grab()  # all trace modes and the occupancy strip paint without error
        view.set_trace_modes({'median', 'max', 'min', 'mean'})
        view.grab()

    def test_markers_delta_and_peak(self):
        view = self.loaded_view()
        first = view.next_peak()
        second = view.next_peak()
        self.assertEqual(first, 101.5)
        self.assertEqual(second, 104.5)
        text = view.marker_readout()
        self.assertIn('M1 101.500 MHz', text)
        self.assertIn('ΔM2−M1 +3.000 MHz', text)
        self.assertNotIn('dBm', text)
        self.assertIn('dB relative', text)

    def test_marker_limit_is_four(self):
        view = self.loaded_view()
        for mhz in (100.5, 101.5, 102.5, 103.5, 104.5, 100.5):
            view.add_marker(mhz)
        self.assertEqual(len(view.markers), 4)
        view.clear_markers()
        self.assertEqual(view.markers, [])
        self.assertEqual(view.marker_readout(), '')

    def test_unknown_trace_mode_rejected(self):
        with self.assertRaises(ValueError):
            SpectrumView().set_trace_modes({'peak'})

    def test_empty_view_actions_are_safe(self):
        view = SpectrumView()
        self.assertIsNone(view.next_peak())
        view.add_marker()
        self.assertEqual(view.markers, [])

    def test_gui_shows_plain_summary_and_threshold(self):
        with tempfile.TemporaryDirectory() as folder:
            window = MainWindow(core.AppConfig(data_dir=folder))
            payload = demo_payload()
            payload['sweeps'] = [sweep_summary(folder)]
            window.display_payload(payload)
            self.assertIn('sweeps', window.spectrum_summary.text())
            self.assertAlmostEqual(window.spectrum_threshold.value(), window.spectrum.threshold, places=1)
            window.trace_checks['min'].setChecked(True)
            self.assertIn('min', window.spectrum.trace_modes)
            window.spectrum_threshold.setValue(-45.0)
            self.assertEqual(window.spectrum.threshold, -45.0)
            window.close()

    def test_article_registered(self):
        article = by_slug('spectrum-traces-markers-and-occupancy')
        self.assertIn('Reviewed 2026-12-22', article.body)
        self.assertIn('max hold', article.keywords)


if __name__ == '__main__':
    unittest.main()
