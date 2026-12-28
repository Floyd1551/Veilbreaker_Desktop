"""Strict, read-only reader for Mobile project bundles.

A bundle is a ZIP the phone writes: ``manifest.json`` first, then each item's exact stored bytes in its
own existing format (Android capture, mobile survey, mobile walk). Reading writes nothing. Every entry is
read only up to the size the manifest declares, every hash is checked, and every item is validated by
the reader Desktop already uses for that format.
"""
import hashlib
import json
import math
import re
import uuid
import zipfile
import zlib
from pathlib import Path

from .android_capture import MAX_BYTES, require, utc, validate_capture
from .mobile_survey_import import parse_mobile_survey_bytes
from .mobile_walk_import import parse_walk_bytes

FORMAT = 'veilbreaker.mobile.project-bundle'
VERSION = 1
PROJECT_FORMAT = 'veilbreaker.mobile.project'
MANIFEST = 'manifest.json'
MAX_MANIFEST_BYTES = 4 * 1024 * 1024
MAX_ITEM_BYTES = MAX_BYTES
MAX_TOTAL_BYTES = 256 * 1024 * 1024
MAX_ITEMS = 1000
MAX_PROJECTS = 100
MAX_PROJECT_ITEMS = 200
MAX_PROJECT_BYTES = 1024 * 1024
# Room for the manifest and per-entry ZIP headers on top of the item bytes.
MAX_FILE_BYTES = MAX_TOTAL_BYTES + MAX_MANIFEST_BYTES + 4 * 1024 * 1024
ARCHIVE_ID = '00000000-0000-0000-0000-000000000001'
KINDS = ('capture', 'survey', 'walk')
NOT_A_BUNDLE = 'This file is not a Veilbreaker Mobile project bundle.'

_HEX = re.compile(r'[0-9a-f]{64}')
_CAPTURE_ID = re.compile(r'[A-Za-z0-9_-]{1,128}')
_SURVEY_ID = re.compile(r'[a-f0-9-]{36}')
_PROJECT_KEYS = {'format', 'schema_version', 'project_id', 'name', 'site_name', 'location', 'notes',
                 'created_utc', 'updated_utc', 'items'}
_PROJECT_ITEM_KEYS = {'kind', 'id', 'sha256_when_added', 'added_utc'}
_MANIFEST_ITEM_KEYS = {'kind', 'id', 'file', 'sha256', 'bytes', 'latest'}
_OPERATOR_KEYS = {'latitude', 'longitude', 'source', 'entered_utc'}
_CAPTURE_KEYS = {'latitude', 'longitude', 'source', 'capture_id', 'fix_utc', 'mock'}


def _unique(pairs):
    value = {}
    for key, item in pairs:
        require(key not in value, 'Duplicate JSON key in the bundle')
        value[key] = item
    return value


def _reject_constant(value):
    raise ValueError('Nonfinite number in the bundle')


def _strict_json(raw, what):
    try:
        return json.loads(raw.decode('utf-8'), object_pairs_hook=_unique, parse_constant=_reject_constant)
    except (UnicodeError, RecursionError) as exc:
        raise ValueError(f'{what} is not valid JSON') from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f'{what} is not valid JSON') from exc


def _utf16_length(text):
    return len(text.encode('utf-16-le')) // 2


def _control(character):
    code = ord(character)
    return code < 32 or 127 <= code <= 159


def _is_int(value):
    return type(value) is int


def _uuid(value):
    try:
        return isinstance(value, str) and str(uuid.UUID(value)) == value
    except (ValueError, AttributeError):
        return False


def valid_id(kind, value):
    """Each kind keeps the id rule the phone uses for it."""
    if not isinstance(value, str):
        return False
    if kind == 'capture':
        return _CAPTURE_ID.fullmatch(value) is not None
    if kind == 'survey':
        return _SURVEY_ID.fullmatch(value) is not None
    return kind == 'walk' and _uuid(value)


def _timestamp(value, message='Invalid timestamp in a project record'):
    require(isinstance(value, str) and 1 <= len(value) <= 64 and value.endswith('Z'), message)
    try:
        utc(value)
    except ValueError as exc:
        raise ValueError(message) from exc


def _label(value, message):
    require(isinstance(value, str) and value == value.strip() and 1 <= _utf16_length(value) <= 80
            and not any(_control(c) for c in value), message)


def _coordinate(value, limit, what):
    require(type(value) in (int, float) and math.isfinite(value) and -limit <= value <= limit,
            f'{what} must be between -{limit:g} and {limit:g}')


def _location(location):
    require(isinstance(location, dict), 'Invalid project location')
    _coordinate(location.get('latitude'), 90, 'Latitude')
    _coordinate(location.get('longitude'), 180, 'Longitude')
    source = location.get('source')
    if source == 'operator':
        require(set(location) == _OPERATOR_KEYS, 'Invalid project location')
        _timestamp(location['entered_utc'])
    elif source == 'capture':
        require(set(location) == _CAPTURE_KEYS and valid_id('capture', location['capture_id']), 'Invalid project location')
        if location['fix_utc'] is not None:
            _timestamp(location['fix_utc'])
        require(location['mock'] is None or type(location['mock']) is bool, 'Invalid project location')
    else:
        raise ValueError('Invalid project location source')


def validate_project(record):
    """Checks a Mobile project record against the rules the phone applies; returns it unchanged."""
    try:
        require(isinstance(record, dict) and record.get('format') == PROJECT_FORMAT and _is_int(record.get('schema_version'))
                and record['schema_version'] == 1, 'Unsupported project record')
        require(set(record) == _PROJECT_KEYS, 'Invalid project record fields')
        require(_uuid(record.get('project_id')), 'Invalid project ID')
        _label(record.get('name'), 'Invalid project name')
        if record.get('site_name') is not None:
            _label(record['site_name'], 'Invalid site name')
        if record.get('location') is not None:
            _location(record['location'])
        notes = record.get('notes')
        require(isinstance(notes, str) and _utf16_length(notes) <= 2000
                and not any(_control(c) and c != '\n' for c in notes), 'Invalid project notes')
        _timestamp(record.get('created_utc'))
        _timestamp(record.get('updated_utc'))
        items = record.get('items')
        require(isinstance(items, list), 'Invalid project items')
        require(len(items) <= MAX_PROJECT_ITEMS, f'A project holds up to {MAX_PROJECT_ITEMS} items')
        seen = set()
        for item in items:
            require(isinstance(item, dict) and set(item) == _PROJECT_ITEM_KEYS and item['kind'] in KINDS
                    and valid_id(item['kind'], item['id']) and isinstance(item['sha256_when_added'], str)
                    and _HEX.fullmatch(item['sha256_when_added']) is not None, 'Invalid project item')
            _timestamp(item['added_utc'])
            key = (item['kind'], item['id'])
            require(key not in seen, 'Duplicate item in project')
            seen.add(key)
        size = len(json.dumps(record, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode('utf-8'))
        require(size <= MAX_PROJECT_BYTES, 'Project record exceeds 1 MiB')
    except (TypeError, KeyError, AttributeError, RecursionError) as exc:
        raise ValueError('Invalid project record') from exc
    return record


def _file_name(kind, item_id):
    return f'items/{kind}-{item_id}.json'


def _manifest_items(manifest):
    items = manifest.get('items')
    require(isinstance(items, list), 'The bundle has no item list')
    require(len(items) <= MAX_ITEMS, f'A bundle holds up to {MAX_ITEMS} items')
    seen, latest, total = set(), 0, 0
    for item in items:
        require(isinstance(item, dict) and set(item) == _MANIFEST_ITEM_KEYS, 'Invalid item in the bundle')
        kind, item_id = item['kind'], item['id']
        require(kind in KINDS and valid_id(kind, item_id), f'Invalid {kind} ID in the bundle')
        require(not (kind == 'survey' and item_id == ARCHIVE_ID), 'The capture archive is not a survey item')
        require(item['file'] == _file_name(kind, item_id) and isinstance(item['sha256'], str)
                and _HEX.fullmatch(item['sha256']) is not None and _is_int(item['bytes'])
                and type(item['latest']) is bool, 'Invalid item in the bundle')
        require(not item['latest'] or kind == 'capture', 'Only a capture can be the latest capture')
        require((kind, item_id) not in seen, f'The bundle lists the same {kind} twice')
        seen.add((kind, item_id))
        require(0 <= item['bytes'] <= MAX_ITEM_BYTES, 'A bundle item exceeds 16 MiB')
        latest += item['latest']
        total += item['bytes']
    require(latest <= 1, 'A bundle has at most one latest capture')
    require(total <= MAX_TOTAL_BYTES, 'The bundle holds more than 256 MiB of items')
    return items


def _check_manifest(manifest):
    require(isinstance(manifest, dict) and manifest.get('format') == FORMAT, NOT_A_BUNDLE)
    version = manifest.get('format_version')
    require(_is_int(version), 'The bundle format version is missing')
    require(version == VERSION, f'Unsupported mobile project bundle version {version}; nothing was imported.')
    app_version = manifest.get('app_version')
    require(isinstance(app_version, str) and 1 <= len(app_version) <= 64 and not any(_control(c) for c in app_version),
            'Invalid app version in the bundle')
    _timestamp(manifest.get('created_utc'), 'Invalid bundle time')
    scope = manifest.get('scope')
    require(scope in ('project', 'everything'), 'Invalid bundle scope')
    projects = manifest.get('projects')
    require(isinstance(projects, list), 'The bundle has no project list')
    require(len(projects) <= MAX_PROJECTS, f'A bundle holds up to {MAX_PROJECTS} projects')
    require(scope != 'project' or len(projects) == 1, 'A project bundle holds exactly one project')
    for project in projects:
        validate_project(project)
    require(len({project['project_id'] for project in projects}) == len(projects), 'The bundle lists the same project twice')
    return projects, _manifest_items(manifest)


def _read_bounded(archive, info, limit):
    """Reads at most limit + 1 bytes, so an entry longer than declared is caught without inflating it."""
    chunks, count = [], 0
    with archive.open(info) as stream:
        while count <= limit:
            chunk = stream.read(min(65536, limit + 1 - count))
            if not chunk:
                break
            chunks.append(chunk)
            count += len(chunk)
    return b''.join(chunks)


def _item_id(kind, raw):
    if kind == 'capture':
        capture = _strict_json(raw, 'A capture in the bundle')
        validate_capture(capture)
        return capture.get('capture_id')
    if kind == 'survey':
        return parse_mobile_survey_bytes(raw)['survey'].get('survey_id')
    return parse_walk_bytes(raw)['walk'].get('session_id')


def _sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def read_bundle(path):
    """Reads and verifies a bundle. Returns sha256 (of the ZIP), manifest, projects and items with their bytes."""
    path = Path(path)
    require(path.is_file(), 'The bundle file could not be found')
    require(path.stat().st_size <= MAX_FILE_BYTES, 'The bundle file is larger than any valid bundle')
    file_sha = _sha256_file(path)
    try:
        with zipfile.ZipFile(path) as archive:
            infos = archive.infolist()
            require(infos and infos[0].filename == MANIFEST, NOT_A_BUNDLE)
            require(len(infos) <= MAX_ITEMS + 1, f'A bundle holds up to {MAX_ITEMS} items')
            require(infos[0].file_size <= MAX_MANIFEST_BYTES, 'The bundle manifest exceeds 4 MiB')
            manifest_raw = _read_bounded(archive, infos[0], MAX_MANIFEST_BYTES)
            require(len(manifest_raw) <= MAX_MANIFEST_BYTES, 'The bundle manifest exceeds 4 MiB')
            manifest = _strict_json(manifest_raw, 'The bundle manifest')
            projects, declared = _check_manifest(manifest)
            by_name = {item['file']: item for item in declared}
            found = {}
            for info in infos[1:]:
                name = info.filename
                require(name != MANIFEST, 'The bundle contains manifest.json twice')
                expected = by_name.get(name)
                require(expected is not None and not info.is_dir(), f'The bundle contains an unexpected file: {name}.')
                require(name not in found, f'The bundle contains {name} twice.')
                require(not info.flag_bits & 0x1 and info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED),
                        f'{name} is stored in a way this reader does not accept')
                size = expected['bytes']
                require(info.file_size == size, f'{name} is not the size the bundle declares.')
                raw = _read_bounded(archive, info, size)
                require(len(raw) == size, f'{name} is not the size the bundle declares.')
                require(hashlib.sha256(raw).hexdigest() == expected['sha256'], f'{name} does not match its fingerprint.')
                try:
                    own_id = _item_id(expected['kind'], raw)
                except ValueError as exc:
                    raise ValueError(f'The {expected["kind"]} {expected["id"]} in the bundle is not valid: {exc}') from exc
                require(own_id == expected['id'], f'The {expected["kind"]} {expected["id"]} does not match its own id.')
                found[name] = raw
            missing = next((item['file'] for item in declared if item['file'] not in found), None)
            require(missing is None, f'The bundle is missing {missing}.')
    except (zipfile.BadZipFile, zlib.error, EOFError, RuntimeError, NotImplementedError) as exc:
        raise ValueError(NOT_A_BUNDLE) from exc
    items = [{'kind': item['kind'], 'id': item['id'], 'file': item['file'], 'sha256': item['sha256'],
              'bytes': item['bytes'], 'latest': item['latest'], 'raw_bytes': found[item['file']]} for item in declared]
    return {'sha256': file_sha, 'manifest': manifest, 'projects': projects, 'items': items}
