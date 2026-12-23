import unittest

from veilbreaker.wireless_activity import FLOOR_PERCENTILE, band_level, channel_activity, noaa_state, per_sweep
from veilbreaker.wireless_profiles import PROFILES, Channel, channels

BIN = 0.005


def noaa_samples():
    freqs = [round(162.390 + BIN * i, 4) for i in range(35)]
    samples = {}
    for f in freqs:
        levels = [-80.0] * 4
        if 162.4625 <= f < 162.4875:  # WX3
            levels[0] = levels[1] = -60.0
        if 162.4125 <= f < 162.4375:  # WX4
            levels = [-75.0] * 4
        samples[f] = levels
    return samples


class ActivityTests(unittest.TestCase):
    def setUp(self):
        self.freqs, self.sweeps = per_sweep(noaa_samples())
        found = channel_activity(self.freqs, self.sweeps, channels(PROFILES['noaa']), BIN)
        self.rows = {row['name']: row for row in found}

    def test_floor_percentile(self):
        self.assertEqual(FLOOR_PERCENTILE, 20)

    def test_per_sweep_shape(self):
        self.assertEqual(len(self.sweeps), 4)
        self.assertEqual(len(self.sweeps[0]), len(self.freqs))
        self.assertEqual(self.freqs, sorted(self.freqs))

    def test_heard_channel(self):
        wx3 = self.rows['WX3']
        self.assertEqual(wx3['busy_pct'], 50.0)
        self.assertEqual(wx3['peak_excess_db'], 20.0)
        self.assertEqual(wx3['state'], 'Active')
        self.assertEqual(wx3['sweeps'], 4)
        self.assertEqual(noaa_state(50.0), 'Heard')
        self.assertEqual(set(wx3), {'name', 'centre_mhz', 'low_mhz', 'high_mhz', 'grid', 'busy_pct',
                                    'peak_excess_db', 'sweeps', 'coverage', 'state'})

    def test_quiet_channel(self):
        wx4 = self.rows['WX4']
        self.assertEqual(wx4['busy_pct'], 0.0)
        self.assertEqual(wx4['state'], 'Quiet in this capture')
        self.assertEqual(noaa_state(0.0), 'Not detected in this capture')
        self.assertEqual(noaa_state(25.0), 'Weak or intermittent')

    def test_coverage_states(self):
        self.assertEqual(self.rows['WX2']['coverage'], 'full')
        outside = Channel('outside', 163.0, 162.99, 163.01, 'test')
        half = Channel('half', 162.575, 162.55, 162.60, 'test')
        rows = {r['name']: r for r in channel_activity(self.freqs, self.sweeps, [outside, half], BIN)}
        self.assertEqual(rows['outside']['coverage'], 'none')
        self.assertIsNone(rows['outside']['busy_pct'])
        self.assertIsNone(rows['outside']['peak_excess_db'])
        self.assertEqual(rows['outside']['state'], 'Not covered')
        self.assertEqual(noaa_state(None), 'Not covered')
        self.assertEqual(rows['half']['coverage'], 'partial')

    def test_crowded_band_floor_is_low_percentile(self):
        freqs = [float(i) for i in range(10)]
        samples = {f: [-60.0 if i < 6 else -90.0] * 3 for i, f in enumerate(freqs)}
        f, s = per_sweep(samples)
        row = channel_activity(f, s, [Channel('busy', 1.0, 0.5, 1.5, 'test')], 1.0)[0]
        self.assertEqual(row['busy_pct'], 100.0)
        self.assertEqual(row['peak_excess_db'], 30.0)

    def test_band_level_has_no_frequencies(self):
        samples = {float(i): [-60.0 if i == 3 else -90.0] * 5 for i in range(10)}
        result = band_level(*per_sweep(samples))
        self.assertEqual(set(result), {'busy_pct', 'peak_excess_db', 'sweeps'})
        self.assertEqual(result['busy_pct'], 10.0)
        self.assertEqual(result['peak_excess_db'], 30.0)
        self.assertEqual(result['sweeps'], 5)

    def test_threshold_is_adjustable(self):
        rows = {r['name']: r for r in channel_activity(self.freqs, self.sweeps, channels(PROFILES['noaa']), BIN, threshold_db=4.0)}
        self.assertEqual(rows['WX4']['busy_pct'], 100.0)

    def test_unequal_sweep_counts_use_common_count(self):
        freqs, sweeps = per_sweep({1.0: [-80, -80, -80, -80], 2.0: [-80, -80, -80, -80], 3.0: [-80, -80, -80]})
        self.assertEqual(freqs, [1.0, 2.0, 3.0])
        self.assertEqual(len(sweeps), 3)

    def test_empty_samples(self):
        self.assertEqual(per_sweep({}), ([], []))
        row = channel_activity([], [], [Channel('x', 1.0, 0.5, 1.5, 'test')], 1.0)[0]
        self.assertEqual(row['state'], 'Not covered')
        self.assertEqual(band_level([], []), {'busy_pct': None, 'peak_excess_db': None, 'sweeps': 0})


if __name__ == '__main__':
    unittest.main()
