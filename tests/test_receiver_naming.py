"""Receiver sections are named for the role, not the HackRF; HackRF-only controls follow the receiver."""
import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtWidgets import QApplication, QPushButton
from veilbreaker import core
from veilbreaker.gui import CONFIGURATION_GROUPS, MainWindow
from veilbreaker.readiness import check_selected


class ReceiverNamingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.window = MainWindow(core.AppConfig(data_dir=self.temp.name))

    def tearDown(self):
        self.window.close()
        self.app.processEvents()
        self.temp.cleanup()

    def test_configuration_sections_have_no_hackrf_title(self):
        names = [name for _group, names in CONFIGURATION_GROUPS for name in names]
        self.assertFalse([name for name in names if 'HackRF' in name])
        self.assertIn('Spectrum receivers', names)

    def test_run_option_texts_are_generic(self):
        for key in ('sdr', 'band_survey'):
            tip = self.window.flags[key].toolTip()
            self.assertNotIn('HackRF', tip)
            self.assertIn('receiver', tip)

    def test_discover_button_text(self):
        texts = [b.text() for b in self.window.findChildren(QPushButton)]
        self.assertIn('Discover receivers', texts)
        self.assertNotIn('Discover HackRF', texts)
        with patch.object(self.window, 'start_job') as start:
            next(b for b in self.window.findChildren(QPushButton) if b.text() == 'Discover receivers').click()
        start.assert_called_once_with('receiver_info')

    def test_receiver_info_job_and_alias(self):
        from veilbreaker import jobs
        config = core.AppConfig(data_dir=self.temp.name).to_dict()
        with patch.object(core.HackRFCollector, 'info', return_value=({'sdr_present': True}, [])):
            for action in ('receiver_info', 'hackrf_info'):
                result = jobs.execute({'action': action, 'config': config})
                self.assertEqual(result['returncode'], 0, action)

    def test_readiness_rows_follow_receiver(self):
        config = core.AppConfig(data_dir=self.temp.name)
        config.sdr.receiver = 'soapy_power'
        rows = {r['item']: r for r in check_selected(config, {'sdr': True})['rows']}
        self.assertIn('soapy_power', rows)
        self.assertIn('Receiver connection', rows)
        self.assertFalse([item for item in rows if 'hackrf' in item.lower()])
        self.assertIn('cannot sweep', rows['Receiver connection']['detail'])
        hackrf = {r['item'] for r in check_selected(core.AppConfig(data_dir=self.temp.name), {'band_survey': True})['rows']}
        self.assertTrue({'hackrf_info', 'hackrf_sweep', 'Receiver connection'} <= hackrf)

    def test_spectrum_receivers_fields(self):
        fields = self.window.hardware_settings.fields
        receiver = fields['sdr.receiver']
        self.assertEqual([receiver.itemData(i) for i in range(receiver.count())], ['hackrf', 'soapy_power', 'rtl_power'])
        for key, name in (('sdr.tools_dir', 'Host tools folder'), ('sdr.serial', 'HackRF serial'), ('sdr.device', 'Device')):
            self.assertEqual(fields[key].accessibleName(), name)

    def test_receiver_settings_saved(self):
        from veilbreaker.settings_form import apply_hardware_settings
        values = self.window.hardware_settings.values()
        values.update({'sdr.receiver': 'soapy_power', 'sdr.device': 'driver=uhd'})
        cfg = apply_hardware_settings(core.AppConfig(data_dir=self.temp.name).to_dict(), values)
        self.assertEqual((cfg.sdr.receiver, cfg.sdr.device), ('soapy_power', 'driver=uhd'))
        values['sdr.receiver'] = 'transmitter'
        with self.assertRaises(ValueError):
            apply_hardware_settings(core.AppConfig(data_dir=self.temp.name).to_dict(), values)

    def test_hackrf_only_controls_hidden_for_other_receivers(self):
        receiver = self.window.hardware_settings.fields['sdr.receiver']
        receiver.setCurrentIndex(receiver.findData('rtl_power'))
        self.assertTrue(self.window.rf_lna.isHidden())
        self.assertTrue(self.window.rf_vga.isHidden())
        self.assertFalse(self.window.rf_gain.isHidden())
        self.assertNotIn('amplifier', self.window.rf_receive_note.text())
        receiver.setCurrentIndex(receiver.findData('hackrf'))
        self.assertFalse(self.window.rf_lna.isHidden())
        self.assertFalse(self.window.rf_vga.isHidden())
        self.assertTrue(self.window.rf_gain.isHidden())
        self.assertIn('amplifier', self.window.rf_receive_note.text())

    def test_capture_settings_carry_gain_for_other_receivers(self):
        from veilbreaker.rf_workflow import apply_preset
        receiver = self.window.hardware_settings.fields['sdr.receiver']
        receiver.setCurrentIndex(receiver.findData('soapy_power'))
        self.window.rf_gain.setValue(40)
        settings = self.window.selected_capture_settings()
        self.assertEqual(settings['gain_db'], 40)
        config = core.AppConfig(data_dir=self.temp.name)
        apply_preset(config, **settings)
        self.assertEqual(config.sdr.gain_db, 40)
        with self.assertRaises(ValueError):
            apply_preset(config, **dict(settings, gain_db=200))

    def test_command_palette_finds_spectrum_receivers(self):
        from veilbreaker.command_palette import CommandPalette
        palette = CommandPalette(self.window)
        try:
            for query in ('b210', 'soapy', 'rtl-sdr'):
                palette.search.setText(query)
                found = [palette.results.item(i).text() for i in range(palette.results.count())]
                self.assertTrue(any('Spectrum receivers' in text for text in found), (query, found))
        finally:
            palette.close()

    def test_band_survey_names_missing_tools_of_the_selected_receiver(self):
        from veilbreaker.band_survey import BandSurveyCollector
        config = core.SDRConfig(receiver='soapy_power', tools_dir=self.temp.name)
        survey = BandSurveyCollector(config, core.WirelessSurveyConfig(['noaa'], 'quick', 10.0, 20), self.temp.name, self.temp.name)
        _metrics, notes = survey.collect()
        self.assertIn('SoapySDR (soapy_power) host tools (soapy_power) were not found', notes[0])
        self.assertIn('Configuration › Spectrum receivers', notes[0])

    def test_survey_step_label(self):
        from veilbreaker.survey_flow_ui import INPUT_NAMES
        self.assertEqual(INPUT_NAMES['sdr'], 'Spectrum receive')


if __name__ == '__main__':
    unittest.main()


class CollectionLabelTests(unittest.TestCase):
    def test_sweep_source_label_does_not_name_one_receiver(self):
        from veilbreaker.display_labels import source_label
        # The persisted source id stays 'hackrf' for every receiver; its label must be true for all of them.
        self.assertNotIn('HackRF', source_label('hackrf'))
        self.assertIn('SDR', source_label('hackrf'))
        self.assertEqual(source_label('gps_serial'), 'GPS')
