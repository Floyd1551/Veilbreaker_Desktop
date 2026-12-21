"""Failure-path behaviour of hardware and host collectors.

All device behaviour here is SYNTHETIC: fake serial ports, fake sockets and stubbed
commands. These tests check that missing, failing, slow or disconnected devices
produce explicit outcomes and notes instead of crashes or invented values. They
are not hardware qualification (see docs/hardware-support.md).
"""
import json
import os
import socket
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from veilbreaker import core
from veilbreaker.core import (CellularConfig, CellularModemCollector, CommandResult, GPSDCollector,
                              LinuxNetworkCollector, SerialPortInfo, run_command)


class FakeSerial:
    """Scripted AT port. A response of None means the modem stays silent."""
    script = {}
    open_error = None
    disconnect_after = None

    def __init__(self, port, baudrate, timeout=None, write_timeout=None):
        if FakeSerial.open_error:
            raise FakeSerial.open_error
        self.pending = b''
        self.writes = 0

    def reset_input_buffer(self):
        self.pending = b''

    def write(self, data):
        self.writes += 1
        if FakeSerial.disconnect_after is not None and self.writes > FakeSerial.disconnect_after:
            raise OSError(5, 'Input/output error (device disconnected)')
        response = FakeSerial.script.get(data.decode('ascii').strip())
        if response is not None:
            self.pending = response.encode('ascii')

    def flush(self):
        pass

    @property
    def in_waiting(self):
        return len(self.pending)

    def read(self, n):
        chunk, self.pending = self.pending[:n], self.pending[n:]
        return chunk

    def close(self):
        pass


IDENTITY = {
    'AT': '\r\nOK\r\n',
    'ATI': '\r\nQuectel\r\nRM520N-GL\r\nRevision: SYNTHETIC\r\nOK\r\n',
    'AT+GMI': '\r\nQuectel\r\nOK\r\n',
    'AT+GMM': '\r\nRM520N-GL\r\nOK\r\n',
    'AT+GMR': '\r\nSYNTHETIC\r\nOK\r\n',
}


class SerialTestCase(unittest.TestCase):
    def setUp(self):
        FakeSerial.script, FakeSerial.open_error, FakeSerial.disconnect_after = dict(IDENTITY), None, None
        patcher = patch('serial.Serial', FakeSerial)
        patcher.start()
        self.addCleanup(patcher.stop)

    def collector(self, **overrides):
        config = CellularConfig(enabled=True, backend='serial', port='/dev/fake-modem',
                                timeout_s=0.05, probe_timeout_s=0.05, capture_neighbors=False)
        for key, value in overrides.items():
            setattr(config, key, value)
        return CellularModemCollector(config)


class RunCommandTests(unittest.TestCase):
    def test_missing_executable_is_reported_not_raised(self):
        result = run_command(['veilbreaker-no-such-tool-xyz'])
        self.assertEqual(result.returncode, 127)
        self.assertTrue(result.stderr)

    def test_timeout_is_marked(self):
        with patch('subprocess.run', side_effect=subprocess.TimeoutExpired(['tool'], 1)):
            result = run_command(['tool'], timeout_s=1)
        self.assertTrue(result.timed_out)
        self.assertEqual(result.returncode, 124)

    def test_permission_denied_is_reported_not_raised(self):
        with patch('subprocess.run', side_effect=PermissionError(13, 'Permission denied', 'hackrf_sweep')):
            result = run_command(['hackrf_sweep'])
        self.assertEqual(result.returncode, 126)
        self.assertIn('Permission denied', result.stderr)

    def test_other_launch_failure_is_reported_not_raised(self):
        with patch('subprocess.run', side_effect=OSError(8, 'Exec format error')):
            result = run_command(['tool'])
        self.assertEqual(result.returncode, 126)
        self.assertIn('Exec format error', result.stderr)


class LinuxNetworkFailureTests(unittest.TestCase):
    def collect(self, results):
        calls = iter(results)
        with patch.object(LinuxNetworkCollector, 'available', return_value=True), \
             patch('veilbreaker.core.run_command', side_effect=lambda argv, timeout: next(calls)):
            return LinuxNetworkCollector().collect()

    def test_missing_ip_command_is_noted(self):
        with patch.object(LinuxNetworkCollector, 'available', return_value=False):
            metrics, notes = LinuxNetworkCollector().collect()
        self.assertEqual(metrics, {})
        self.assertTrue(any('ip command not found' in n for n in notes))

    def test_failed_route_query_is_noted(self):
        metrics, notes = self.collect([CommandResult(['ip'], 1, '', 'RTNETLINK answers: Operation not permitted', 0.1)])
        self.assertNotIn('gateway_ip', metrics)
        self.assertTrue(any('default route' in n and 'Operation not permitted' in n for n in notes), notes)

    def test_no_default_route_is_noted_not_invented(self):
        metrics, notes = self.collect([CommandResult(['ip'], 0, '[]', '', 0.1)])
        self.assertNotIn('gateway_ip', metrics)
        self.assertNotIn('interface', metrics)
        self.assertTrue(any('No default route' in n for n in notes), notes)

    def test_malformed_link_and_address_output_is_noted(self):
        route = CommandResult(['ip'], 0, json.dumps([{'gateway': '192.0.2.1', 'dev': 'wwan0'}]), '', 0.1)
        bad = CommandResult(['ip'], 0, '{not json', '', 0.1)
        metrics, notes = self.collect([route, bad, bad])
        self.assertEqual(metrics['gateway_ip'], '192.0.2.1')
        self.assertNotIn('mtu', metrics)
        self.assertNotIn('ipv4_present', metrics)
        self.assertTrue(any('link' in n for n in notes), notes)
        self.assertTrue(any('address' in n for n in notes), notes)


class FakeGpsdSocket:
    def __init__(self, lines=(), error=None):
        self.data = b''.join(line.encode() + b'\n' for line in lines)
        self.error = error
        self.closed = False

    def settimeout(self, _):
        pass

    def sendall(self, _):
        pass

    def recv(self, n):
        if self.error:
            raise self.error
        chunk, self.data = self.data[:n], self.data[n:]
        return chunk

    def close(self):
        self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class GpsdFailureTests(unittest.TestCase):
    def collect(self, sock):
        with patch('socket.create_connection', return_value=sock):
            return GPSDCollector(timeout_s=0.05).collect()

    def test_unreachable_gpsd_is_optional_and_silent(self):
        with patch('socket.create_connection', side_effect=ConnectionRefusedError(111, 'refused')):
            self.assertEqual(GPSDCollector(timeout_s=0.05).collect(), ({}, []))

    def test_read_error_is_noted_and_socket_closed(self):
        sock = FakeGpsdSocket(error=OSError(104, 'Connection reset by peer'))
        metrics, notes = self.collect(sock)
        self.assertEqual(metrics, {})
        self.assertTrue(any('gpsd read failed' in n for n in notes), notes)
        self.assertTrue(sock.closed)

    def test_no_position_report_is_noted(self):
        sock = FakeGpsdSocket(['{"class":"VERSION","release":"3.25"}', 'garbage'])
        metrics, notes = self.collect(sock)
        self.assertEqual(metrics, {})
        self.assertTrue(any('no position report' in n for n in notes), notes)

    def test_no_fix_is_recorded_without_coordinates(self):
        sock = FakeGpsdSocket(['{"class":"TPV","mode":1}'])
        metrics, notes = self.collect(sock)
        self.assertEqual(metrics, {'gps_fix': False, 'gps_mode': 1})
        self.assertEqual(notes, [])


class ModemFailureTests(SerialTestCase):
    def test_no_candidate_ports_is_noted(self):
        collector = self.collector(port='auto')
        with patch('veilbreaker.core.list_serial_ports', return_value=[]):
            metrics, notes = collector.collect()
        self.assertEqual(metrics, {})
        self.assertTrue(any('No safe auto-probe modem ports' in n for n in notes))

    def test_permission_denied_port_is_noted_with_port(self):
        FakeSerial.open_error = PermissionError(13, "Permission denied: '/dev/fake-modem'")
        metrics, notes = self.collector().collect()
        self.assertEqual(metrics, {})
        self.assertTrue(any('/dev/fake-modem' in n and 'Permission denied' in n for n in notes), notes)

    def test_silent_port_is_not_treated_as_a_modem(self):
        FakeSerial.script = {}
        metrics, notes = self.collector().collect()
        self.assertEqual(metrics, {})
        self.assertTrue(any('no AT response' in n for n in notes), notes)

    def test_commands_without_final_result_are_noted_and_left_unknown(self):
        FakeSerial.script['AT+CSQ'] = None
        FakeSerial.script['AT+COPS?'] = '\r\n+COPS: 0,0,"SYNTHETIC",13\r\nOK\r\n'
        metrics, notes = self.collector().collect()
        self.assertTrue(metrics['cellular_read_only'])
        self.assertNotIn('rssi', metrics)
        self.assertNotIn('csq_rssi_code', metrics)
        self.assertTrue(any(n.startswith('AT+CSQ:') and 'no final result code' in n for n in notes), notes)
        self.assertFalse(any(n.startswith('AT+COPS?:') for n in notes), notes)

    def test_complete_lines_without_final_result_are_kept_and_noted(self):
        # Regression fixture from the Codex review (2026-12-20): a parseable line with no final OK.
        FakeSerial.script['AT+CSQ'] = '\r\n+CSQ: 15,99\r\n'
        metrics, notes = self.collector().collect()
        self.assertEqual(metrics['csq_rssi_code'], 15)
        self.assertEqual(metrics['rssi'], -83)
        note = next(n for n in notes if n.startswith('AT+CSQ:'))
        self.assertIn('no final result code', note)
        self.assertIn('1 complete response line was kept', note)
        self.assertNotIn('discarded', note)

    def test_unterminated_trailing_line_is_discarded(self):
        # The read ended mid-line: "+CSQ: 1" could be the start of "+CSQ: 15,99".
        FakeSerial.script['AT+CSQ'] = '\r\n+CSQ: 1'
        metrics, notes = self.collector().collect()
        self.assertNotIn('csq_rssi_code', metrics)
        self.assertNotIn('rssi', metrics)
        note = next(n for n in notes if n.startswith('AT+CSQ:'))
        self.assertIn("unterminated trailing line was discarded: '+CSQ: 1'", note)
        self.assertIn('remain unknown', note)

    def test_session_returns_only_complete_lines_on_timeout(self):
        FakeSerial.script['AT+CSQ'] = '\r\n+CSQ: 15,99\r\n+CSQ: 2'
        with core.ATSerialSession('/dev/fake-modem', 115200, 0.2) as at:
            self.assertEqual(at.command('AT+CSQ', 0.2), '+CSQ: 15,99')
            self.assertEqual(at.last_fragment, '+CSQ: 2')
            FakeSerial.script['AT'] = '\r\nOK\r\n'
            self.assertEqual(at.command('AT', 0.2), 'OK')
            self.assertEqual(at.last_fragment, '')

    def test_disconnect_mid_session_keeps_partial_evidence_and_notes(self):
        FakeSerial.script['AT+CPIN?'] = '\r\n+CPIN: READY\r\nOK\r\n'
        # Probe uses its own session; the collection session disconnects after two commands.
        real_init = FakeSerial.__init__
        sessions = []

        def init(self, *args, **kwargs):
            real_init(self, *args, **kwargs)
            sessions.append(self)
            if len(sessions) == 2:
                FakeSerial.disconnect_after = 6
        with patch.object(FakeSerial, '__init__', init):
            metrics, notes = self.collector().collect()
        self.assertEqual(metrics['cellular_driver'], 'quectel_rm5xx')
        self.assertTrue(any('disconnected' in n for n in notes), notes)
        self.assertTrue(metrics['cellular_read_only'])


class EvidenceCopyFailureTests(unittest.TestCase):
    def test_raw_sweep_copy_failure_is_recorded_in_collector_notes(self):
        with tempfile.TemporaryDirectory() as folder:
            config = core.AppConfig(data_dir=folder)
            raw = Path(folder) / 'elsewhere' / 'sweep.csv'
            raw.parent.mkdir()
            raw.write_text('synthetic', encoding='utf-8')
            summary = core.SweepSummary(**{name: None for name in core.SweepSummary.__dataclass_fields__})
            summary.csv_path = str(raw)
            report = core.DiagnosticReport('OK', 100, 100, [], [], [], [], {}, 'test')
            with patch('veilbreaker.sdr_report.build_sdr_report', return_value={'ranges': []}), \
                 patch('veilbreaker.sdr_report.report_html', return_value=''), \
                 patch('veilbreaker.band_summary.band_csv', return_value=''), \
                 patch('shutil.copy2', side_effect=OSError(28, 'No space left on device')):
                core.write_evidence_pack(config, 'run-copy', {}, report, ['existing note'], [summary])
            notes = (config.artifacts_dir / 'run-copy' / 'collector_notes.txt').read_text(encoding='utf-8')
        self.assertIn('existing note', notes)
        self.assertIn('sweep.csv', notes)
        self.assertIn('No space left on device', notes)


if __name__ == '__main__':
    unittest.main()
