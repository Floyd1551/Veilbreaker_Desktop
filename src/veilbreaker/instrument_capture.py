"""Instrument captures: journal while recording, finalize to one self-contained JSON file.

A capture keeps every device's raw bytes (base64, with times on one shared clock) and
the frames decoded from them. Loading re-decodes the raw bytes and recomputes the
summaries; any difference fails integrity validation. Values are sensor-reported;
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
import uuid
from pathlib import Path

from .radar_protocols import MODELS, make_decoder

CAPTURE_FORMAT = 'veilbreaker.instrument.capture'
CAPTURE_VERSION = 1
MAX_CAPTURE_SECONDS = 1800
MAX_CAPTURE_BYTES = 32 * 1024 * 1024
MAX_DEVICES = 4
DROPOUT_S = 0.5
TRANSIENT_FRAMES = 3
COINCIDENCE_NOTE = ('Coincidence, not cause: these seconds had symptoms on two or more devices. Veilbreaker cannot '
                    'see 24 or 60 GHz radio, so it cannot identify a cause.')
_VALID = ('targets', 'presence', 'object')


def captures_folder(config):
    folder = Path(config.root) / 'instrument-captures'
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _utc(moment):
    return moment.astimezone(_dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%fZ')


def _dumps(value):
    return json.dumps(value, separators=(',', ':'), ensure_ascii=False)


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
        self.size = 1024
        self.last_t = 0.0
        self.notes = []

    def estimate(self, raw, events, t):
        chunk = {'t': t, 'b64': base64.b64encode(raw).decode('ascii')}
        frames = [dict(event, t=t) for event in events]
        return chunk, frames, len(_dumps(chunk)) + sum(len(_dumps(frame)) + 1 for frame in frames) + 2

    def add(self, index, t, raw):
        events = self.decoders[index].feed(raw)
        chunk, frames, size = self.estimate(raw, events, t)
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
        capture = {'format': CAPTURE_FORMAT, 'version': CAPTURE_VERSION, 'capture_id': self.capture_id,
                   'status': status, 'started_utc': self.started_utc,
                   'ended_utc': _utc(started + _dt.timedelta(seconds=self.last_t)),
                   'duration_s': round(self.last_t, 3), 'notes': list(self.notes),
                   'provenance': 'Sensor-reported values; summaries, symptoms and comparisons are calculated from them.',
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

    def add(self, index, t, raw):
        if self._stopped or self._limited or not raw:
            return not (self._stopped or self._limited)
        if self._t0 is None:
            self._t0 = t
        rel = round(t - self._t0, 6)
        if rel > MAX_CAPTURE_SECONDS:
            self._limited = True
            self._builder.notes.append('Recording stopped at the time limit (30 minutes).')
            return False
        # Size the chunk on a copy of the decoder so a refused chunk leaves no trace.
        _, _, size = self._builder.estimate(raw, copy.deepcopy(self._builder.decoders[index]).feed(raw), rel)
        if self._builder.size + size > MAX_CAPTURE_BYTES:
            self._limited = True
            self._builder.notes.append('Recording stopped at the size limit (32 MiB).')
            return False
        self._builder.add(index, rel, raw)
        self._journal.write(_dumps({'d': index, 't': rel, 'b64': base64.b64encode(raw).decode('ascii')}) + '\n')
        self._journal.flush()
        return True

    def stop(self):
        if self._stopped:
            return self.final_path
        self._stopped = True
        self._journal.close()
        _write_atomic(self.final_path, self._builder.build('complete'))
        self.partial_path.unlink(missing_ok=True)
        return self.final_path


def _read_partial(path):
    lines = Path(path).read_text(encoding='utf-8', errors='replace').splitlines()
    if not lines:
        raise ValueError('The interrupted capture journal is empty.')
    header = json.loads(lines[0])
    if header.get('format') != CAPTURE_FORMAT + '.partial' or header.get('version') != CAPTURE_VERSION:
        raise ValueError('This is not a Veilbreaker capture journal.')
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
                         else 'The recording was interrupted before it was stopped.')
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
        capture = json.loads(raw.decode('utf-8'))
    except (UnicodeDecodeError, ValueError):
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
    failure = 'Capture failed integrity validation: decoded frames differ from the recorded bytes.'
    try:
        for entry in devices:
            instrument = entry['instrument']
            decoder = make_decoder(instrument['model'])
            if instrument.get('decoder') != decoder.id:
                raise ValueError(failure)
            frames = []
            for chunk in entry['chunks']:
                raw = base64.b64decode(chunk['b64'], validate=True)
                frames.extend(dict(event, t=chunk['t']) for event in decoder.feed(raw))
            if frames != entry['frames'] or decoder.stats != entry['stats'] or summarize(entry) != entry['summary']:
                raise ValueError(failure)
        if len(devices) >= 2 and capture.get('comparison') != compare(devices):
            raise ValueError(failure)
    except (KeyError, TypeError, binascii.Error):
        raise ValueError(failure) from None
    if capture.get('status') not in ('complete', 'interrupted'):
        raise ValueError(failure)
    return capture


def list_captures(folder):
    items = []
    for path in Path(folder).glob('*.partial.jsonl'):
        try:
            header, entries, _ = _read_partial(path)
            items.append({'path': path, 'capture_id': header['capture_id'], 'status': 'partial',
                          'started_utc': header['started_utc'],
                          'models': [MODELS.get(d.get('model'), '?') for d in header['devices']],
                          'duration_s': round(max((t for _, t, _ in entries), default=0.0), 3), 'frames': None})
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
    for path in Path(folder).glob('*.json'):
        try:
            capture = json.loads(path.read_text(encoding='utf-8'))
            if capture.get('format') != CAPTURE_FORMAT:
                continue
            items.append({'path': path, 'capture_id': capture['capture_id'], 'status': capture['status'],
                          'started_utc': capture['started_utc'],
                          'models': [d['instrument']['model_label'] for d in capture['devices']],
                          'duration_s': capture.get('duration_s'),
                          'frames': sum(d['summary']['frames'] for d in capture['devices'])})
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            items.append({'path': path, 'capture_id': path.stem, 'status': 'invalid', 'started_utc': '',
                          'models': [], 'duration_s': None, 'frames': None})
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
