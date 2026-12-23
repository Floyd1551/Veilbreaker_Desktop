"""Instrument captures: journal while recording, finalize to one self-contained JSON file.

A capture keeps every device's raw bytes (base64, with times on one shared clock) and
the frames decoded from them. Loading rebuilds the whole capture from the raw bytes,
the operator-stated instrument entries, the start time, the status and the notes; any
difference fails integrity validation. Names, ports, the start time and the status
cannot be proven from the file itself: the SHA-256 recorded when a capture is attached
to a survey is the tamper evidence for those. Values are sensor-reported;
summaries, symptoms and comparisons are calculated from them. A coincidence of
symptoms on several devices is not evidence of a cause.
"""
import base64
import binascii
import copy
import datetime as _dt
import json
import math
import os
import re
import uuid
from pathlib import Path

from .radar_protocols import MODELS, make_decoder

CAPTURE_FORMAT = 'veilbreaker.instrument.capture'
CAPTURE_VERSION = 1
MAX_CAPTURE_SECONDS = 1800
MAX_CAPTURE_BYTES = 32 * 1024 * 1024
MAX_DEVICES = 4
HEADER_RESERVE = 64 * 1024  # room for the instrument blocks, summaries and comparison
LISTING_READ = 64 * 1024
DROPOUT_S = 0.5
TRANSIENT_FRAMES = 3
COINCIDENCE_NOTE = ('Coincidence, not cause: these seconds had symptoms on two or more devices. Veilbreaker cannot '
                    'see 24 or 60 GHz radio, so it cannot identify a cause.')
_VALID = ('targets', 'presence', 'object')
PROVENANCE = 'Sensor-reported values; summaries, symptoms and comparisons are calculated from them.'
TIME_LIMIT_NOTE = 'Recording stopped at the time limit (30 minutes).'
SIZE_LIMIT_NOTE = 'Recording stopped at the size limit (32 MiB).'
JOURNAL_NOTE = 'Recording stopped because the recording journal could not be written.'
INTERRUPTED_NOTE = 'The recording was interrupted before it was stopped.'
_INCOMPLETE_NOTE = re.compile(r'The recording was interrupted; [0-9]+ incomplete journal line\(s\) were left out\.')
_CAPTURE_ID = re.compile(r'[0-9]{8}T[0-9]{6}Z-[0-9a-f]{6}')
_STAMP = re.compile(r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{6}Z')


def captures_folder(config):
    folder = Path(config.root) / 'instrument-captures'
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _utc(moment):
    return moment.astimezone(_dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%fZ')


def _dumps(value):
    # ASCII only: the length of the text is then exactly its size in bytes, and no
    # character in a name can split a journal line.
    return json.dumps(value, separators=(',', ':'), ensure_ascii=True)


def _reject_constant(token):
    raise ValueError(f'non-finite number {token}')


def _write_atomic(path, value):
    temporary = path.with_name(path.name + '.tmp')
    with temporary.open('w', encoding='utf-8') as stream:
        stream.write(_dumps(value))
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


def _instrument(entry):
    model = entry.get('model')
    if model not in MODELS:
        raise ValueError(f'Unknown instrument model: {model!r}')
    decoder = make_decoder(model)
    mounting = entry.get('mounting') if entry.get('mounting') in ('wall', 'ceiling') else 'wall'
    return {'name': str(entry.get('name') or ''), 'model': model, 'model_label': MODELS[model],
            'port': str(entry.get('port') or ''), 'baudrate': int(entry.get('baudrate') or decoder.default_baud),
            'mounting': mounting, 'mounting_source': 'operator-stated', 'decoder': decoder.id,
            'format_source': decoder.format_source}


def _device_name(index, instrument):
    return instrument.get('name') or f'Device {index + 1}'


class _Builder:
    """Decodes chunks per device as they arrive and assembles the final capture."""

    def __init__(self, capture_id, started_utc, devices):
        if not 1 <= len(devices) <= MAX_DEVICES:
            raise ValueError('A capture holds one to four devices.')
        self.capture_id = capture_id
        self.started_utc = started_utc
        self.instruments = [_instrument(entry) for entry in devices]
        self.decoders = [make_decoder(item['model']) for item in self.instruments]
        self.chunks = [[] for _ in devices]
        self.frames = [[] for _ in devices]
        self.size = HEADER_RESERVE
        self.last_t = 0.0
        self.notes = []

    @staticmethod
    def _entries(raw, events, t):
        return {'t': t, 'b64': base64.b64encode(raw).decode('ascii')}, [dict(event, t=t) for event in events]

    def estimate(self, raw, events, t):
        chunk, frames = self._entries(raw, events, t)
        return chunk, frames, len(_dumps(chunk)) + sum(len(_dumps(frame)) + 1 for frame in frames) + 2

    def add(self, index, t, raw, measure=True):
        events = self.decoders[index].feed(raw)
        if measure:
            chunk, frames, size = self.estimate(raw, events, t)
        else:
            (chunk, frames), size = self._entries(raw, events, t), 0
        self.chunks[index].append(chunk)
        self.frames[index].extend(frames)
        self.size += size
        self.last_t = max(self.last_t, t)
        return size

    def build(self, status):
        started = _dt.datetime.strptime(self.started_utc, '%Y-%m-%dT%H:%M:%S.%fZ').replace(tzinfo=_dt.timezone.utc)
        devices = []
        for index, instrument in enumerate(self.instruments):
            entry = {'instrument': instrument, 'chunks': self.chunks[index], 'frames': self.frames[index],
                     'stats': self.decoders[index].stats}
            entry['summary'] = summarize(entry)
            devices.append(entry)
        # Key order matters: everything up to 'listing' is a small header that the
        # captures list reads without loading the whole file.
        capture = {'format': CAPTURE_FORMAT, 'version': CAPTURE_VERSION, 'capture_id': self.capture_id,
                   'status': status, 'started_utc': self.started_utc,
                   'ended_utc': _utc(started + _dt.timedelta(seconds=self.last_t)),
                   'duration_s': round(self.last_t, 3), 'notes': list(self.notes),
                   'provenance': PROVENANCE,
                   'listing': {'models': [item['model_label'] for item in self.instruments],
                               'frames': sum(entry['summary']['frames'] for entry in devices)},
                   'devices': devices}
        if len(devices) >= 2:
            capture['comparison'] = compare(devices)
        return capture


class CaptureRecorder:
    def __init__(self, folder, devices, t0=None):
        now = _dt.datetime.now(_dt.timezone.utc)
        self.capture_id = now.strftime('%Y%m%dT%H%M%SZ') + '-' + uuid.uuid4().hex[:6]
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self._builder = _Builder(self.capture_id, _utc(now), devices)
        self._t0 = t0
        self._stopped = False
        self._limited = False
        self.journal_error = None
        self.partial_path = self.folder / (self.capture_id + '.partial.jsonl')
        self.final_path = self.folder / (self.capture_id + '.json')
        self._journal = self.partial_path.open('x', encoding='utf-8')
        header = {'format': CAPTURE_FORMAT + '.partial', 'version': CAPTURE_VERSION, 'capture_id': self.capture_id,
                  'started_utc': self._builder.started_utc, 'devices': devices}
        self._journal.write(_dumps(header) + '\n')
        self._journal.flush()

    @property
    def limit_reached(self):
        return self._limited

    @property
    def halted(self):
        return self._stopped or self._limited or self.journal_error is not None

    def add(self, index, t, raw):
        if self.halted or not raw:
            return not self.halted
        if self._t0 is None:
            self._t0 = t
        rel = round(t - self._t0, 6)
        if rel > MAX_CAPTURE_SECONDS:
            self._limited = True
            self._builder.notes.append(TIME_LIMIT_NOTE)
            return False
        # Size the chunk on a copy of the decoder so a refused chunk leaves no trace.
        _, _, size = self._builder.estimate(raw, copy.deepcopy(self._builder.decoders[index]).feed(raw), rel)
        if self._builder.size + size > MAX_CAPTURE_BYTES:
            self._limited = True
            self._builder.notes.append(SIZE_LIMIT_NOTE)
            return False
        self._builder.add(index, rel, raw)
        try:
            self._journal.write(_dumps({'d': index, 't': rel, 'b64': base64.b64encode(raw).decode('ascii')}) + '\n')
            self._journal.flush()
        except OSError as exc:  # disk full, data drive removed: keep what is in memory and stop
            self.journal_error = exc
            self._builder.notes.append(JOURNAL_NOTE)
            return False
        return True

    def stop(self):
        if self._stopped:
            return self.final_path
        self._stopped = True
        try:
            self._journal.close()
        except OSError:
            pass
        _write_atomic(self.final_path, self._builder.build('complete'))
        self.partial_path.unlink(missing_ok=True)
        return self.final_path


def _journal_header(line):
    header = json.loads(line)
    if (not isinstance(header, dict) or header.get('format') != CAPTURE_FORMAT + '.partial'
            or header.get('version') != CAPTURE_VERSION):
        raise ValueError('This is not a Veilbreaker capture journal.')
    if (not isinstance(header.get('capture_id'), str) or not _CAPTURE_ID.fullmatch(header['capture_id'])
            or not isinstance(header.get('started_utc'), str) or not _STAMP.fullmatch(header['started_utc'])
            or not isinstance(header.get('devices'), list)
            or not all(isinstance(entry, dict) for entry in header['devices'])):
        raise ValueError('The capture journal header is damaged.')
    return header


def _read_partial(path):
    lines = Path(path).read_text(encoding='utf-8', errors='replace').splitlines()
    if not lines:
        raise ValueError('The interrupted capture journal is empty.')
    header = _journal_header(lines[0])
    entries, bad = [], 0
    for line in lines[1:]:
        try:
            item = json.loads(line)
            entries.append((int(item['d']), float(item['t']), base64.b64decode(item['b64'], validate=True)))
        except (ValueError, KeyError, TypeError, binascii.Error):
            bad += 1
    return header, entries, bad


def finalize_partial(path):
    path = Path(path)
    header, entries, bad = _read_partial(path)
    builder = _Builder(header['capture_id'], header['started_utc'], header['devices'])
    for index, t, raw in entries:
        if 0 <= index < len(builder.instruments):
            builder.add(index, t, raw)
        else:
            bad += 1
    builder.notes.append(f'The recording was interrupted; {bad} incomplete journal line(s) were left out.' if bad
                         else INTERRUPTED_NOTE)
    final = path.with_name(header['capture_id'] + '.json')
    _write_atomic(final, builder.build('interrupted'))
    path.unlink()
    return final


def load_capture(path):
    path = Path(path)
    if path.stat().st_size > MAX_CAPTURE_BYTES:
        raise ValueError('Capture exceeds 32 MiB.')
    capture = load_capture_bytes(path.read_bytes())
    capture['path'] = str(path)
    return capture


def load_capture_bytes(raw):
    """Validate one capture from its exact bytes (re-decoding every chunk). Returns the capture without 'path'."""
    if len(raw) > MAX_CAPTURE_BYTES:
        raise ValueError('Capture exceeds 32 MiB.')
    try:
        capture = json.loads(raw.decode('utf-8'), parse_constant=_reject_constant)
    except (UnicodeDecodeError, ValueError, RecursionError):
        if raw.lstrip().startswith(b'{"format":"' + CAPTURE_FORMAT.encode() + b'.partial"'):
            raise ValueError('This is an interrupted recording journal. Finalize it in Investigate → Radar and instruments first.') from None
        raise ValueError('The capture is not valid JSON.') from None
    if isinstance(capture, dict) and capture.get('format') == CAPTURE_FORMAT + '.partial':
        raise ValueError('This is an interrupted recording journal. Finalize it in Investigate → Radar and instruments first.')
    if not isinstance(capture, dict) or capture.get('format') != CAPTURE_FORMAT:
        raise ValueError('This is not a Veilbreaker instrument capture.')
    if capture.get('version') != CAPTURE_VERSION:
        raise ValueError('Unsupported instrument capture version.')
    devices = capture.get('devices')
    if not isinstance(devices, list) or not 1 <= len(devices) <= MAX_DEVICES:
        raise ValueError('The capture must hold one to four devices.')
    failure = 'Capture failed integrity validation: the file differs from what its recorded bytes produce.'
    try:
        rebuilt = _rebuild(capture, devices)
    except (KeyError, TypeError, ValueError, AttributeError, OverflowError, binascii.Error):
        raise ValueError(failure) from None
    if rebuilt != capture:
        raise ValueError(failure)
    return capture


def _notes_match(status, notes):
    if not isinstance(notes, list) or not all(isinstance(note, str) for note in notes):
        return False
    if status == 'complete':
        return len(notes) <= 1 and all(note in (TIME_LIMIT_NOTE, SIZE_LIMIT_NOTE, JOURNAL_NOTE) for note in notes)
    if status == 'interrupted':
        return len(notes) == 1 and (notes[0] == INTERRUPTED_NOTE or bool(_INCOMPLETE_NOTE.fullmatch(notes[0])))
    return False


def _rebuild(capture, devices):
    """The capture exactly as Veilbreaker would write it from the same raw bytes and stated inputs."""
    capture_id, started, status = capture.get('capture_id'), capture.get('started_utc'), capture.get('status')
    if not isinstance(capture_id, str) or not _CAPTURE_ID.fullmatch(capture_id):
        raise ValueError('capture id')
    if not isinstance(started, str) or not _STAMP.fullmatch(started):
        raise ValueError('start time')
    if not _notes_match(status, capture.get('notes')):
        raise ValueError('notes')
    builder = _Builder(capture_id, started, [entry['instrument'] for entry in devices])
    for index, entry in enumerate(devices):
        for chunk in entry['chunks']:
            moment = chunk['t']
            if (not isinstance(chunk, dict) or set(chunk) != {'t', 'b64'} or isinstance(moment, bool)
                    or not isinstance(moment, (int, float)) or not math.isfinite(moment)):
                raise ValueError('chunk')
            builder.add(index, moment, base64.b64decode(chunk['b64'], validate=True), measure=False)
    builder.notes = list(capture['notes'])
    return builder.build(status)


def _partial_listing(path):
    with Path(path).open('rb') as stream:
        header = _journal_header(stream.readline(1024 * 1024).decode('utf-8'))
        size = stream.seek(0, os.SEEK_END)
        stream.seek(max(0, size - LISTING_READ))
        tail = stream.read().decode('utf-8', errors='replace').split('\n')
    duration = 0.0
    for line in reversed(tail):
        try:
            item = json.loads(line)
            moment = float(item['t'])
        except (ValueError, KeyError, TypeError):
            continue
        if 'd' in item and math.isfinite(moment):
            duration = moment
            break
    return {'path': path, 'capture_id': header['capture_id'], 'status': 'partial', 'started_utc': header['started_utc'],
            'models': [MODELS.get(d.get('model'), '?') for d in header['devices']],
            'duration_s': round(duration, 3), 'frames': None}


def _capture_listing(path):
    """Read only the small header of a capture. The full file is validated when it is opened or attached."""
    with Path(path).open('rb') as stream:
        head = stream.read(LISTING_READ)
    marker = head.find(b',"devices":')
    if marker < 0:
        value = json.loads(head.decode('utf-8'))  # a small file that is not a capture, or damage
        if isinstance(value, dict) and value.get('format') != CAPTURE_FORMAT:
            return None
        raise ValueError('not a capture header')
    header = json.loads(head[:marker].decode('utf-8') + '}', parse_constant=_reject_constant)
    if header.get('format') != CAPTURE_FORMAT:
        return None
    listing = header['listing']
    return {'path': path, 'capture_id': str(header['capture_id']), 'status': str(header['status']),
            'started_utc': str(header['started_utc']), 'models': [str(model) for model in listing['models']],
            'duration_s': float(header['duration_s']), 'frames': int(listing['frames'])}


def list_captures(folder):
    """Recorded captures for the list. Values come from file headers and are not validated here."""
    items = []
    for path in Path(folder).glob('*.partial.jsonl'):
        try:
            items.append(_partial_listing(path))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
    for path in Path(folder).glob('*.json'):
        try:
            item = _capture_listing(path)
        except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError):
            item = {'path': path, 'capture_id': path.stem, 'status': 'invalid', 'started_utc': '',
                    'models': [], 'duration_s': None, 'frames': None}
        if item is not None:
            items.append(item)
    return sorted(items, key=lambda item: item['started_utc'], reverse=True)


def _distance(target):
    z = target.get('z_m') or 0.0
    return math.sqrt(target['x_m'] ** 2 + target['y_m'] ** 2 + z ** 2)


def summarize(entry):
    """Calculated from sensor-reported frames for one device."""
    instrument, frames = entry['instrument'], entry['frames']
    valid = [frame for frame in frames if frame['kind'] in _VALID]
    times = [frame['t'] for frame in valid]
    span = times[-1] - times[0] if len(times) > 1 else 0.0
    gaps = [b - a for a, b in zip(times, times[1:]) if b - a > DROPOUT_S]
    summary = {'frames': len(valid), 'rejected': sum(1 for frame in frames if frame['kind'] == 'rejected'),
               'duration_s': round(max((frame['t'] for frame in frames), default=0.0), 3),
               'frames_per_s': round((len(times) - 1) / span, 3) if span > 0 else 0.0,
               'dropouts': {'count': len(gaps), 'longest_s': round(max(gaps, default=0.0), 3)}}
    if instrument['model'] == 'json_lines':
        fields = set()
        for frame in valid:
            fields.update(str(key) for key in frame['object'])
        summary.update(objects=len(valid), fields=sorted(fields)[:50])
        return summary
    targets = [frame['targets'] for frame in valid if frame['kind'] == 'targets']
    flat = [target for frame in targets for target in frame]
    distances = [_distance(target) for target in flat]
    summary.update(max_targets=max((len(frame) for frame in targets), default=0),
                   nearest_m=round(min(distances), 3) if distances else None,
                   farthest_m=round(max(distances), 3) if distances else None)
    if instrument['mounting'] == 'wall' and flat:
        angles = [math.degrees(math.atan2(target['x_m'], target['y_m'])) for target in flat]
        summary.update(angle_min_deg=round(min(angles), 3), angle_max_deg=round(max(angles), 3))
    if instrument['model'] == 'hlk_ld6004':
        presence = [frame for frame in valid if frame['kind'] == 'presence']
        totals = [0.0] * 4
        for before, after in zip(presence, presence[1:]):
            step = min(after['t'] - before['t'], DROPOUT_S)
            for zone, occupied in enumerate(before['zones']):
                if occupied:
                    totals[zone] += step
        summary['zone_presence_s'] = [round(value, 3) for value in totals]
    return summary


def symptoms(entry):
    """Seconds (integer bins on the capture clock) with interference-like symptoms for one device."""
    found = {}

    def mark(t, label):
        labels = found.setdefault(int(math.floor(t)), [])
        if label not in labels:
            labels.append(label)

    frames = entry['frames']
    for frame in frames:
        if frame['kind'] == 'rejected':
            mark(frame['t'], 'rejected')
    valid = [frame for frame in frames if frame['kind'] in _VALID]
    for before, after in zip(valid, valid[1:]):
        if after['t'] - before['t'] > DROPOUT_S:
            mark(before['t'], 'dropout')
    target_frames = [frame for frame in valid if frame['kind'] == 'targets']
    slots = {target['slot'] for frame in target_frames for target in frame['targets']}
    for slot in slots:
        present = [any(target['slot'] == slot for target in frame['targets']) for frame in target_frames]
        index = 0
        while index < len(present):
            if not present[index]:
                index += 1
                continue
            end = index
            while end + 1 < len(present) and present[end + 1]:
                end += 1
            if index > 0 and end + 1 < len(present) and end - index + 1 <= TRANSIENT_FRAMES:
                mark(target_frames[index]['t'], 'transient target')
            index = end + 1
    order = ('rejected', 'dropout', 'transient target')
    return {second: sorted(labels, key=order.index) for second, labels in sorted(found.items())}


def compare(devices):
    """Seconds where two or more devices showed symptoms together. Coincidence, not cause."""
    names = [_device_name(index, entry['instrument']) for index, entry in enumerate(devices)]
    seconds = [set(symptoms(entry)) for entry in devices]
    coincident = sorted(second for second in set().union(*seconds) if sum(second in s for s in seconds) >= 2)
    pairs = {}
    for a in range(len(devices)):
        for b in range(a + 1, len(devices)):
            pairs[f'{names[a]} + {names[b]}'] = len(seconds[a] & seconds[b])
    return {'coincident_count': len(coincident), 'coincident_seconds': coincident[:500], 'pairs': pairs,
            'note': COINCIDENCE_NOTE}
