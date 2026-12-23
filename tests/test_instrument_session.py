import queue
import subprocess
import sys
import time
import types
import unittest
from unittest import mock

from veilbreaker import instrument_session
from veilbreaker.instrument_session import CommandTransport, DeviceReader, SerialTransport, open_transport
from veilbreaker.radar_protocols import make_decoder
from test_radar_protocols import LD2450_EXAMPLE


class FakeTransport:
    def __init__(self, chunks, error=None):
        self.chunks = list(chunks)
        self.error = error
        self.closed = False

    def read(self, max_bytes):
        if self.chunks:
            return self.chunks.pop(0)
        if self.error:
            raise self.error
        time.sleep(0.01)
        return b''

    def close(self):
        self.closed = True


def drain_until(events, kind, timeout=3.0):
    seen = []
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            item = events.get(timeout=0.05)
        except queue.Empty:
            continue
        seen.append(item)
        if item[0] == kind:
            return seen
    raise AssertionError(f'no {kind!r} item; saw {seen!r}')


class DeviceReaderTests(unittest.TestCase):
    def test_reader_posts_data_with_clock_time(self):
        events = queue.Queue()
        transport = FakeTransport([LD2450_EXAMPLE])
        reader = DeviceReader(0, transport, make_decoder('hlk_ld2450'), lambda: 5.0, events)
        reader.start()
        seen = drain_until(events, 'data')
        kind, index, t, raw, decoded = seen[-1]
        self.assertEqual((kind, index, t, raw), ('data', 0, 5.0, LD2450_EXAMPLE))
        self.assertEqual(decoded[0]['kind'], 'targets')
        reader.stop()
        drain_until(events, 'closed')
        self.assertTrue(transport.closed)
        self.assertFalse(reader.running)

    def test_read_error_posts_error_and_ends(self):
        events = queue.Queue()
        reader = DeviceReader(1, FakeTransport([], OSError('device disconnected')), make_decoder('hlk_ld2450'),
                              time.monotonic, events)
        reader.start()
        seen = drain_until(events, 'error')
        self.assertEqual(seen[-1][1], 1)
        self.assertIn('device disconnected', seen[-1][3])
        reader._thread.join(2)
        self.assertFalse(reader.running)


class FakeSerialModule:
    class SerialException(OSError):
        pass

    def __init__(self, fail=None):
        self.fail = fail
        self.instances = []
        module = self

        class Serial:
            def __init__(self, port, baudrate, **kwargs):
                if module.fail:
                    raise module.fail
                self.port, self.baudrate, self.kwargs = port, baudrate, kwargs
                self.closed = False
                module.instances.append(self)

            def read(self, n):
                return LD2450_EXAMPLE[:n]

            def write(self, data):
                raise AssertionError('Veilbreaker must never write to an instrument')

            def close(self):
                self.closed = True

        self.Serial = Serial


class TransportTests(unittest.TestCase):
    def test_transports_have_no_write(self):
        self.assertFalse(hasattr(SerialTransport, 'write'))
        self.assertFalse(hasattr(CommandTransport, 'write'))

    def test_serial_never_writes(self):
        fake = FakeSerialModule()
        with mock.patch.dict(sys.modules, {'serial': fake}):
            transport = SerialTransport('COM7', 256000)
            self.assertEqual(transport.read(30), LD2450_EXAMPLE)
            transport.close()
        opened, = fake.instances
        self.assertEqual((opened.port, opened.baudrate), ('COM7', 256000))
        self.assertIs(opened.kwargs.get('exclusive'), True)
        self.assertTrue(opened.closed)

    def test_serial_open_failure_is_readable(self):
        fake = FakeSerialModule(FakeSerialModule.SerialException('busy'))
        fake.SerialException = FakeSerialModule.SerialException
        with mock.patch.dict(sys.modules, {'serial': fake}):
            with self.assertRaises(RuntimeError) as caught:
                SerialTransport('COM9', 115200)
        self.assertIn('port COM9 is in use or unavailable', str(caught.exception))

    def test_command_transport_reads_stdout_and_stdin_is_devnull(self):
        transport = CommandTransport([sys.executable, '-c', 'print(\'{"v": 1}\')'])
        data = b''
        for _ in range(100):
            chunk = transport.read(4096)
            if not chunk:
                break
            data += chunk
        transport.close()
        self.assertEqual(data.replace(b'\r\n', b'\n'), b'{"v": 1}\n')
        captured = {}

        class FakePopen:
            def __init__(self, argv, **kwargs):
                captured.update(kwargs)
                self.stdout = types.SimpleNamespace(read1=lambda n: b'', close=lambda: None)

            def poll(self):
                return 0

        with mock.patch.object(instrument_session.subprocess, 'Popen', FakePopen):
            CommandTransport(['tool']).close()
        self.assertIs(captured['stdin'], subprocess.DEVNULL)

    def test_open_transport_chooses_by_model(self):
        fake = FakeSerialModule()
        device = types.SimpleNamespace(model='hlk_ld6004', port='/dev/ttyUSB0', baudrate=0, json_command=None)
        with mock.patch.dict(sys.modules, {'serial': fake}):
            open_transport(device).close()
        self.assertEqual(fake.instances[0].baudrate, 115200)
        with self.assertRaises(ValueError):
            open_transport(types.SimpleNamespace(model='hlk_ld2450', port='', baudrate=0, json_command=None))
        command = types.SimpleNamespace(model='json_lines', port='', baudrate=0,
                                        json_command=[sys.executable, '-c', 'pass'])
        transport = open_transport(command)
        self.assertIsInstance(transport, CommandTransport)
        transport.close()



def _live_members(group):
    """Processes in a process group that are not zombies (Linux /proc)."""
    import os
    alive = []
    for entry in os.listdir('/proc'):
        if not entry.isdigit():
            continue
        try:
            with open(f'/proc/{entry}/stat', encoding='utf-8') as handle:
                fields = handle.read().rsplit(')', 1)[1].split()
        except OSError:
            continue
        if int(fields[2]) == group and fields[0] != 'Z':
            alive.append(int(entry))
    return alive


@unittest.skipUnless(sys.platform.startswith('linux'), 'process-group check reads /proc')
class CommandStopTests(unittest.TestCase):
    def test_stop_does_not_hang_on_a_quiet_wrapper_child(self):
        transport = CommandTransport(['sh', '-c', 'sleep 30; echo {}'])
        group = transport._process.pid
        events = queue.Queue()
        reader = DeviceReader(0, transport, make_decoder('json_lines'), time.monotonic, events)
        reader.start()
        time.sleep(0.3)
        started = time.monotonic()
        reader.stop()
        self.assertLess(time.monotonic() - started, 3.5)
        deadline = time.monotonic() + 3.0
        while reader.running and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertFalse(reader.running)
        while _live_members(group) and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertEqual(_live_members(group), [])

if __name__ == '__main__':
    unittest.main()
