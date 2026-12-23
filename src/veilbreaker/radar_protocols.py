"""Read-only decoders for instrument serial output: HLK-LD2450, HLK-LD6004 and JSON lines.

Decoders only interpret bytes a device has already sent; nothing here writes to a
device. Every value is sensor-reported. Each ``feed`` call returns events:

* ``{'kind': 'targets', 'targets': [...]}``: present targets only (an empty list is valid);
* ``{'kind': 'presence', 'zones': [bool, bool, bool, bool]}``: LD6004 zone occupancy;
* ``{'kind': 'object', 'object': {...}}``: one JSON-lines object;
* ``{'kind': 'rejected', 'reason': str}``: a frame that failed validation;
* ``{'kind': 'other', 'type': '0x0100'}``: an LD6004 frame type that is not decoded.

Decoding is deterministic for the same sequence of chunks, so a recording can be
re-decoded to verify its stored frames.

Sources:
* HLK-LD2450 instruction manual (Hi-Link), section 6 "Communication protocols":
  256000 baud 8N1, about 10 frames/s, ``AA FF 03 00`` + 3 × 8-byte targets + ``55 CC``.
  x, y and speed are 16-bit little-endian with the top bit set for positive values;
  units mm, mm and cm/s; distance resolution is an unsigned gate size in mm. The
  manual does not say which speed sign means approaching. Its worked example states
  360 mm for ``40 01``; 0x0140 is 320 mm.
* HLK-LD6004: Hi-Link's user manual V1.0 (2025-09) publishes no data format. The layout
  here is community-documented (github.com/swherdman/HLK-LD6004 and its monitor script,
  corroborated by github.com/davidcoulson/esphome-hlk-ld6004): TinyFrame at 115200 8N1,
  ``01`` + ID, LEN, TYPE (u16 big-endian) + header checksum + LEN data bytes (little-endian
  fields) + data checksum; both checksums are ``~xor(bytes) & 0xFF``. Type 0x0A04 is a
  u32 count then 20-byte targets (x, y, z float32 metres; doppler int32 raw index;
  id int32 of undefined meaning). Type 0x0A0A is four u32 zone values (non-zero = occupied).
"""
import json
import math
import struct

MODELS = {
    'hlk_ld2450': 'HLK-LD2450 (24 GHz radar)',
    'hlk_ld6004': 'HLK-LD6004 (60 GHz radar)',
    'json_lines': 'JSON lines instrument',
}

LD2450_SPEED_UNIT = 'cm/s (sign: direction not defined by manual)'
LD6004_SPEED_UNIT = 'doppler index (raw)'


class Decoder:
    id = ''
    format_source = ''
    default_baud = 115200
    max_targets = 0
    max_buffer = 4096

    def __init__(self):
        self._buffer = bytearray()
        self.stats = {'frames': 0, 'rejected': 0, 'discarded_bytes': 0, 'other_types': {}}

    def _reject(self, reason):
        self.stats['rejected'] += 1
        return {'kind': 'rejected', 'reason': reason}

    def _discard(self, count):
        if count > 0:
            del self._buffer[:count]
            self.stats['discarded_bytes'] += count

    def feed(self, data):
        raise NotImplementedError


def _ld2450_signed(value):
    """Top bit 1: positive magnitude; top bit 0: negative magnitude (LD2450 manual, table 3)."""
    return value - 0x8000 if value & 0x8000 else -value


class LD2450Decoder(Decoder):
    id = 'hlk-ld2450'
    format_source = 'Hi-Link HLK-LD2450 instruction manual, section 6'
    default_baud = 256000
    max_targets = 3
    HEADER = b'\xAA\xFF\x03\x00'
    TAIL = b'\x55\xCC'
    LENGTH = 30

    def feed(self, data):
        self._buffer += data
        events = []
        while True:
            start = self._buffer.find(self.HEADER)
            if start < 0:
                # Keep a possible partial header at the end.
                keep = 0
                for size in range(len(self.HEADER) - 1, 0, -1):
                    if self._buffer.endswith(self.HEADER[:size]):
                        keep = size
                        break
                self._discard(len(self._buffer) - keep)
                break
            self._discard(start)
            if len(self._buffer) < self.LENGTH:
                break
            frame = bytes(self._buffer[:self.LENGTH])
            if frame[-2:] != self.TAIL:
                del self._buffer[:len(self.HEADER)]
                events.append(self._reject('LD2450 frame without 55 CC end marker'))
                continue
            del self._buffer[:self.LENGTH]
            targets = []
            for slot in range(3):
                raw = frame[4 + slot * 8:12 + slot * 8]
                if raw == b'\0' * 8:
                    continue
                x, y, speed, resolution = struct.unpack('<HHHH', raw)
                targets.append({'slot': slot + 1, 'x_m': _ld2450_signed(x) / 1000.0, 'y_m': _ld2450_signed(y) / 1000.0,
                                'z_m': None, 'speed': _ld2450_signed(speed), 'speed_unit': LD2450_SPEED_UNIT,
                                'resolution_m': resolution / 1000.0, 'id': None})
            self.stats['frames'] += 1
            events.append({'kind': 'targets', 'targets': targets})
        if len(self._buffer) > self.max_buffer:
            self._discard(len(self._buffer) - self.max_buffer)
        return events


def _tinyframe_checksum(data):
    value = 0
    for byte in data:
        value ^= byte
    return (~value) & 0xFF


class LD6004Decoder(Decoder):
    id = 'hlk-ld6004'
    format_source = 'community-documented (github.com/swherdman/HLK-LD6004); not published by Hi-Link'
    default_baud = 115200
    max_targets = 3
    MAX_LEN = 1024
    max_buffer = 4096

    def feed(self, data):
        self._buffer += data
        events = []
        while True:
            start = self._buffer.find(b'\x01')
            if start < 0:
                self._discard(len(self._buffer))
                break
            self._discard(start)
            if len(self._buffer) < 8:
                break
            head = bytes(self._buffer[:8])
            if _tinyframe_checksum(head[:7]) != head[7]:
                self._discard(1)
                continue
            _, _, length, frame_type = struct.unpack('>BHHH', head[:7])
            if length > self.MAX_LEN:
                del self._buffer[:8]
                events.append(self._reject(f'LD6004 frame length {length} exceeds {self.MAX_LEN}'))
                continue
            total = 8 + length + 1
            if len(self._buffer) < total:
                break
            payload = bytes(self._buffer[8:8 + length])
            checksum = self._buffer[8 + length]
            del self._buffer[:total]
            if _tinyframe_checksum(payload) != checksum:
                events.append(self._reject('LD6004 data checksum mismatch'))
                continue
            events.append(self._decode(frame_type, payload))
        if len(self._buffer) > self.max_buffer:
            self._discard(len(self._buffer) - self.max_buffer)
        return events

    def _decode(self, frame_type, payload):
        if frame_type == 0x0A04 and payload:
            if len(payload) < 4:
                return self._reject('LD6004 target frame too short')
            count = struct.unpack_from('<I', payload)[0]
            if len(payload) != 4 + 20 * count:
                return self._reject('LD6004 target count does not match frame length')
            targets = []
            for index in range(count):
                x, y, z, doppler, ident = struct.unpack_from('<fffii', payload, 4 + 20 * index)
                if not all(math.isfinite(value) for value in (x, y, z)):
                    return self._reject('LD6004 target has a non-finite coordinate')
                targets.append({'slot': index + 1, 'x_m': x, 'y_m': y, 'z_m': z, 'speed': doppler,
                                'speed_unit': LD6004_SPEED_UNIT, 'resolution_m': None, 'id': ident})
            self.stats['frames'] += 1
            return {'kind': 'targets', 'targets': targets}
        if frame_type == 0x0A0A and len(payload) == 16:
            self.stats['frames'] += 1
            return {'kind': 'presence', 'zones': [bool(v) for v in struct.unpack('<4I', payload)]}
        name = f'0x{frame_type:04X}'
        self.stats['other_types'][name] = self.stats['other_types'].get(name, 0) + 1
        return {'kind': 'other', 'type': name}


class _NonFinite(ValueError):
    pass


def _non_finite(token):
    raise _NonFinite(token)


def _finite_float(text):
    value = float(text)
    if not math.isfinite(value):
        raise _NonFinite(text)
    return value


class JsonLinesDecoder(Decoder):
    id = 'json-lines'
    format_source = 'one JSON object per line (UTF-8)'
    default_baud = 115200
    max_buffer = 65536

    def __init__(self):
        super().__init__()
        self._skipping = False

    def feed(self, data):
        self._buffer += data
        events = []
        while True:
            end = self._buffer.find(b'\n')
            if end < 0:
                if len(self._buffer) > self.max_buffer:
                    if not self._skipping:
                        events.append(self._reject('line longer than 65536 bytes'))
                    self._skipping = True
                    self._discard(len(self._buffer))
                break
            line = bytes(self._buffer[:end]).strip()
            del self._buffer[:end + 1]
            if self._skipping:
                self._skipping = False
                self.stats['discarded_bytes'] += len(line) + 1
                continue
            if not line:
                continue
            try:
                value = json.loads(line.decode('utf-8'), parse_constant=_non_finite, parse_float=_finite_float)
            except _NonFinite:
                events.append(self._reject('line has a non-finite number'))
                continue
            except (UnicodeDecodeError, ValueError, RecursionError):
                events.append(self._reject('line is not JSON'))
                continue
            if not isinstance(value, dict):
                events.append(self._reject('line is not a JSON object'))
                continue
            self.stats['frames'] += 1
            events.append({'kind': 'object', 'object': value})
        return events


_DECODERS = {'hlk_ld2450': LD2450Decoder, 'hlk_ld6004': LD6004Decoder, 'json_lines': JsonLinesDecoder}


def make_decoder(model):
    try:
        return _DECODERS[model]()
    except (KeyError, TypeError):
        raise ValueError(f'Unknown instrument model: {model!r}') from None


def default_baud(model):
    return make_decoder(model).default_baud
