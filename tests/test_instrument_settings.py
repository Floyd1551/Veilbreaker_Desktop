import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from veilbreaker import core
from veilbreaker.core import AppConfig, InstrumentConfig
from veilbreaker.settings_form import apply_instrument_settings


def row(model='', port='', baudrate=0, mounting='wall', name=''):
    return {'name': name, 'model': model, 'port': port, 'baudrate': baudrate, 'mounting': mounting}


class InstrumentConfigTests(unittest.TestCase):
    def test_config_round_trip(self):
        raw = AppConfig().to_dict()
        raw['instruments'] = [
            {'name': 'Bench 24', 'model': 'hlk_ld2450', 'port': 'COM7', 'baudrate': 0, 'mounting': 'ceiling'},
            {'model': 'hlk_ld6004', 'port': '/dev/ttyUSB1', 'mounting': 'sideways'},
            {'model': 'unknown', 'port': 'COM9'},
            {'model': 'json_lines', 'json_command': ['tool', 7]},
            {'model': 'hlk_ld2450', 'port': 'COM3'}, {'model': 'hlk_ld2450', 'port': 'COM4'},
        ]
        cfg = AppConfig.from_dict(raw)
        self.assertEqual(len(cfg.instruments), 4)
        first, second, third, fourth = cfg.instruments
        self.assertEqual((first.name, first.model, first.port, first.mounting), ('Bench 24', 'hlk_ld2450', 'COM7', 'ceiling'))
        self.assertEqual(second.mounting, 'wall')
        self.assertEqual(third.json_command, ['tool', '7'])
        self.assertEqual(fourth.port, 'COM3')
        self.assertEqual(AppConfig.from_dict(cfg.to_dict()).instruments, cfg.instruments)
        legacy = AppConfig().to_dict()
        legacy.pop('instruments')
        self.assertEqual(AppConfig.from_dict(legacy).instruments, [])

    def test_effective_baud(self):
        self.assertEqual(InstrumentConfig(model='hlk_ld2450').effective_baud(), 256000)
        self.assertEqual(InstrumentConfig(model='hlk_ld6004').effective_baud(), 115200)
        self.assertEqual(InstrumentConfig(model='json_lines').effective_baud(), 115200)
        self.assertEqual(InstrumentConfig(model='hlk_ld6004', baudrate=921600).effective_baud(), 921600)

    def test_apply_instrument_settings(self):
        raw = AppConfig().to_dict()
        raw['instruments'] = [{'model': 'json_lines', 'json_command': ['bridge']}]
        cfg = apply_instrument_settings(raw, [row('json_lines'), row(), row('hlk_ld6004', 'COM7', 0, 'ceiling'), row()])
        self.assertEqual([(i.name, i.model) for i in cfg.instruments], [('Device 1', 'json_lines'), ('Device 3', 'hlk_ld6004')])
        self.assertEqual(cfg.instruments[0].json_command, ['bridge'])
        self.assertEqual(cfg.instruments[1].mounting, 'ceiling')
        for bad in ([row('hlk_ld2450', 'CO\x01M7')], [row('hlk_ld2450', 'COM7', 5_000_000)],
                    [row('json_lines')], [row('hlk_ld2450', '')], [row('radar', 'COM7')]):
            with self.assertRaises(ValueError):
                apply_instrument_settings(AppConfig().to_dict(), bad + [row()] * (4 - len(bad)))


class InstrumentSettingsUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_settings_panel_in_configuration(self):
        from veilbreaker.gui import MainWindow
        with tempfile.TemporaryDirectory() as temp:
            window = MainWindow(core.AppConfig(data_dir=temp))
            try:
                names = [window.configuration_tabs.tabText(i) for i in range(window.configuration_tabs.count())]
                self.assertIn('Instruments', names)
                settings = window.instrument_settings
                self.assertEqual(len(settings.rows), 4)
                model, port, baud, mounting = (settings.rows[0][key] for key in ('model', 'port', 'baudrate', 'mounting'))
                model.setCurrentIndex(model.findData('hlk_ld6004'))
                port.setText('COM7')
                mounting.setCurrentIndex(mounting.findData('ceiling'))
                self.assertIn('Unsaved', window.settings_feedback.text())
                destination = Path(temp) / 'config.json'
                with patch('veilbreaker.core.default_config_path', return_value=destination):
                    window.save_network_settings()
                saved = json.loads(destination.read_text(encoding='utf-8'))['instruments']
                self.assertEqual(saved, [{'name': 'Device 1', 'model': 'hlk_ld6004', 'port': 'COM7', 'baudrate': 0,
                                          'mounting': 'ceiling', 'json_command': None}])
                self.assertIn('only listens', settings.guidance.text())
            finally:
                window.close()


if __name__ == '__main__':
    unittest.main()
