import csv
import tempfile
import unittest
from pathlib import Path

from veilbreaker import spectrum_traces


def write_rows(rows):
    folder = Path(tempfile.mkdtemp())
    path = folder / 'sweep.csv'
    with path.open('w', newline='', encoding='utf-8') as fh:
        writer = csv.writer(fh)
        for row in rows:
            writer.writerow(row)
    return path


TWO_SWEEPS = [('2026-12-22', '10:00:00', 100000000, 101000000, 500000, 10, -60.0, -40.0),
              ('2026-12-22', '10:00:01', 100000000, 101000000, 500000, 10, -50.0, -40.0)]


class SpectrumTraceTests(unittest.TestCase):
    def test_holds_and_power_average(self):
        tr = spectrum_traces.traces(spectrum_traces.load_samples(write_rows(TWO_SWEEPS), 100, 101))
        self.assertEqual(tr['frequencies_mhz'], [100.25, 100.75])
        self.assertEqual(tr['max'], [-50.0, -40.0])
        self.assertEqual(tr['min'], [-60.0, -40.0])
        self.assertAlmostEqual(tr['mean'][0], -52.596, places=2)  # power average, not -55.0
        self.assertAlmostEqual(tr['mean'][1], -40.0, places=6)
        self.assertEqual(tr['median'], [-55.0, -40.0])
        self.assertEqual(tr['sweeps'], 2)
        self.assertFalse(tr['single_sweep'])

    def test_single_sweep_traces_are_equal_and_flagged(self):
        samples = spectrum_traces.load_samples(write_rows(TWO_SWEEPS[:1]), 100, 101)
        tr = spectrum_traces.traces(samples)
        self.assertTrue(tr['single_sweep'])
        self.assertEqual(tr['max'], tr['min'])
        s = spectrum_traces.summary(tr, spectrum_traces.occupancy(samples, -45.0), -45.0)
        self.assertIn('more sweeps', s['next_step'])

    def test_occupancy_percent_per_bin(self):
        occ = spectrum_traces.occupancy({100.25: [-60, -50, -40, -30]}, -45.0)
        self.assertEqual(occ, [(100.25, 50.0)])

    def test_peaks_respect_separation_and_order(self):
        peaks = spectrum_traces.find_peaks([1, 2, 3, 4, 5, 6], [-90, -40, -90, -90, -50, -90],
                                           count=5, min_separation_mhz=1)
        self.assertEqual(peaks, [(2, -40), (5, -50)])

    def test_default_threshold_is_median_of_bin_medians_plus_6(self):
        samples = {1.0: [-80, -80], 2.0: [-70, -70], 3.0: [-60, -60]}
        self.assertEqual(spectrum_traces.default_threshold(samples), -64.0)

    def test_summary_never_says_dbm_or_interference(self):
        samples = spectrum_traces.load_samples(write_rows(TWO_SWEEPS), 100, 101)
        tr = spectrum_traces.traces(samples)
        s = spectrum_traces.summary(tr, spectrum_traces.occupancy(samples, -45.0), -45.0)
        self.assertNotIn('dBm', s['headline'] + s['next_step'])
        self.assertIn('relative', s['headline'])
        self.assertIn('not proof', (s['next_step'] + s['headline']).lower())
        self.assertEqual(s['busy_bins_pct'], 50.0)
        self.assertEqual(s['threshold_db'], -45.0)

    def test_empty_range_raises_clear_error(self):
        with self.assertRaisesRegex(ValueError, 'No readable samples'):
            spectrum_traces.traces({})


if __name__ == '__main__':
    unittest.main()
