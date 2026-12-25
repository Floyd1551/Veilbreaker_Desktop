import tempfile
import unittest
from unittest.mock import patch

from veilbreaker import core

GGA = '$GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,*47'
RMC = '$GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W*6A'


def sentence(body):
    checksum = 0
    for char in body:
        checksum ^= ord(char)
    return f'${body}*{checksum:02X}'


class ParseTests(unittest.TestCase):
    def parse(self, lines):
        from veilbreaker.nmea import parse_sentences
        return parse_sentences(lines)

    def test_gga_position(self):
        m = self.parse([GGA])
        self.assertAlmostEqual(m['gps_lat'], 48.1173, places=6)
        self.assertAlmostEqual(m['gps_lon'], 11.516667, places=6)
        self.assertEqual((m['gps_alt_m'], m['gps_satellites'], m['gps_hdop'], m['gps_fix']), (545.4, 8, 0.9, True))
        self.assertEqual(m['gps_source'], 'nmea_serial')

    def test_rmc_speed_and_track(self):
        m = self.parse([RMC])
        self.assertEqual(m['gps_speed_mps'], 11.52)
        self.assertEqual(m['gps_track_deg'], 84.4)

    def test_gsa_mode(self):
        self.assertEqual(self.parse([GGA, sentence('GPGSA,A,3,04,05,,09,12,,,24,,,,,2.5,1.3,2.1')])['gps_mode'], 3)
        m = self.parse([sentence('GPGSA,A,1,,,,,,,,,,,,,,,')])
        self.assertEqual(m['gps_mode'], 1)
        self.assertFalse(m['gps_fix'])

    def test_rejected_input_reports_no_position(self):
        bad_checksum = GGA[:-2] + '00'
        no_fix = sentence('GPGGA,123519,4807.038,N,01131.000,E,0,00,,,M,,M,,')
        void = sentence('GPRMC,123519,V,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W')
        noise = '\x00\xff\x13garbage$$*ZZ'
        for lines in ([bad_checksum], [no_fix], [void], [noise], [b'\xb5b\x01\x07'.decode('latin-1')]):
            with self.subTest(lines=lines):
                self.assertNotIn('gps_lat', self.parse(lines))

    def test_fix_quality_is_kept_and_estimated_positions_are_labelled(self):
        m = self.parse([GGA])
        self.assertEqual((m['gps_fix_quality'], m['gps_position_kind']), ('gps', 'measured'))
        rtk = self.parse([sentence('GNGGA,123519,4807.038,N,01131.000,E,4,12,0.5,545.4,M,46.9,M,1.0,0001')])
        self.assertEqual((rtk['gps_fix_quality'], rtk['gps_position_kind']), ('rtk_fixed', 'measured'))
        dead_reckoning = self.parse([sentence('GPGGA,123519,4807.038,N,01131.000,E,6,00,,545.4,M,,M,,')])
        self.assertEqual((dead_reckoning['gps_fix_quality'], dead_reckoning['gps_position_kind']), ('estimated', 'estimated'))
        self.assertIn('gps_lat', dead_reckoning)
        rmc_estimated = self.parse([sentence('GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W,E')])
        self.assertEqual(rmc_estimated['gps_position_kind'], 'estimated')

    def test_manual_and_simulated_positions_are_not_reported(self):
        manual = sentence('GPGGA,123519,4807.038,N,01131.000,E,7,00,,545.4,M,,M,,')
        simulated = sentence('GPGGA,123519,4807.038,N,01131.000,E,8,00,,545.4,M,,M,,')
        rmc_sim = sentence('GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W,S')
        rmc_manual = sentence('GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W,M')
        rmc_invalid = sentence('GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W,N')
        for lines, quality in (([manual], 'manual'), ([simulated], 'simulated'), ([rmc_sim], None), ([rmc_manual], None),
                               ([rmc_invalid], None), ([simulated, rmc_sim], 'simulated')):
            with self.subTest(lines=lines):
                m = self.parse(lines)
                self.assertNotIn('gps_lat', m)
                self.assertFalse(m.get('gps_fix'))
                if quality:
                    self.assertEqual(m['gps_fix_quality'], quality)

    def test_estimated_position_has_a_note(self):
        from veilbreaker.nmea import NMEASerialCollector
        with patch('serial.Serial', FakeGPS):
            FakeGPS.lines, FakeGPS.opened, FakeGPS.open_error = [
                sentence('GPGGA,123519,4807.038,N,01131.000,E,6,00,,545.4,M,,M,,'), RMC], [], None
            metrics, notes = NMEASerialCollector('COM7', 9600, timeout_s=0.5).collect()
        self.assertEqual(metrics['gps_position_kind'], 'estimated')
        self.assertTrue(any('estimated' in note for note in notes))

    def test_talkers(self):
        for talker in ('GN', 'GP', 'GL'):
            with self.subTest(talker=talker):
                body = GGA[1:GGA.index('*')].replace('GPGGA', talker + 'GGA')
                self.assertIn('gps_lat', self.parse([sentence(body)]))


class FakeGPS:
    lines = []
    opened = []
    open_error = None

    def __init__(self, port, baudrate, timeout=None):
        if FakeGPS.open_error:
            raise FakeGPS.open_error
        FakeGPS.opened.append(self)
        self.queue = [(line + '\r\n').encode('ascii') for line in FakeGPS.lines]
        self.writes = []

    def readline(self):
        return self.queue.pop(0) if self.queue else b''

    def write(self, data):
        self.writes.append(data)

    def close(self):
        pass


class SerialCollectorTests(unittest.TestCase):
    def setUp(self):
        FakeGPS.lines, FakeGPS.opened, FakeGPS.open_error = [GGA, RMC], [], None
        patcher = patch('serial.Serial', FakeGPS)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_reads_position_and_never_writes(self):
        from veilbreaker.nmea import NMEASerialCollector
        metrics, notes = NMEASerialCollector('COM7', 9600, timeout_s=0.5).collect()
        self.assertAlmostEqual(metrics['gps_lat'], 48.1173, places=6)
        self.assertEqual(FakeGPS.opened[0].writes, [])

    def test_port_that_cannot_open(self):
        from veilbreaker.nmea import NMEASerialCollector
        FakeGPS.open_error = OSError('access denied')
        metrics, notes = NMEASerialCollector('COM7', 9600, timeout_s=0.5).collect()
        self.assertEqual(metrics, {})
        self.assertEqual(notes, ['GPS port COM7 could not be opened: access denied; location remains unknown.'])

    def test_silent_port_reports_no_position(self):
        from veilbreaker.nmea import NMEASerialCollector
        FakeGPS.lines = []
        metrics, notes = NMEASerialCollector('COM7', 9600, timeout_s=0.2).collect()
        self.assertNotIn('gps_lat', metrics)
        self.assertTrue(notes)


class FactoryTests(unittest.TestCase):
    def test_sources(self):
        self.assertIsNone(core.make_gps_collector(core.GPSConfig(source='off')))
        self.assertIsNone(core.make_gps_collector(core.GPSConfig(source='serial')))
        self.assertEqual(core.make_gps_collector(core.GPSConfig(source='serial', port='COM7')).name, 'gps_serial')
        self.assertEqual(core.make_gps_collector(core.GPSConfig(source='gpsd')).name, 'gpsd')
        with patch.object(core.GPSDCollector, 'available', return_value=True):
            self.assertEqual(core.make_gps_collector(core.GPSConfig(port='COM7')).name, 'gpsd')
        with patch.object(core.GPSDCollector, 'available', return_value=False):
            self.assertEqual(core.make_gps_collector(core.GPSConfig(port='COM7')).name, 'gps_serial')
            self.assertEqual(core.make_gps_collector(core.GPSConfig()).name, 'gpsd')

    def test_old_config_without_gps(self):
        config = core.AppConfig.from_dict({})
        self.assertEqual(config.gps.source, 'auto')
        loaded = core.AppConfig.from_dict({'gps': {'source': 'serial', 'port': 'COM7', 'baud': 4800}})
        self.assertEqual((loaded.gps.source, loaded.gps.port, loaded.gps.baud), ('serial', 'COM7', 4800))
        self.assertEqual(core.AppConfig.from_dict({'gps': {'source': 'beam'}}).gps.source, 'auto')

    def test_modem_discovery_skips_the_gps_port(self):
        ports = [core.SerialPortInfo('COM7', 'u-blox GNSS', likely_modem=True), core.SerialPortInfo('COM9', 'modem', likely_modem=True)]
        with patch.object(core, 'list_serial_ports', return_value=ports):
            collector = core.CellularModemCollector(core.CellularConfig(), exclude_ports=('COM7',))
            self.assertEqual([p.device for p in collector._candidate_ports()], ['COM9'])

    def test_gps_port_is_excluded_whatever_the_source(self):
        for source in ('auto', 'serial', 'gpsd', 'off'):
            with self.subTest(source=source):
                config = core.AppConfig(data_dir='unused')
                config.gps = core.GPSConfig(source=source, port='/dev/ttyACM0')
                self.assertEqual(core.gps_ports(config), ('/dev/ttyACM0',))

    @unittest.skipIf(not hasattr(__import__('os'), 'symlink') or __import__('os').name == 'nt', 'POSIX symlinks')
    def test_modem_discovery_skips_the_gps_port_by_its_real_path(self):
        import os
        with tempfile.TemporaryDirectory() as folder:
            device = os.path.join(folder, 'ttyACM0')
            open(device, 'w').close()
            alias = os.path.join(folder, 'usb-u-blox_GNSS-if00')
            os.symlink(device, alias)
            ports = [core.SerialPortInfo(device, 'u-blox GNSS', likely_modem=True), core.SerialPortInfo('/dev/ttyUSB2', 'modem', likely_modem=True)]
            with patch.object(core, 'list_serial_ports', return_value=ports):
                collector = core.CellularModemCollector(core.CellularConfig(), exclude_ports=(alias,))
                self.assertEqual([p.device for p in collector._candidate_ports()], ['/dev/ttyUSB2'])

    def test_windows_port_names_compare_without_case_or_device_prefix(self):
        ports = [core.SerialPortInfo('COM7', 'GNSS', likely_modem=True), core.SerialPortInfo('COM9', 'modem', likely_modem=True)]
        with patch.object(core, 'list_serial_ports', return_value=ports):
            collector = core.CellularModemCollector(core.CellularConfig(), exclude_ports=('\\\\.\\com7 ',))
            self.assertEqual([p.device for p in collector._candidate_ports()], ['COM9'])

    def test_missing_usb_gps_does_not_make_the_collection_partial(self):
        from veilbreaker.nmea import NMEASerialCollector
        with tempfile.TemporaryDirectory() as folder:
            config = core.AppConfig(data_dir=folder)
            config.gps = core.GPSConfig(source='serial', port='COM7')
            engine = core.VeilbreakerApplication(config)
            try:
                with patch.object(NMEASerialCollector, 'collect', return_value=({}, ['GPS port COM7 could not be opened'])):
                    engine.collect_passive()
                record = next(r for r in engine.acquisition.records if r['source'] == 'gps_serial')
                self.assertFalse(record['required'])
            finally:
                engine.close()

    def test_passive_collection_uses_the_configured_source(self):
        with tempfile.TemporaryDirectory() as folder:
            config = core.AppConfig(data_dir=folder)
            config.gps = core.GPSConfig(source='off')
            engine = core.VeilbreakerApplication(config)
            try:
                with patch.object(core, 'make_gps_collector', wraps=core.make_gps_collector) as factory, \
                     patch.object(core.GPSDCollector, 'collect', side_effect=AssertionError('gpsd used')):
                    engine.collect_passive()
                factory.assert_called_once_with(config.gps)
            finally:
                engine.close()


if __name__ == '__main__':
    unittest.main()


class GPSSectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import os
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_gps_section_saves_source_port_and_baud(self):
        from veilbreaker.gui import CONFIGURATION_GROUPS, MainWindow
        from veilbreaker.settings_form import apply_hardware_settings
        self.assertIn('GPS', CONFIGURATION_GROUPS[0][1])
        with tempfile.TemporaryDirectory() as folder:
            window = MainWindow(core.AppConfig(data_dir=folder))
            try:
                fields = window.hardware_settings.fields
                source = fields['gps.source']
                self.assertEqual([source.itemData(i) for i in range(source.count())], ['auto', 'gpsd', 'serial', 'off'])
                values = window.hardware_settings.values()
                values.update({'gps.source': 'serial', 'gps.port': 'COM7', 'gps.baud': 4800})
                cfg = apply_hardware_settings(core.AppConfig(data_dir=folder).to_dict(), values)
                self.assertEqual((cfg.gps.source, cfg.gps.port, cfg.gps.baud), ('serial', 'COM7', 4800))
                values['gps.source'] = 'transmit'
                with self.assertRaises(ValueError):
                    apply_hardware_settings(core.AppConfig(data_dir=folder).to_dict(), values)
            finally:
                window.close()
