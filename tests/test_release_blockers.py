"""Pre-1.0 review blockers (docs/qualification/1.0-review-2026-12-25.md, wave 1)."""
import json
import tempfile
import unittest
from unittest.mock import patch

from veilbreaker import core


def finding_ids(metrics):
    return {f.finding_id for f in core.VeilbreakerLogicEngine().analyze(metrics).findings}


class UnknownYesNoValues(unittest.TestCase):
    """B-1: an unknown yes/no value stays unknown; it never becomes a measured 'no'."""

    def test_null_and_unknown_strings_are_not_false(self):
        normal = core.MetricNormalizer().normalize(
            {'modem_registered': None, 'gateway_reachable': 'unknown', 'sim_ready': 'n/a', 'dns_success': ''})
        for key in ('modem_registered', 'gateway_reachable', 'sim_ready', 'dns_success'):
            with self.subTest(key=key):
                self.assertIsNone(normal.get(key))

    def test_explicit_values_still_parse(self):
        normal = core.MetricNormalizer().normalize(
            {'modem_registered': 'no', 'gateway_reachable': 'false', 'sim_ready': 'READY', 'dns_success': 0,
             'apn_attached': True, 'gps_fix': 'down', 'ipv4_present': 1})
        self.assertEqual([normal[k] for k in ('modem_registered', 'gateway_reachable', 'sim_ready', 'dns_success',
                                              'apn_attached', 'gps_fix', 'ipv4_present')],
                         [False, False, True, False, True, False, True])

    def test_unknown_values_raise_no_critical_findings(self):
        ids = finding_ids({'modem_registered': None, 'gateway_reachable': 'unknown', 'rsrp': -90, 'sinr': 12})
        self.assertNotIn('CELL-REG-002', ids)
        self.assertNotIn('WAN-001', ids)
        self.assertIn('CELL-REG-002', finding_ids({'modem_registered': 'no'}))



BUSYBOX = """PING 192.0.2.1 (192.0.2.1): 56 data bytes
64 bytes from 192.0.2.1: seq=0 ttl=64 time=1.204 ms
64 bytes from 192.0.2.1: seq=1 ttl=64 time=1.100 ms

--- 192.0.2.1 ping statistics ---
2 packets transmitted, 2 packets received, 0% packet loss
round-trip min/avg/max = 1.100/1.152/1.204 ms
"""


class PingThatCannotRun(unittest.TestCase):
    """B-2: when ping cannot run, reachability is unknown and a note says why."""

    def collect(self, ping):
        config = core.AppConfig(public_ping_target='192.0.2.9', dns_test_host='')
        with patch.object(core, 'ping_host', side_effect=ping):
            return core.ActiveNetworkCollector(config, {'gateway_ip': '192.0.2.1'}).collect()

    def test_missing_ping_leaves_reachability_unknown(self):
        with patch.object(core, 'command_exists', return_value=False):
            result = core.ping_host('192.0.2.1')
        self.assertFalse(result.measured)
        metrics, notes = self.collect(lambda *a, **k: result)
        self.assertNotIn('gateway_reachable', metrics)
        self.assertNotIn('internet_reachable', metrics)
        self.assertTrue(any('could not run' in n for n in notes), notes)

    def test_permission_error_is_not_a_measurement(self):
        text = 'ping: socktype: SOCK_RAW\nping: socket: Operation not permitted\n'
        result = core._parse_ping_output(text, system='linux', returncode=2)
        self.assertFalse(result.measured)

    def test_total_loss_is_still_a_measurement(self):
        text = '--- 192.0.2.1 ping statistics ---\n5 packets transmitted, 0 received, 100% packet loss, time 4093ms\n'
        result = core._parse_ping_output(text, system='linux', returncode=1)
        self.assertTrue(result.measured)
        self.assertFalse(result.reachable)
        metrics, _ = self.collect(lambda *a, **k: result)
        self.assertIs(metrics['gateway_reachable'], False)

    def test_busybox_summary_is_read(self):
        result = core._parse_ping_output(BUSYBOX, system='linux', returncode=0)
        self.assertTrue(result.measured)
        self.assertTrue(result.reachable)
        self.assertEqual((result.transmitted, result.received, result.loss_pct), (2, 2, 0.0))
        self.assertEqual((result.min_ms, result.avg_ms, result.max_ms), (1.1, 1.152, 1.204))

    def test_windows_tool_failure_is_not_a_measurement(self):
        result = core._parse_ping_output('', system='windows', returncode=126)
        self.assertFalse(result.measured)
        lost = core._parse_ping_output('Request timed out.\nRequest timed out.\n', system='windows', returncode=1)
        self.assertTrue(lost.measured)
        self.assertFalse(lost.reachable)



class FinishedRunsAreNotRecovered(unittest.TestCase):
    """B-3: a finished run moved to Trash keeps its evidence when recovery runs."""

    def finished_run(self, folder):
        cfg = core.AppConfig(data_dir=folder)
        app = core.VeilbreakerApplication(cfg)
        try:
            with patch.object(app, 'collect_passive', return_value=({'host_os': 'test', 'rsrp': -90}, [])):
                result = app.run()
        finally:
            app.close()
        return cfg, result

    def test_checkpoint_is_marked_complete_after_save(self):
        with tempfile.TemporaryDirectory() as folder:
            cfg, result = self.finished_run(folder)
            state = json.loads((cfg.artifacts_dir / result.run_id / 'recovery.json').read_text(encoding='utf-8'))
            self.assertEqual(state['state'], 'complete')

    def test_trashed_run_with_a_running_checkpoint_is_left_alone(self):
        from veilbreaker import library
        from veilbreaker.recovery import recover_runs
        with tempfile.TemporaryDirectory() as folder:
            cfg, result = self.finished_run(folder)
            checkpoint = cfg.artifacts_dir / result.run_id / 'recovery.json'
            state = json.loads(checkpoint.read_text(encoding='utf-8'))
            state['state'] = 'running'   # a save that failed after the pack was written, or an older build
            checkpoint.write_text(json.dumps(state), encoding='utf-8')
            report = (cfg.artifacts_dir / result.run_id / 'report.json').read_bytes()
            entry = library.trash_run(cfg, result.run_id)
            with patch('veilbreaker.recovery.process_alive', return_value=False):
                outcome = recover_runs(cfg)
            self.assertEqual(outcome['recovered'], [])
            self.assertEqual((cfg.artifacts_dir / result.run_id / 'report.json').read_bytes(), report)
            library.restore_entry(cfg, entry)



EM9191_ATI = ('ATI\r\nManufacturer: Sierra Wireless, Incorporated\r\nModel: EM9191\r\nRevision: 02.08.01.00\r\n'
              'IMEI: 353533101234567\r\nIMEI SV: 12\r\nFSN: 4L1234567890A1\r\n+GCAP: +CGSM\r\n\r\nOK\r\n')
SIMCOM_ATI = 'ATI\r\nManufacturer: SIMCOM INCORPORATED\r\nModel: SIMCOM_SIM8262A-M2\r\nRevision: 2.0\r\nIMEI: 861234567890123\r\n\r\nOK\r\n'


class ModemIdentifiersStayOut(unittest.TestCase):
    """B-4: the ATI reply never carries IMEI or serial numbers into stored identity."""

    def test_identifier_lines_are_dropped_from_identity(self):
        for ati in (EM9191_ATI, SIMCOM_ATI):
            identity = core.parse_generic_3gpp({'ATI': ati})['modem_identity']
            with self.subTest(identity=identity):
                for secret in ('IMEI', 'FSN', '353533101234567', '861234567890123', '4L1234567890A1'):
                    self.assertNotIn(secret, identity)
                self.assertIn('Model:', identity)

    def test_sierra_driver_is_still_detected(self):
        identity = core.parse_generic_3gpp({'ATI': EM9191_ATI})['modem_identity']
        self.assertEqual(core.detect_modem_driver(identity, 'auto').driver_id, 'sierra_em9')

    def test_raw_ati_is_redacted_unless_identifiers_are_on(self):
        responses = {'ATI': EM9191_ATI}
        redacted = core.redact_identifier_responses(responses, collect_identifiers=False)
        self.assertNotIn('353533101234567', redacted['ATI'])
        self.assertIn('EM9191', redacted['ATI'])
        self.assertEqual(core.redact_identifier_responses(responses, collect_identifiers=True), responses)



def gstatus(emm, ps):
    return ('!GSTATUS: \r\nCurrent Time:  1234\t\tTemperature: 41\r\n'
            f'System mode:   LTE        \tPS state:  {ps}\r\n'
            f'EMM state:     {emm}     \tRRC state:  RRC Idle\r\n\r\nOK\r\n')


class SierraStatesAreReadWhole(unittest.TestCase):
    """B-5: 'Deregistered' and 'Not attached' are not read as registered and attached."""

    def parse(self, emm, ps, cereg=None):
        responses = {'AT!GSTATUS?': gstatus(emm, ps)}
        if cereg:
            responses['AT+CEREG?'] = f'+CEREG: {cereg}\r\n\r\nOK\r\n'
        return core.SierraEM9Driver().parse(responses)

    def test_no_service_states(self):
        m = self.parse('Deregistered', 'Not attached')
        self.assertIs(m.get('modem_registered'), False)
        self.assertIs(m.get('apn_attached'), False)

    def test_service_states(self):
        m = self.parse('Registered', 'Attached')
        self.assertIs(m.get('modem_registered'), True)
        self.assertIs(m.get('apn_attached'), True)

    def test_gstatus_never_overrides_cereg(self):
        m = self.parse('Registered', 'Attached', cereg='0,2')
        self.assertIs(m.get('modem_registered'), False)
        self.assertIn('CELL-REG-002', finding_ids(m))



class SoapyNeverEnablesTheHackRFAmplifier(unittest.TestCase):
    """B-6: soapy_power's overall gain turns a HackRF's RF amplifier on above 51 dB."""

    def argv(self, device, gain):
        from pathlib import Path
        from veilbreaker import receivers
        cfg = core.SDRConfig(receiver='soapy_power', device=device, gain_db=gain)
        collector = receivers.SweepToolCollector(cfg, Path(tempfile.gettempdir()))
        r = core.SDRRange('test', 900, 930)
        collector._validate(r)
        return collector.argv('soapy_power', r, Path('out.csv'))

    def test_hackrf_device_gets_element_gains_with_the_amplifier_off(self):
        argv = self.argv('driver=hackrf', 76)
        self.assertNotIn('-g', argv)
        spec = argv[argv.index('-G') + 1]
        self.assertIn('AMP=0', spec)
        parts = dict(item.split('=') for item in spec.split(','))
        self.assertLessEqual(int(parts['LNA']), 40)
        self.assertLessEqual(int(parts['VGA']), 62)
        self.assertEqual(int(parts['LNA']) % 8, 0)

    def test_other_devices_keep_overall_gain(self):
        argv = self.argv('driver=uhd', 60)
        self.assertEqual(argv[argv.index('-g') + 1], '60')
        self.assertNotIn('-G', argv)

    def test_unnamed_device_is_capped_where_a_hackrf_amplifier_would_switch_on(self):
        self.assertIn('-g', self.argv('', 51))
        with self.assertRaisesRegex(ValueError, 'amplifier'):
            self.argv('', 52)



class Port:
    def __init__(self, device, description, vid=None, manufacturer='', hwid=''):
        self.device, self.description, self.vid, self.pid = device, description, vid, None
        self.manufacturer, self.hwid = manufacturer, hwid


class GPSAndDiagnosticPortsAreNeverProbed(unittest.TestCase):
    """B-7: u-blox GPS dongles, NMEA, DM and instrument ports are not sent AT commands."""

    PORTS = [
        Port('/dev/ttyACM0', 'u-blox 7 - GPS/GNSS Receiver', 0x1546, 'u-blox AG'),
        Port('/dev/ttyACM1', 'u-blox SARA-R5 AT port', 0x1546, 'u-blox AG'),
        Port('/dev/ttyUSB0', 'Quectel USB DM Port', 0x2C7C, 'Quectel'),
        Port('/dev/ttyUSB1', 'Quectel USB NMEA Port', 0x2C7C, 'Quectel'),
        Port('/dev/ttyUSB2', 'Quectel USB AT Port', 0x2C7C, 'Quectel'),
        Port('/dev/ttyUSB3', 'Sierra Wireless Diagnostic Port', 0x1199, 'Sierra Wireless'),
        Port('/dev/ttyUSB4', 'USB Serial', None),
    ]

    def candidates(self, scan_all=False, instrument_port=None):
        import sys
        import types
        lp = types.ModuleType('serial.tools.list_ports')
        lp.comports = lambda: self.PORTS
        tools = types.ModuleType('serial.tools')
        tools.list_ports = lp
        serial = types.ModuleType('serial')
        serial.tools = tools
        cfg = core.AppConfig()
        cfg.cellular.scan_all_ports = scan_all
        if instrument_port:
            cfg.instruments = [core.InstrumentConfig(name='radar', model='ld6004', port=instrument_port)]
        with patch.dict(sys.modules, {'serial': serial, 'serial.tools': tools, 'serial.tools.list_ports': lp}), \
                patch.object(core, '_modemmanager_at_ports', return_value=[]):
            collector = core.CellularModemCollector(cfg.cellular, exclude_ports=core.gps_ports(cfg))
            return [p.device for p in collector._candidate_ports()]

    def test_only_at_ports_are_candidates(self):
        self.assertEqual(self.candidates(), ['/dev/ttyACM1', '/dev/ttyUSB2'])

    def test_scan_all_still_skips_gps_nmea_and_diagnostic_ports(self):
        found = self.candidates(scan_all=True)
        for device in ('/dev/ttyACM0', '/dev/ttyUSB0', '/dev/ttyUSB1', '/dev/ttyUSB3'):
            self.assertNotIn(device, found)

    def test_instrument_ports_are_excluded(self):
        self.assertNotIn('/dev/ttyUSB2', self.candidates(instrument_port='/dev/ttyUSB2'))



class MapExportsKeepFullCoordinates(unittest.TestCase):
    """B-8: CSV and KML exports keep GPS coordinates to the precision recorded."""

    def rows(self):
        from test_map_export import fix, ids
        from veilbreaker import map_export
        from veilbreaker.map_data import build_map_data
        model = build_map_data([dict(run_id='r1', label='Site A',
                                     locations=[fix(latitude_deg=37.7749295, longitude_deg=-122.4194155)])])
        model['run_metrics'] = {'r1': {'rsrp': -95}}
        self.model = model
        return map_export, map_export.export_rows(model, ids(model))

    def test_csv(self):
        import csv
        import io
        map_export, rows = self.rows()
        row = next(csv.DictReader(io.StringIO(map_export.to_csv(rows))))
        self.assertEqual((row['latitude'], row['longitude']), ('37.7749295', '-122.4194155'))
        self.assertEqual(row['rsrp (dBm)'], '-95')

    def test_kml(self):
        map_export, rows = self.rows()
        self.assertIn('-122.4194155,37.7749295,0', map_export.to_kml(rows, 'rsrp', self.model))



class InstallsShipOnlyUserDocs(unittest.TestCase):
    """B-9: a build ships the user guides, not planning, handoff or agent material."""

    def test_curated_docs_only(self):
        import sys
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        sys.path.insert(0, str(root / 'tools'))
        import build_release
        with tempfile.TemporaryDirectory() as folder:
            bundle = Path(folder)
            build_release.copy_user_docs(root, bundle)
            shipped = sorted(p.relative_to(bundle / 'docs').as_posix() for p in (bundle / 'docs').rglob('*') if p.is_file())
            self.assertIn('receivers.md', shipped)
            self.assertIn('hardware-support.md', shipped)
            for path in shipped:
                with self.subTest(path=path):
                    self.assertFalse(path.startswith(('handoff/', 'planning/', 'superpowers/')))
                    text = (bundle / 'docs' / path).read_text(encoding='utf-8')
                    for word in ('floyd', 'Codex', 'Claude', "owner's", 'C:\\Users'):
                        self.assertNotIn(word, text)

    def test_owner_paths_are_not_in_repository_docs(self):
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        # docs/VERIFICATION.md moved to docs/history in the 1.0 review (R-8).
        for path in [root / 'PROJECT_STATE.md', root / 'docs' / 'history' / 'VERIFICATION.md', root / 'docs' / 'handoff' / 'LOCAL_ENVIRONMENT.md']:
            with self.subTest(path=path.name):
                self.assertNotIn('Users\\floyd', path.read_text(encoding='utf-8'))



class PersonalUseRelease(unittest.TestCase):
    """B-10 and owner decisions D-1, D-2: no licence page for the personal-use release; a contact address."""

    def root(self):
        from pathlib import Path
        return Path(__file__).resolve().parents[1]

    def test_setup_shows_no_draft_licence_page(self):
        iss = (self.root() / 'installer' / 'Veilbreaker.iss').read_text(encoding='utf-8')
        self.assertNotIn('LicenseFile=', iss)
        self.assertIn('AppContact=Floyd1551@gmail.com', iss)
        self.assertTrue((self.root() / 'installer' / 'LICENSE-AGREEMENT.txt').is_file(), 'kept for the later release')

    def test_written_offer_and_package_name_a_contact(self):
        import sys
        sys.path.insert(0, str(self.root() / 'tools'))
        import third_party_notices
        offer = ' '.join(third_party_notices.WRITTEN_OFFER)
        self.assertIn('Jesse C. Floyd', offer)
        self.assertIn('Floyd1551@gmail.com', offer)
        self.assertIn('Maintainer: Jesse C. Floyd <Floyd1551@gmail.com>',
                      (self.root() / 'tools' / 'build_linux.py').read_text(encoding='utf-8'))

    def test_about_box_says_radio_receive_only_and_network_tests_send_traffic(self):
        from veilbreaker import legal
        text = ' '.join(legal.about_text().split())
        self.assertIn('does not transmit radio signals', text)
        self.assertIn('Network tests send traffic only when you choose them', text)
        self.assertIn(legal.CONTACT_EMAIL, text)


if __name__ == '__main__':
    unittest.main()
