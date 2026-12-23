import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from veilbreaker import core
from veilbreaker.core import AppConfig, CommandResult, HackRFCollector, SDRConfig, SDRRange, WirelessSurveyConfig
from veilbreaker.wireless_profiles import PROFILES

ALL = list(PROFILES)


class WirelessConfigTests(unittest.TestCase):
    def test_defaults(self):
        cfg = AppConfig()
        self.assertEqual(cfg.wireless, WirelessSurveyConfig())
        self.assertEqual(cfg.wireless.profiles, ALL)
        self.assertEqual(cfg.wireless.duration, 'standard')
        self.assertEqual(cfg.wireless.threshold_db, 10.0)
        self.assertEqual(cfg.wireless.ble_seconds, 20)

    def test_round_trip(self):
        raw = {'wireless': {'profiles': ['noaa', 'ism2400'], 'duration': 'quick', 'threshold_db': 12.5, 'ble_seconds': 45}}
        cfg = AppConfig.from_dict(raw)
        self.assertEqual(cfg.wireless, WirelessSurveyConfig(['noaa', 'ism2400'], 'quick', 12.5, 45))
        self.assertEqual(AppConfig.from_dict(cfg.to_dict()).wireless, cfg.wireless)

    def test_lenient_parsing(self):
        cfg = AppConfig.from_dict({'wireless': {'profiles': ['noaa', 'bogus', 7], 'duration': 'forever',
                                                'threshold_db': 99, 'ble_seconds': 1}}).wireless
        self.assertEqual(cfg.profiles, ['noaa'])
        self.assertEqual(cfg.duration, 'standard')
        self.assertEqual(cfg.threshold_db, 30.0)
        self.assertEqual(cfg.ble_seconds, 10)
        low = AppConfig.from_dict({'wireless': {'profiles': ['bogus'], 'threshold_db': 'x', 'ble_seconds': True}}).wireless
        self.assertEqual(low.profiles, ALL)
        self.assertEqual(low.threshold_db, 10.0)
        self.assertEqual(low.ble_seconds, 20)
        self.assertEqual(AppConfig.from_dict({'wireless': [1, 2]}).wireless, WirelessSurveyConfig())
        self.assertEqual(AppConfig.from_dict({'wireless': {'threshold_db': 1}}).wireless.threshold_db, 3.0)
        self.assertEqual(AppConfig.from_dict({'wireless': {'ble_seconds': 600}}).wireless.ble_seconds, 60)

    def test_profiles_keep_canonical_order_without_duplicates(self):
        cfg = AppConfig.from_dict({'wireless': {'profiles': ['tv', 'noaa', 'tv']}}).wireless
        self.assertEqual(cfg.profiles, ['noaa', 'tv'])


class SweepTimeoutTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.collector = HackRFCollector(SDRConfig(sweeps=3), Path(tmp.name))
        patcher = patch.object(self.collector, 'tool_path', side_effect=lambda name: name)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.timeouts = []

    def sweep(self, **kwargs):
        def run(argv, timeout):
            self.timeouts.append(timeout)
            out = Path(argv[argv.index('-r') + 1])
            out.write_text('2026-12-23, 10:00:00, 162000000, 162500000, 500000.00, 20, -80.0\n', encoding='utf-8')
            return CommandResult(argv, 0, '', '', 0.1)
        with patch.object(core, 'run_command', side_effect=run):
            self.collector.sweep_range(SDRRange('noaa', 162, 163), **kwargs)
        return self.timeouts[-1]

    def test_timeout_passed_through(self):
        self.assertEqual(self.sweep(timeout_s=45), 45)

    def test_timeout_clamped(self):
        self.assertEqual(self.sweep(timeout_s=500), 120)
        self.assertEqual(self.sweep(timeout_s=1), 10)

    def test_default_timeout_unchanged(self):
        self.assertEqual(self.sweep(), max(10.0, min(120.0, 10.0 + 1 / 75.0 * 3)))


if __name__ == '__main__':
    unittest.main()
