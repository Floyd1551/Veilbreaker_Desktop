"""Attach immutable walk sources independently of Desktop diagnostic captures."""
import os
import re
from pathlib import Path
from .android_capture import utc
from .core import utcnow_iso
from .mobile_survey_library import _link_or_reparse
from .mobile_walk_import import load_walk
from .recovery import atomic_json
from .survey import _editable_session, _session_path, read_session, session_lock

_HASH = re.compile(r'[0-9a-f]{64}\Z')
MAX_TOTAL_WALK_BYTES = 64 * 1024 * 1024


def _folder(config, path, create=False):
    path = _session_path(config, path)
    parent = path.parent / 'walk-evidence'
    folder = parent / path.stem
    for item in (parent, folder):
        if _link_or_reparse(item) or (item.exists() and not item.is_dir()):
            raise ValueError('Walk evidence storage is unsafe.')
        if create: item.mkdir(exist_ok=True)
    return folder


def _preflight_size(config, path, records, additional=0):
    """Bound combined raw source bytes before parsing any attached files."""
    folder = _folder(config, path)
    seen = set(); total = additional
    for record in records:
        digest = record.get('sha256') if isinstance(record, dict) else None
        if not isinstance(digest, str) or not _HASH.fullmatch(digest) or digest in seen: continue
        seen.add(digest)
        target = folder / (digest + '.json')
        if not _link_or_reparse(target) and target.is_file(): total += target.stat().st_size
        if total > MAX_TOTAL_WALK_BYTES: raise ValueError('Walk evidence storage limit exceeded (64 MiB).')
    if total > MAX_TOTAL_WALK_BYTES: raise ValueError('Walk evidence storage limit exceeded (64 MiB).')
    return total


def read_attached_walks(config, path, session):
    records = session.get('walk_sources', [])
    if not isinstance(records, list) or len(records) > 20: raise ValueError('Invalid walk evidence records.')
    _preflight_size(config, path, records)
    folder = _folder(config, path)
    result, digests, ids, total = [], set(), set(), 0
    for record in records:
        if not isinstance(record, dict): raise ValueError('Invalid walk evidence record.')
        digest = record.get('sha256')
        if not isinstance(digest, str) or not _HASH.fullmatch(digest) or digest in digests:
            raise ValueError('Invalid or duplicate walk evidence identifier.')
        digests.add(digest)
        target = folder / (digest + '.json')
        if _link_or_reparse(target) or not target.is_file(): raise ValueError('Walk evidence is missing or unsafe.')
        loaded = load_walk(target); walk = loaded['walk']
        total += len(loaded['raw_bytes'])
        if total > MAX_TOTAL_WALK_BYTES: raise ValueError('Walk evidence storage limit exceeded (64 MiB).')
        if loaded['sha256'] != digest: raise ValueError('Walk evidence failed integrity validation.')
        if walk['session_id'] in ids: raise ValueError('Duplicate walk session attached.')
        ids.add(walk['session_id'])
        if (record.get('session_id') != walk['session_id'] or type(record.get('sample_count')) is not int
                or record.get('sample_count') != len(walk['samples']) or record.get('status') != walk['status']):
            raise ValueError('Walk evidence metadata does not match its source.')
        utc(record.get('attached_utc'))
        result.append(dict(loaded, path=str(target)))
    return result


def read_attached_walks_for_map(config, path, session):
    records = session.get('walk_sources', [])
    if not isinstance(records, list) or len(records) > 20:
        return [], ['Walk evidence list is invalid; locations are unavailable.']
    try: _preflight_size(config, path, records)
    except (OSError, ValueError):
        return [], ['Walk evidence storage limit exceeded or source unavailable; locations omitted.']
    # Duplicate records must not become duplicate map evidence.
    counts = {}; id_counts = {}
    for record in records:
        digest = record.get('sha256') if isinstance(record, dict) else None
        source_id = record.get('session_id') if isinstance(record, dict) else None
        if isinstance(digest, str): counts[digest] = counts.get(digest, 0) + 1
        if isinstance(source_id, str): id_counts[source_id] = id_counts.get(source_id, 0) + 1
    result, warnings, total = [], [], 0
    for record in records:
        digest = record.get('sha256') if isinstance(record, dict) else None
        source_id = record.get('session_id') if isinstance(record, dict) else None
        if not isinstance(digest, str) or not _HASH.fullmatch(digest) or counts.get(digest) != 1 or not isinstance(source_id, str) or id_counts.get(source_id) != 1:
            warnings.append('Invalid or duplicate walk evidence is omitted; originals were preserved.')
            continue
        try:
            entries = read_attached_walks(config, path, {'walk_sources': [record]})
            total += sum(len(entry['raw_bytes']) for entry in entries)
            if total > MAX_TOTAL_WALK_BYTES:
                return [], ['Walk evidence storage limit exceeded; locations omitted.']
            result.extend(entries)
        except (OSError, ValueError, TypeError, KeyError):
            warnings.append('Walk evidence ' + digest[:12] + ' is unavailable or failed integrity validation; locations omitted.')
    return result, warnings


def attach_walk(config, path, source):
    loaded = load_walk(source)
    walk = loaded['walk']
    if walk['status'] == 'recording':
        raise ValueError('Please finalize the interrupted checkpoint in Veilbreaker Mobile before attaching it.')
    if not walk['samples']: raise ValueError('The walk session has no samples to attach.')
    path = _session_path(config, path)
    with session_lock(path):
        session = _editable_session(config, path)
        if session['lifecycle'] == 'completed': raise ValueError('Reopen the survey before adding walk evidence.')
        records = session.get('walk_sources', [])
        if not isinstance(records, list) or len(records) > 20: raise ValueError('Invalid walk evidence records.')
        _preflight_size(config, path, records, len(loaded['raw_bytes']))
        existing = read_attached_walks(config, path, session)
        if any(item['walk']['session_id'] == walk['session_id'] for item in existing):
            raise ValueError('This walk session is already attached to the survey.')
        if len(existing) >= 20: raise ValueError('A survey can contain at most 20 walk sessions.')
        folder = _folder(config, path, create=True)
        target = folder / (loaded['sha256'] + '.json')
        created = False
        try:
            if target.exists() or _link_or_reparse(target):
                if _link_or_reparse(target) or not target.is_file() or load_walk(target)['raw_bytes'] != loaded['raw_bytes']:
                    raise ValueError('Existing walk evidence copy does not match; data was preserved.')
            else:
                with target.open('xb') as output:
                    created = True; output.write(loaded['raw_bytes']); output.flush(); os.fsync(output.fileno())
            session.setdefault('walk_sources', []).append(dict(sha256=loaded['sha256'], session_id=walk['session_id'],
                sample_count=len(walk['samples']), status=walk['status'], attached_utc=utcnow_iso()))
            atomic_json(path, session)
        except BaseException:
            if created: target.unlink(missing_ok=True)
            raise
    return read_session(config, path)
