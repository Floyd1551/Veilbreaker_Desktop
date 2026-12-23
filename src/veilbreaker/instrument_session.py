"""Read-only instrument transports and per-device reader threads.

Transports deliberately have no ``write`` method: Veilbreaker only listens to
instruments. A serial port is opened for reading and never written; a command's
stdin is not connected. One daemon thread per device reads chunks, decodes them and
posts ``('data', index, t, raw, events)``, ``('error', index, t, message)`` or
``('closed', index, t)`` to a queue that the user interface drains.
"""
import os
import signal
import subprocess
import threading

from .radar_protocols import make_decoder

READ_SIZE = 4096


class SerialTransport:
    """A serial port opened only for reading (pyserial, exclusive where supported)."""

    def __init__(self, port, baudrate):
        try:
            import serial  # type: ignore
        except ImportError:
            raise RuntimeError('Serial instruments require pyserial.') from None
        failures = (getattr(serial, 'SerialException', OSError), OSError, ValueError)
        try:
            try:
                self._serial = serial.Serial(port, baudrate, timeout=0.1, exclusive=True)
            except TypeError:
                # Older pyserial versions do not accept exclusive.
                self._serial = serial.Serial(port, baudrate, timeout=0.1)
        except failures as exc:
            raise RuntimeError(f'Serial port {port} is in use or unavailable: {exc}') from None
        self.ended = False

    def read(self, max_bytes):
        return self._serial.read(max_bytes)

    def close(self):
        try:
            self._serial.close()
        except Exception:
            pass


class CommandTransport:
    """Standard output of an operator-configured command; stdin is not connected.

    The command runs in its own process group so that stopping it also stops any child
    process it started (a shell, batch file or launcher). Stopping never blocks on the
    pipe: the reader thread owns standard output and closes it with ``release()``.
    """

    def __init__(self, argv):
        if not argv or not all(isinstance(item, str) and item for item in argv):
            raise ValueError('The instrument command must be a non-empty list of arguments.')
        options = {}
        if os.name == 'nt':
            options['creationflags'] = (getattr(subprocess, 'CREATE_NEW_PROCESS_GROUP', 0)
                                        | getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        else:
            options['start_new_session'] = True
        try:
            self._process = subprocess.Popen(list(argv), stdout=subprocess.PIPE, stdin=subprocess.DEVNULL,
                                             stderr=subprocess.DEVNULL, **options)
        except OSError as exc:
            raise RuntimeError(f'The instrument command could not start: {exc}') from None
        self.ended = False
        self._stopped = False

    def read(self, max_bytes):
        data = self._process.stdout.read1(max_bytes)
        if not data:
            self.ended = True
        return data

    def close(self):
        """Stop the command and every process in its group; bounded, never waits on the pipe."""
        process = self._process
        if self._stopped:
            return
        self._stopped = True
        if process.poll() is not None:
            return
        if os.name == 'nt':
            try:
                subprocess.run(['taskkill', '/T', '/F', '/PID', str(process.pid)], stdin=subprocess.DEVNULL,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5,
                               creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            except (OSError, subprocess.SubprocessError):
                pass
            if process.poll() is None:
                process.kill()
        else:
            self._signal_group(signal.SIGTERM)
            try:
                process.wait(0.5)
            except subprocess.TimeoutExpired:
                pass
            self._signal_group(signal.SIGKILL)
        try:
            process.wait(1)
        except subprocess.TimeoutExpired:
            pass

    def _signal_group(self, number):
        try:
            os.killpg(self._process.pid, number)
        except (OSError, AttributeError):
            try:
                self._process.send_signal(number)
            except OSError:
                pass

    def release(self):
        """Close standard output. Called by the reader thread once it has stopped reading."""
        try:
            self._process.stdout.close()
        except Exception:
            pass


def open_transport(device):
    """Open the read-only transport for an instrument configuration entry."""
    if device.model == 'json_lines' and device.json_command:
        return CommandTransport(device.json_command)
    port = (device.port or '').strip()
    if not port:
        raise ValueError('Choose a serial port for this instrument in Configuration → Instruments.')
    baudrate = device.baudrate or make_decoder(device.model).default_baud
    return SerialTransport(port, baudrate)


class DeviceReader:
    def __init__(self, index, transport, decoder, clock, events):
        self.index = index
        self.transport = transport
        self.decoder = decoder
        self.clock = clock
        self.events = events
        self._stopping = threading.Event()
        self._thread = threading.Thread(target=self._run, name=f'instrument-{index}', daemon=True)

    @property
    def running(self):
        return self._thread.is_alive()

    def start(self):
        self._thread.start()

    def stop(self):
        self._stopping.set()
        self.transport.close()
        if self._thread.is_alive() and threading.current_thread() is not self._thread:
            self._thread.join(2.5)

    def _run(self):
        try:
            while not self._stopping.is_set():
                raw = self.transport.read(READ_SIZE)
                if raw:
                    t = self.clock()
                    self.events.put(('data', self.index, t, bytes(raw), self.decoder.feed(raw)))
                elif getattr(self.transport, 'ended', False):
                    if not self._stopping.is_set():
                        self.events.put(('error', self.index, self.clock(), 'The instrument command ended.'))
                    break
        except Exception as exc:  # unplugged device, closed port, decoder fault
            if not self._stopping.is_set():
                self.events.put(('error', self.index, self.clock(), str(exc) or type(exc).__name__))
        finally:
            self.transport.close()
            release = getattr(self.transport, 'release', None)
            if release is not None:
                release()
            if self._stopping.is_set():
                self.events.put(('closed', self.index, self.clock()))
