import dataclasses
import json
import re
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from veilbreaker.band_survey import RATE_FILE, BandSurveyCollector
from veilbreaker.core import SDRConfig, WirelessSurveyConfig
from veilbreaker.wireless_profiles import PROFILES

NO_HACKRF = ('Band survey not run: no spectrum receiver detected. Connect one and check '
             'Configuration › Spectrum receivers.')


class FakeHackRF:
    """Stands in for HackRFCollector: records each call and writes a hackrf_sweep-style CSV."""

    def __init__(self, log, artifact_dir, config, present=True, fail=None, loud=()):
        self.log, self.dir, self.config, self.present, self.fail, self.loud = log, artifact_dir, config, present, fail, loud

    def info(self):
        return ({'sdr_present': True}, []) if self.present else ({'sdr_present': False}, ['no HackRF boards found'])

    def sweep_range(self, r, timeout_s=None):
        self.log.append({'range': (r.min_mhz, r.max_mhz), 'sweeps': self.config.sweeps,
                         'bin_width_hz': self.config.bin_width_hz, 'timeout_s': timeout_s})
        if self.fail:
            raise RuntimeError(self.fail)
        width = self.config.bin_width_hz
        count = int(round((r.max_mhz - r.min_mhz) * 1e6 / width))
        path = Path(self.dir) / f'fake_{r.min_mhz}_{r.max_mhz}_{len(self.log)}.csv'
        with path.open('w', encoding='utf-8') as fh:
            for k in range(self.config.sweeps):
                levels = []
                for i in range(count):
                    centre = (r.min_mhz * 1e6 + (i + 0.5) * width) / 1e6
                    hot = any(low <= centre < high for low, high in self.loud) and k % 2 == 0
                    levels.append('-60.0' if hot else '-80.0')
                fh.write(f'2026-12-23, 10:00:{k % 60:02d}, {int(r.min_mhz * 1e6)}, {int(r.max_mhz * 1e6)}, '
                         f'{width:.2f}, 20, ' + ', '.join(levels) + '\n')
        return SimpleNamespace(csv_path=str(path))


class TimedHackRF(FakeHackRF):
    """A HackRF that sweeps at true_rate: a call needing longer than its timeout times out.

    Only three sweeps are written to disk, so large requests stay fast in tests."""

    def __init__(self, *args, true_rate, **kwargs):
        super().__init__(*args, **kwargs)
        self.true_rate = true_rate

    def sweep_range(self, r, timeout_s=None):
        asked = self.config.sweeps
        if asked / self.true_rate > timeout_s:
            self.log.append({'range': (r.min_mhz, r.max_mhz), 'sweeps': asked, 'timeout_s': timeout_s, 'timed_out': True})
            raise RuntimeError(f'hackrf_sweep timed out after {timeout_s:g} s; any partial capture was discarded')
        self.config = dataclasses.replace(self.config, sweeps=3)
        summary = super().sweep_range(r, timeout_s)
        self.log[-1]['sweeps'] = asked
        return summary


class Clock:
    def __init__(self, step):
        self.now, self.step, self.calls = 0.0, step, 0

    def __call__(self):
        self.calls += 1
        if self.calls % 2 == 0:
            self.now += self.step
        return self.now


class BandSurveyCollectorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.dir = self.root / 'run'
        self.dir.mkdir()
        self.log = []
        # Low stored rates keep the fake CSVs small; tests that need other rates overwrite the store.
        slow = {f'{low}-{high}@{p.bin_width_hz}': 0.2 for p in PROFILES.values() for low, high in p.ranges}
        (self.root / RATE_FILE).write_text(json.dumps(slow), encoding='utf-8')

    def collector(self, profiles, duration='standard', step=2.0, present=True, fail=None, loud=(), **kwargs):
        factory = lambda config, artifact_dir: FakeHackRF(self.log, artifact_dir, config, present, fail, loud)
        wireless = WirelessSurveyConfig(profiles, duration, 10.0, 20)
        return BandSurveyCollector(SDRConfig(), wireless, self.dir, self.root, factory=factory, clock=Clock(step), **kwargs)

    def profile(self, metrics, key):
        return next(p for p in metrics['band_survey']['profiles'] if p['key'] == key)

    def timed(self, profiles, duration, true_rate, rate):
        (self.root / RATE_FILE).write_text(json.dumps({'162-163@5000': rate}), encoding='utf-8')
        factory = lambda config, artifact_dir: TimedHackRF(self.log, artifact_dir, config, true_rate=true_rate)
        wireless = WirelessSurveyConfig(profiles, duration, 10.0, 20)
        return BandSurveyCollector(SDRConfig(), wireless, self.dir, self.root, factory=factory, clock=Clock(1.0))

    def test_thorough_survey_with_optimistic_stored_rate_does_not_time_out(self):
        metrics, _ = self.timed(['noaa'], 'thorough', true_rate=20, rate=40).collect()
        self.assertEqual(self.profile(metrics, 'noaa')['status'], 'complete')
        self.assertFalse(any(call.get('timed_out') for call in self.log))
        self.assertTrue(all(call['timeout_s'] >= 3 * call['sweeps'] / 40 for call in self.log))

    def test_timed_out_range_succeeds_on_the_next_run(self):
        first, _ = self.timed(['noaa'], 'thorough', true_rate=5, rate=40).collect()
        self.assertEqual(self.profile(first, 'noaa')['status'], 'failed')
        asked = self.log[0]['sweeps']
        self.log.clear()
        factory = lambda config, artifact_dir: TimedHackRF(self.log, artifact_dir, config, true_rate=5)
        wireless = WirelessSurveyConfig(['noaa'], 'thorough', 10.0, 20)
        second, _ = BandSurveyCollector(SDRConfig(), wireless, self.dir, self.root, factory=factory,
                                        clock=Clock(1.0)).collect()
        self.assertEqual(self.profile(second, 'noaa')['status'], 'complete')
        self.assertLess(self.log[0]['sweeps'], asked)

    def test_sweeps_per_call_are_capped(self):
        self.timed(['noaa'], 'standard', true_rate=1000, rate=1000).collect()
        self.assertTrue(self.log)
        self.assertLessEqual(max(call['sweeps'] for call in self.log), 1000)

    def test_no_hackrf(self):
        self.assertEqual(self.collector(['noaa'], present=False).collect(), ({}, [NO_HACKRF]))
        self.assertEqual(self.log, [])

    def test_noaa_profile(self):
        metrics, notes = self.collector(['noaa'], loud=((162.4625, 162.4875),)).collect()
        noaa = self.profile(metrics, 'noaa')
        self.assertEqual(noaa['status'], 'complete')
        self.assertEqual(len(noaa['channels']), 7)
        self.assertEqual(len(noaa['noaa']), 7)
        states = {row['channel']: row['state'] for row in noaa['noaa']}
        self.assertEqual(states['WX3'], 'Heard')
        self.assertEqual(states['WX1'], 'Not detected in this capture')
        self.assertEqual(metrics['band_survey_noaa_heard'], 1)
        self.assertEqual(metrics['band_survey_noaa_busiest_pct'], 50.0)
        self.assertEqual(metrics['band_survey']['level_unit'], 'relative dB (uncalibrated receiver)')
        self.assertIs(metrics['band_survey']['noaa_reference'], False)
        self.assertIs(metrics['band_survey']['position_known'], False)
        self.assertEqual(metrics['band_survey']['floor_percentile'], 20)
        self.assertEqual(noaa['ranges'][0]['bin_width_hz'], 5000)
        self.assertIn('Survey length: Standard (about 120 s with every profile selected); actual time is recorded per range.',
                      metrics['band_survey']['notes'])

    def test_land_mobile_has_no_channel_detail(self):
        metrics, _ = self.collector(['land_mobile'], loud=((155.0, 155.2),)).collect()
        profile = self.profile(metrics, 'land_mobile')
        self.assertEqual(profile['channels'], [])
        self.assertIsNone(profile['noaa'])
        self.assertEqual(set(profile['band_level']), {'busy_pct', 'peak_excess_db', 'sweeps'})
        self.assertGreater(profile['band_level']['busy_pct'], 0)
        numbers = {float(x) for x in re.findall(r'(?<![\w.])\d+(?:\.\d+)?', json.dumps(profile))}
        inside = {n for n in numbers if 150 <= n <= 174 or 450 <= n <= 470}
        self.assertLessEqual(inside, {150.0, 174.0, 450.0, 470.0})
        self.assertIn('band_survey_land_mobile_busy_pct', metrics)
        self.assertNotIn('band_survey_land_mobile_busiest_pct', metrics)

    def test_sweep_counts_follow_budget_and_rate_store(self):
        (self.root / RATE_FILE).write_text(json.dumps({'162-163@5000': 10.0}), encoding='utf-8')
        self.collector(list(PROFILES), step=10.0).collect()
        noaa = next(call for call in self.log if call['range'] == (162, 163))
        budget = 120 * 2 / 11
        self.assertEqual(noaa['sweeps'], 218)
        self.assertEqual(noaa['bin_width_hz'], 5000)
        self.assertAlmostEqual(noaa['timeout_s'], min(120, 3 * budget + 10))
        rates = json.loads((self.root / RATE_FILE).read_text(encoding='utf-8'))
        self.assertAlmostEqual(rates['162-163@5000'], 21.8)
        self.assertEqual(len(rates), sum(len(p.ranges) for p in PROFILES.values()))

    def test_long_budget_is_split(self):
        (self.root / RATE_FILE).write_text(json.dumps({'162-163@5000': 1.0}), encoding='utf-8')
        metrics, _ = self.collector(['noaa'], duration='thorough').collect()
        # 300 s in calls of at most 35 s: nine calls of 33.3 s, each with 3x timeout headroom.
        self.assertEqual([call['sweeps'] for call in self.log], [33] * 9)
        self.assertEqual([round(call['timeout_s'], 1) for call in self.log], [110.0] * 9)
        noaa = self.profile(metrics, 'noaa')
        self.assertEqual(len(noaa['ranges']), 9)
        self.assertEqual(noaa['channels'][0]['sweeps'], 297)

    def test_timeout_lowers_stored_rate(self):
        (self.root / RATE_FILE).write_text(json.dumps({'162-163@5000': 10.0}), encoding='utf-8')
        message = 'hackrf_sweep timed out after 75 s; any partial capture was discarded'
        metrics, notes = self.collector(['noaa', 'fm'], fail=message).collect()
        noaa = self.profile(metrics, 'noaa')
        self.assertEqual(noaa['status'], 'failed')
        self.assertEqual(noaa['error'], message)
        self.assertEqual(self.profile(metrics, 'fm')['status'], 'failed')
        self.assertEqual(len({call['range'] for call in self.log}), 2)
        call = self.log[0]
        rates = json.loads((self.root / RATE_FILE).read_text(encoding='utf-8'))
        self.assertAlmostEqual(rates['162-163@5000'], call['sweeps'] / call['timeout_s'])
        self.assertNotIn('band_survey_noaa_heard', metrics)
        self.assertTrue(any('NOAA Weather Radio' in note and 'timed out' in note for note in notes))

    def test_corrupt_rate_store_uses_defaults(self):
        (self.root / RATE_FILE).write_text('{not json', encoding='utf-8')
        self.collector(['noaa']).collect()
        # Default rate for a 1 MHz range is 20 sweeps/s; 120 s is split into four 30 s calls.
        self.assertEqual([call['sweeps'] for call in self.log], [600, 600, 600, 600])

    def test_zigbee_overlap_note(self):
        metrics, notes = self.collector(['ism2400'], loud=((2424.0, 2426.0),)).collect()
        joined = ' '.join(metrics['band_survey']['notes'])
        self.assertIn('Zigbee/Thread channel 15 busy', joined)
        self.assertIn('Observation, not a cause.', joined)


class RangeParsingTests(unittest.TestCase):
    def test_parser_keeps_only_bins_in_range(self):
        from veilbreaker.core import HackRFCollector
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'sweep.csv'
            # One 20 MHz tuning step at 5 MHz bins; only 162 MHz falls inside 160-165 MHz.
            path.write_text('d, t, 150000000, 170000000, 5000000.00, 4, -70, -71, -72, -73\n', encoding='utf-8')
            bins = HackRFCollector.parse_sweep_csv(path, 160e6, 165e6)
            self.assertEqual([(b.hz, b.power_db) for b in bins], [(162.5e6, -72.0)])
            self.assertEqual(len(HackRFCollector.parse_sweep_csv(path)), 4)


if __name__ == '__main__':
    unittest.main()
