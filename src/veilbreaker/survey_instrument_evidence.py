"""Attach immutable instrument captures (radar and serial instruments) to a survey.

The stored copy is the capture's exact bytes, named by SHA-256. Every read re-validates the
capture by re-decoding its raw chunks, and checks the bytes against the recorded hash.
"""
import hashlib
import os
import re
from pathlib import Path

from .android_capture import utc
from .core import utcnow_iso
from .instrument_capture import MAX_CAPTURE_BYTES, load_capture_bytes
from .mobile_survey_library import _link_or_reparse
from .recovery import atomic_json
from .survey import _editable_session, _session_path, read_session, session_lock

_HASH = re.compile(r'[0-9a-f]{64}\Z')
MAX_CAPTURES = 20
MAX_TOTAL_CAPTURE_BYTES = 64 * 1024 * 1024
LIMIT_MESSAGE = 'Instrument evidence storage limit exceeded (64 MiB).'


def _folder(config, path, create=False):
    path = _session_path(config, path)
    parent = path.parent / 'instrument-evidence'
    folder = parent / path.stem
    for item in (parent, folder):
        if _link_or_reparse(item) or (item.exists() and not item.is_dir()):
            raise ValueError('Instrument evidence storage is unsafe.')
        if create:
            item.mkdir(exist_ok=True)
    return folder


def _records(session):
    records = session.get('instrument_sources', [])
    if not isinstance(records, list) or len(records) > MAX_CAPTURES:
        raise ValueError('Invalid instrument evidence records.')
    return records


def _preflight_size(config, path, records, additional=0):
    """Bound combined stored bytes before parsing any attached capture."""
    folder = _folder(config, path)
    seen, total = set(), additional
    for record in records:
        digest = record.get('sha256') if isinstance(record, dict) else None
        if not isinstance(digest, str) or not _HASH.fullmatch(digest) or digest in seen:
            continue
        seen.add(digest)
        target = folder / (digest + '.json')
        if not _link_or_reparse(target) and target.is_file():
            total += target.stat().st_size
        if total > MAX_TOTAL_CAPTURE_BYTES:
            raise ValueError(LIMIT_MESSAGE)
    if total > MAX_TOTAL_CAPTURE_BYTES:
        raise ValueError(LIMIT_MESSAGE)
    return total


def _record_for(capture, digest, run_id):
    return dict(sha256=digest, capture_id=capture['capture_id'],
                models=[entry['instrument']['model_label'] for entry in capture['devices']],
                status=capture['status'], frame_count=sum(entry['summary']['frames'] for entry in capture['devices']),
                run_id=run_id, attached_utc=utcnow_iso())


def read_attached_captures(config, path, session):
    records = _records(session)
    _preflight_size(config, path, records)
    folder = _folder(config, path)
    run_ids = {step.get('run_id') for step in session.get('steps', [])}
    result, digests, ids, total = [], set(), set(), 0
    for record in records:
        if not isinstance(record, dict):
            raise ValueError('Invalid instrument evidence record.')
        digest = record.get('sha256')
        if not isinstance(digest, str) or not _HASH.fullmatch(digest) or digest in digests:
            raise ValueError('Invalid or duplicate instrument evidence identifier.')
        digests.add(digest)
        target = folder / (digest + '.json')
        if _link_or_reparse(target) or not target.is_file():
            raise ValueError('Instrument evidence is missing or unsafe.')
        raw = target.read_bytes()
        total += len(raw)
        if total > MAX_TOTAL_CAPTURE_BYTES:
            raise ValueError(LIMIT_MESSAGE)
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError('Instrument evidence failed integrity validation (SHA-256 mismatch).')
        capture = load_capture_bytes(raw)
        if capture['capture_id'] in ids:
            raise ValueError('Duplicate instrument capture attached.')
        ids.add(capture['capture_id'])
        expected = _record_for(capture, digest, record.get('run_id'))
        if any(record.get(key) != expected[key] for key in ('capture_id', 'models', 'status', 'frame_count')):
            raise ValueError('Instrument evidence metadata does not match its source.')
        if record.get('run_id') is not None and record.get('run_id') not in run_ids:
            raise ValueError('Instrument evidence refers to a point that is not in this survey.')
        utc(record.get('attached_utc'))
        result.append({'record': record, 'capture': capture, 'raw_bytes': raw, 'sha256': digest, 'path': str(target)})
    return result


def attach_capture(config, path, source, run_id=None):
    source = Path(source)
    if source.stat().st_size > MAX_CAPTURE_BYTES:
        raise ValueError('Capture exceeds 32 MiB.')
    raw = source.read_bytes()
    capture = load_capture_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    path = _session_path(config, path)
    with session_lock(path):
        session = _editable_session(config, path)
        if session['lifecycle'] == 'completed':
            raise ValueError('Reopen the survey before adding instrument evidence.')
        if run_id is not None and (not isinstance(run_id, str) or run_id not in {step['run_id'] for step in session['steps']}):
            raise ValueError('Choose a point from this survey.')
        records = _records(session)
        existing = read_attached_captures(config, path, session)
        if any(item['capture']['capture_id'] == capture['capture_id'] or item['sha256'] == digest for item in existing):
            raise ValueError('This instrument capture is already attached to the survey.')
        if len(existing) >= MAX_CAPTURES:
            raise ValueError(f'A survey can contain at most {MAX_CAPTURES} instrument captures.')
        _preflight_size(config, path, records, len(raw))
        folder = _folder(config, path, create=True)
        target = folder / (digest + '.json')
        created = False
        try:
            if target.exists() or _link_or_reparse(target):
                if _link_or_reparse(target) or not target.is_file() or target.read_bytes() != raw:
                    raise ValueError('Existing instrument evidence copy does not match; data was preserved.')
            else:
                with target.open('xb') as output:
                    created = True
                    output.write(raw)
                    output.flush()
                    os.fsync(output.fileno())
            session.setdefault('instrument_sources', []).append(_record_for(capture, digest, run_id))
            atomic_json(path, session)
        except BaseException:
            if created:
                target.unlink(missing_ok=True)
            raise
    return read_session(config, path)
