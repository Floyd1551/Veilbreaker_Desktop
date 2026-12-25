import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from veilbreaker import core
from veilbreaker.core import CommandResult, HackRFCollector, SDRConfig, SDRRange

CSV = ('2026-12-25, 10:00:00, 700000000, 750000000, 100000.00, 20, -80.0, -70.0, -60.0\n'
       '2026-12-25, 10:00:00, 750000000, 800000000, 100000.00, 20, -82.0, -72.0, -62.0\n')


class FakeRun:
    """Records each command; writes the rtl_power CSV where the sweep tool would."""

    def __init__(self, stdout='', stderr='', returncode=0):
        self.calls, self.stdout, self.stderr, self.returncode = [], stdout, stderr, returncode

    def __call__(self, argv, timeout_s=15.0, env=None):
        argv = list(argv)
        self.calls.append(argv)
        name = Path(argv[0]).name
        if name.startswith('soapy_power') and '-O' in argv:
            Path(argv[argv.index('-O') + 1]).write_text(CSV, encoding='utf-8')
        elif name.startswith('rtl_power'):
            Path(argv[-1]).write_text(CSV, encoding='utf-8')
        return CommandResult(argv, self.returncode, self.stdout, self.stderr, 0.1)


class ReceiverTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.tools = Path(self.temp.name) / 'tools'
        self.tools.mkdir()
        for name in ('soapy_power', 'rtl_power', 'rtl_test', 'hackrf_info', 'hackrf_sweep'):
            (self.tools / (name + ('.exe' if core.os.name == 'nt' else ''))).write_text('', encoding='utf-8')
        self.out = Path(self.temp.name) / 'artifacts'

    def receiver(self, **settings):
        from veilbreaker.receivers import make_receiver
        return make_receiver(SDRConfig(tools_dir=str(self.tools), **settings), self.out)

    def sweep(self, fake, **settings):
        with patch('veilbreaker.receivers.run_command', fake):
            return self.receiver(**settings).sweep_range(SDRRange('x', 700, 800))

    def test_default_is_hackrf(self):
        self.assertIs(type(self.receiver()), HackRFCollector)

    def test_unknown_receiver_falls_back_to_hackrf(self):
        config = core.AppConfig.from_dict({'sdr': {'receiver': 'foo'}})
        self.assertEqual(config.sdr.receiver, 'hackrf')
        self.assertIn("'foo'", config.sdr.receiver_note)

    def test_unknown_receiver_value_survives_a_save(self):
        config = core.AppConfig.from_dict({'sdr': {'receiver': 'foo'}})
        self.assertEqual(config.to_dict()['sdr']['receiver'], 'foo')
        self.assertEqual(core.AppConfig.from_dict(config.to_dict()).sdr.receiver, 'hackrf')

    def test_settings_keep_unknown_receiver_until_one_is_chosen(self):
        from veilbreaker.settings_form import apply_hardware_settings
        import tempfile
        from PySide6.QtWidgets import QApplication
        from veilbreaker.gui import MainWindow
        QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as folder:
            config = core.AppConfig.from_dict({'data_dir': folder, 'sdr': {'receiver': 'foo'}})
            window = MainWindow(config)
            try:
                combo = window.hardware_settings.fields['sdr.receiver']
                self.assertIn("'foo'", combo.currentText())
                self.assertIn('HackRF', combo.currentText())
                values = window.hardware_settings.values()
            finally:
                window.close()
        self.assertEqual(values['sdr.receiver'], 'foo')
        kept = apply_hardware_settings(config.to_dict(), values)
        self.assertEqual((kept.sdr.receiver, kept.to_dict()['sdr']['receiver']), ('hackrf', 'foo'))
        for choice in ('hackrf', 'rtl_power'):
            with self.subTest(choice=choice):
                chosen = apply_hardware_settings(config.to_dict(), dict(values, **{'sdr.receiver': choice}))
                self.assertEqual((chosen.sdr.receiver, chosen.to_dict()['sdr']['receiver']), (choice, choice))
        with self.assertRaises(ValueError):
            apply_hardware_settings(config.to_dict(), dict(values, **{'sdr.receiver': 'bar'}))

    def test_numeric_text_settings_load_as_text(self):
        config = core.AppConfig.from_dict({'sdr': {'receiver': 'rtl_power', 'device': 1, 'serial': 1234, 'tools_dir': ''}})
        self.assertEqual((config.sdr.device, config.sdr.serial, config.sdr.tools_dir), ('1', '1234', None))

    def test_window_opens_with_a_numeric_device(self):
        import tempfile
        from PySide6.QtWidgets import QApplication
        from veilbreaker.gui import MainWindow
        QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as folder:
            config = core.AppConfig.from_dict({'data_dir': folder, 'sdr': {'receiver': 'rtl_power', 'device': 1}})
            config.sdr.device = 1  # as an older build or hand-edited file could leave it
            window = MainWindow(config)
            try:
                self.assertEqual(window.hardware_settings.values()['sdr.device'], '1')
            finally:
                window.close()

    def test_receiver_settings_load_and_save(self):
        raw = {'sdr': {'receiver': 'soapy_power', 'device': 'driver=uhd', 'gain_db': 40, 'sample_rate_hz': 4000000}}
        config = core.AppConfig.from_dict(raw)
        self.assertEqual((config.sdr.receiver, config.sdr.device, config.sdr.gain_db, config.sdr.sample_rate_hz),
                         ('soapy_power', 'driver=uhd', 40, 4000000))
        self.assertEqual(config.to_dict()['sdr']['receiver'], 'soapy_power')
        self.assertNotIn('receiver_note', config.to_dict()['sdr'])

    def test_soapy_power_argv(self):
        fake = FakeRun()
        self.sweep(fake, receiver='soapy_power', device='driver=uhd', gain_db=40, bin_width_hz=100000, sweeps=2)
        argv = fake.calls[0]
        out = argv[argv.index('-O') + 1]
        self.assertEqual(argv[1:], ['-f', '700M:800M', '-B', '100000', '-u', '2', '-g', '40', '-r', '2000000',
                                    '-F', 'rtl_power', '-O', out, '-q', '-d', 'driver=uhd'])

    def test_rtl_power_argv(self):
        fake = FakeRun()
        self.sweep(fake, receiver='rtl_power', device='0', gain_db=30, bin_width_hz=100000)
        argv = fake.calls[0]
        self.assertEqual(argv[1:-1], ['-f', '700M:800M:100000', '-g', '30', '-1', '-d', '0'])
        self.assertTrue(argv[-1].endswith('.csv'))

    def test_rtl_power_rejects_outside_24_1766(self):
        with patch('veilbreaker.receivers.run_command', FakeRun()):
            with self.assertRaisesRegex(ValueError, '24-1766 MHz'):
                self.receiver(receiver='rtl_power', bin_width_hz=100000).sweep_range(SDRRange('x', 1800, 1900))

    def test_gain_outside_limits_is_rejected(self):
        with patch('veilbreaker.receivers.run_command', FakeRun()):
            with self.assertRaisesRegex(ValueError, 'gain'):
                self.receiver(receiver='soapy_power', gain_db=90, bin_width_hz=100000).sweep_range(SDRRange('x', 700, 800))

    def test_soapy_detect_with_device_is_present(self):
        fake = FakeRun(stdout='Detected SoapySDR devices:\n  driver=uhd, serial=31A2B3C, type=b200\n')
        with patch('veilbreaker.receivers.run_command', fake):
            metrics, notes = self.receiver(receiver='soapy_power').info()
        self.assertTrue(metrics['sdr_present'])
        self.assertEqual(metrics['sdr_receiver'], 'soapy_power')
        self.assertEqual(fake.calls[0][1:], ['--detect'])

    def test_soapy_detect_without_device_is_absent(self):
        with patch('veilbreaker.receivers.run_command', FakeRun(stdout='Detected SoapySDR devices:\n')):
            metrics, notes = self.receiver(receiver='soapy_power').info()
        self.assertFalse(metrics['sdr_present'])
        self.assertIn('found no SoapySDR devices', notes[0])

    def test_soapy_detect_failure_leaves_presence_unknown(self):
        with patch('veilbreaker.receivers.run_command', FakeRun(stderr='ImportError: No module named SoapySDR', returncode=1)):
            metrics, notes = self.receiver(receiver='soapy_power').info()
        self.assertNotIn('sdr_present', metrics)
        self.assertIn('remains unknown', notes[0])

    def test_rtl_test_found(self):
        with patch('veilbreaker.receivers.run_command', FakeRun(stderr='Found 1 device(s):\n  0:  Realtek, RTL2838UHIDIR\n')):
            metrics, _ = self.receiver(receiver='rtl_power').info()
        self.assertTrue(metrics['sdr_present'])

    def test_rtl_test_none(self):
        with patch('veilbreaker.receivers.run_command', FakeRun(stderr='No supported devices found.\n', returncode=1)):
            metrics, notes = self.receiver(receiver='rtl_power').info()
        self.assertFalse(metrics['sdr_present'])

    def test_capture_records_receiver(self):
        fake = FakeRun()
        summary = self.sweep(fake, receiver='soapy_power', device='driver=uhd', bin_width_hz=100000)
        capture = json.loads(Path(summary.csv_path).with_suffix('.capture.json').read_text(encoding='utf-8'))
        self.assertEqual((capture['receiver'], capture['tool'], capture['command']),
                         ('soapy_power', 'soapy_power', fake.calls[0]))

    def test_sweep_parses_existing_csv_format(self):
        summary = self.sweep(FakeRun(), receiver='rtl_power', bin_width_hz=100000)
        bins = HackRFCollector.parse_sweep_csv(Path(summary.csv_path), 700e6, 800e6)
        self.assertEqual(summary.median_db, HackRFCollector.summarize('x', SDRRange('x', 700, 800), bins, Path(summary.csv_path)).median_db)

    def test_callers_use_the_factory(self):
        from veilbreaker import band_survey
        from veilbreaker.receivers import SweepToolCollector
        self.assertIsInstance(band_survey._default_factory(SDRConfig(receiver='rtl_power'), self.out), SweepToolCollector)
        root = Path(core.__file__).parent
        for name in ('core.py', 'jobs.py', 'readiness.py', 'band_survey.py'):
            text = (root / name).read_text(encoding='utf-8')
            self.assertEqual(re.findall(r'(?<!class )HackRFCollector\(', text), [], name)

    def test_band_survey_rates_are_keyed_by_receiver(self):
        from veilbreaker.band_survey import RATE_FILE, BandSurveyCollector
        from test_band_survey import Clock, FakeHackRF
        from veilbreaker.core import WirelessSurveyConfig

        def run(receiver, rates):
            root = Path(tempfile.mkdtemp(dir=self.temp.name))
            if rates:
                (root / RATE_FILE).write_text(json.dumps(rates), encoding='utf-8')
            log = []
            factory = lambda config, artifact_dir: FakeHackRF(log, artifact_dir, config)
            collector = BandSurveyCollector(SDRConfig(receiver=receiver), WirelessSurveyConfig(['noaa'], 'quick', 10.0, 20),
                                            root, root, factory=factory, clock=Clock(0.0))
            collector.collect()
            return [call['sweeps'] for call in log]

        slow = {'162-163@5000': 1.0}
        fresh = run('soapy_power', None)
        self.assertEqual(run('soapy_power', slow), fresh)
        self.assertNotEqual(run('hackrf', slow), run('hackrf', None))


if __name__ == '__main__':
    unittest.main()
