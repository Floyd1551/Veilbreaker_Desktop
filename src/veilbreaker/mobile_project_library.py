"""Exact, source-preserving copies of Mobile project bundles. Nothing here runs a diagnostic or analysis.

Layout under ``<workspace>/mobile-projects``:

- ``items/<sha256>.json``: each capture, survey or walk exactly as the phone stored it, written once.
- ``projects/<project_id>/<record_sha256>.json``: each version of a project record that arrived; the one
  with the newest ``updated_utc`` is shown, older ones are kept.
- ``imports/<bundle_sha256>.json``: which item copies and records each bundle delivered, so the library can
  show, for every item, the copy from the most recently imported bundle that held it.

Surveys are also offered to the mobile survey library, so they open where Desktop already reviews them.
"""
import hashlib
import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .android_capture import MAX_BYTES, require, utc, validate_capture
from .mobile_project_bundle import _HEX, KINDS, _strict_json, read_bundle, valid_id, validate_project
from .mobile_survey_import import parse_mobile_survey_bytes
from .mobile_survey_library import _link_or_reparse, import_mobile_survey_bytes
from .mobile_walk_import import parse_walk_bytes
from .survey import session_lock

MAX_ITEM_FILES = 1000
MAX_STORED_BYTES = 512 * 1024 * 1024
MAX_PROJECT_RECORDS = 500
MAX_IMPORTS = 1000
MAX_RECORD_BYTES = 1024 * 1024
MAX_LOG_BYTES = 1024 * 1024
IMPORT_FORMAT = 'veilbreaker.desktop.mobile-project-import'
NOT_IN_BUNDLE = 'Not in this bundle'
DAMAGED = 'The stored copy is missing or damaged; it was preserved.'
_SURVEY_FULL = ('Mobile survey library is full, including copies in Trash.', 'Mobile survey library storage limit reached.')


def _root(config, create=False):
    root = Path(config.root) / 'mobile-projects'
    if create:
        root.mkdir(parents=True, exist_ok=True)
    if _link_or_reparse(root) or (root.exists() and not root.is_dir()):
        raise ValueError('Mobile projects storage is not a safe directory.')
    return root


def _folder(path, create=False):
    if create and not path.exists() and not _link_or_reparse(path):
        path.mkdir()
    if _link_or_reparse(path) or (path.exists() and not path.is_dir()):
        raise ValueError('Mobile projects storage is not a safe directory.')
    return path


def _safe_file(path):
    return not _link_or_reparse(path) and path.is_file()


def _read_limited(path, limit):
    with path.open('rb') as stream:
        raw = stream.read(limit + 1)
    require(len(raw) <= limit, 'A stored file is larger than allowed; it was preserved.')
    return raw


def _write_new(path, raw):
    """Creates the file or fails; never replaces anything."""
    created = False
    try:
        with path.open('xb') as stream:
            created = True
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        if created:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
        raise


def _record_bytes(record):
    return json.dumps(record, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode('utf-8')


def _when(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00'))


def _entries(folder, suffix='.json'):
    """Names in a library folder that look like ours; anything linked is refused."""
    if not folder.exists():
        return []
    found = []
    for path in folder.iterdir():
        if _link_or_reparse(path):
            raise ValueError('Mobile projects storage contains a link; nothing was changed.')
        if path.name.endswith(suffix) and _HEX.fullmatch(path.name[:-len(suffix)]):
            found.append(path)
    return found


def _existing_item(path, digest):
    require(_safe_file(path), 'A stored item copy is unsafe; it was preserved and nothing was imported.')
    raw = _read_limited(path, MAX_BYTES)
    require(hashlib.sha256(raw).hexdigest() == digest,
            'A stored item copy has changed; it was preserved and nothing was imported.')


def _existing_record(path, digest):
    require(_safe_file(path), 'A stored project record is unsafe; it was preserved and nothing was imported.')
    raw = _read_limited(path, MAX_RECORD_BYTES)
    require(hashlib.sha256(raw).hexdigest() == digest,
            'A stored project record has changed; it was preserved and nothing was imported.')


def import_bundle(config, path, expected_sha256):
    """Copies a verified bundle into the library. Existing copies are never replaced."""
    require(isinstance(expected_sha256, str) and _HEX.fullmatch(expected_sha256) is not None, 'Invalid bundle fingerprint.')
    bundle = read_bundle(path)
    require(bundle['sha256'] == expected_sha256, 'The bundle has changed since it was opened; open it again before importing.')
    root = _root(config, create=True)
    require(not _link_or_reparse(root / 'library.lock'), 'Mobile projects library lock is unsafe.')
    with session_lock(root / 'library.json'):
        return _import_locked(config, root, bundle)


def _import_locked(config, root, bundle):
    items_dir = _folder(root / 'items', create=True)
    projects_dir = _folder(root / 'projects', create=True)
    imports_dir = _folder(root / 'imports', create=True)

    # Every check comes before the first write.
    stored = {path.name[:-5]: path for path in _entries(items_dir)}
    require(len(stored) <= MAX_ITEM_FILES, 'The Mobile projects library exceeds its item limit; nothing was imported.')
    total = sum(path.stat().st_size for path in stored.values())
    new_items, present = {}, 0
    for item in bundle['items']:
        if item['sha256'] in stored:
            _existing_item(stored[item['sha256']], item['sha256'])
            present += 1
        elif item['sha256'] in new_items:
            present += 1
        else:
            new_items[item['sha256']] = item['raw_bytes']
    require(len(stored) + len(new_items) <= MAX_ITEM_FILES,
            f'The Mobile projects library is full ({MAX_ITEM_FILES} item copies); nothing was imported.')
    require(total + sum(len(raw) for raw in new_items.values()) <= MAX_STORED_BYTES,
            f'The Mobile projects library is full ({MAX_STORED_BYTES // (1024 * 1024)} MiB); nothing was imported.')

    record_count = 0
    for folder in projects_dir.iterdir():
        require(not _link_or_reparse(folder), 'Mobile projects storage contains a link; nothing was changed.')
        if folder.is_dir():
            record_count += len(_entries(folder))
    new_records, records_present, log_projects = [], 0, []
    for project in bundle['projects']:
        raw = _record_bytes(project)
        digest = hashlib.sha256(raw).hexdigest()
        folder = _folder(projects_dir / project['project_id'])
        target = folder / f'{digest}.json'
        log_projects.append({'project_id': project['project_id'], 'record_sha256': digest})
        if target.exists() or _link_or_reparse(target):
            _existing_record(target, digest)
            records_present += 1
        else:
            new_records.append((folder, target, raw))
    require(record_count + len(new_records) <= MAX_PROJECT_RECORDS,
            f'The Mobile projects library is full ({MAX_PROJECT_RECORDS} project records); nothing was imported.')

    log_path = imports_dir / f'{bundle["sha256"]}.json'
    write_log = not (log_path.exists() or _link_or_reparse(log_path))
    if write_log:
        require(len(_entries(imports_dir)) < MAX_IMPORTS,
                f'The Mobile projects library is full ({MAX_IMPORTS} imports); nothing was imported.')
    else:
        require(_safe_file(log_path), 'A stored import record is unsafe; it was preserved and nothing was imported.')

    # Items first, then project records, then the import record: a failure part-way leaves only valid copies.
    for digest, raw in new_items.items():
        _write_new(items_dir / f'{digest}.json', raw)
    for folder, target, raw in new_records:
        _folder(folder, create=True)
        _write_new(target, raw)
    if write_log:
        manifest = bundle['manifest']
        log = {'format': IMPORT_FORMAT, 'schema_version': 1, 'bundle_sha256': bundle['sha256'],
               'imported_utc': datetime.now(timezone.utc).isoformat(timespec='microseconds').replace('+00:00', 'Z'),
               'app_version': manifest['app_version'], 'bundle_created_utc': manifest['created_utc'], 'scope': manifest['scope'],
               'items': [{'kind': item['kind'], 'id': item['id'], 'sha256': item['sha256']} for item in bundle['items']],
               'projects': log_projects}
        _write_new(log_path, json.dumps(log, ensure_ascii=False, indent=1).encode('utf-8'))

    surveys_added, notes = 0, []
    for item in bundle['items']:
        if item['kind'] != 'survey':
            continue
        name = parse_mobile_survey_bytes(item['raw_bytes'])['survey']['name']
        try:
            surveys_added += bool(import_mobile_survey_bytes(config, item['raw_bytes'])['imported'])
        except (OSError, ValueError) as exc:
            if str(exc) in _SURVEY_FULL:
                notes.append(f'Survey {name} is in the project library but not the survey library, which is full.')
            else:
                notes.append(f'Survey {name} is in the project library but not the survey library: {exc}')
    return {'items_added': len(new_items), 'items_present': present, 'projects_added': len(new_records),
            'projects_present': records_present, 'surveys_added': surveys_added, 'notes': notes}


def _logs(root):
    """Valid import records, oldest first, and how many could not be read."""
    folder = root / 'imports'
    if _link_or_reparse(folder) or not folder.is_dir():
        return [], 0
    logs, unavailable = [], 0
    for path in _entries(folder):
        try:
            log = _strict_json(_read_limited(path, MAX_LOG_BYTES), 'An import record')
            require(isinstance(log, dict) and log.get('format') == IMPORT_FORMAT and log.get('schema_version') == 1
                    and log.get('bundle_sha256') == path.name[:-5], 'Invalid import record')
            utc(log.get('imported_utc'))
            utc(log.get('bundle_created_utc'))
            require(isinstance(log.get('items'), list) and isinstance(log.get('projects'), list), 'Invalid import record')
            for item in log['items']:
                require(isinstance(item, dict) and item.get('kind') in KINDS and valid_id(item['kind'], item.get('id'))
                        and isinstance(item.get('sha256'), str) and _HEX.fullmatch(item['sha256']), 'Invalid import record')
            logs.append(log)
        except (OSError, ValueError, TypeError):
            unavailable += 1
    # Newest data last: by when the phone made the bundle, not by when it was imported here.
    logs.sort(key=lambda log: (_when(log['bundle_created_utc']), _when(log['imported_utc']), log['bundle_sha256']))
    return logs, unavailable


def _newest_copies(logs):
    """For each (kind, id), the copy from the most recently created bundle that held it."""
    newest = {}
    for log in logs:
        for item in log['items']:
            newest[(item['kind'], item['id'])] = item['sha256']
    return newest


def _records(root, project_id):
    folder = root / 'projects' / project_id
    if _link_or_reparse(folder) or not folder.is_dir():
        return [], 0
    records, unavailable = [], 0
    for path in _entries(folder):
        try:
            raw = _read_limited(path, MAX_RECORD_BYTES)
            require(hashlib.sha256(raw).hexdigest() == path.name[:-5], 'Stored project record has changed')
            record = validate_project(_strict_json(raw, 'A stored project record'))
            require(record['project_id'] == project_id, 'Stored project record is in the wrong folder')
            records.append(record)
        except (OSError, ValueError):
            unavailable += 1
    records.sort(key=lambda record: (_when(record['updated_utc']), _record_bytes(record)))
    return records, unavailable


def _project_ids(root):
    folder = root / 'projects'
    if not root.exists() or _link_or_reparse(folder) or not folder.is_dir():
        return []
    ids = []
    for path in folder.iterdir():
        try:
            if str(uuid.UUID(path.name)) == path.name:
                ids.append(path.name)
        except ValueError:
            continue
    require(len(ids) <= MAX_PROJECT_RECORDS, 'The Mobile projects library exceeds its project limit.')
    return ids


def list_projects(config):
    """Rows for the newest record of each project, newest first, and how many could not be read."""
    root = _root(config)
    rows, unavailable = [], 0
    for project_id in _project_ids(root):
        records, broken = _records(root, project_id)
        unavailable += broken
        if not records:
            continue
        record = records[-1]
        rows.append({'project_id': project_id, 'name': record['name'], 'site_name': record['site_name'],
                     'updated_utc': record['updated_utc'], 'item_count': len(record['items'])})
    rows.sort(key=lambda row: (_when(row['updated_utc']), row['name']), reverse=True)
    return rows, unavailable


def _summary(kind, raw):
    if kind == 'capture':
        capture = _strict_json(raw, 'A stored capture')
        validate_capture(capture)
        return f'Capture of {capture["created_utc"]}'
    if kind == 'survey':
        survey = parse_mobile_survey_bytes(raw)['survey']
        count = len(survey['points'])
        return f'{survey["name"]} · {survey["lifecycle"]} · {count} point{"" if count == 1 else "s"}'
    walk = parse_walk_bytes(raw)['walk']
    count = len(walk['samples'])
    return f'Walk started {walk["started_utc"]} · {walk["status"]} · {count} sample{"" if count == 1 else "s"}'


def _item(root, kind, item_id, digest):
    if digest is None:
        return {'kind': kind, 'id': item_id, 'sha256': None, 'path': None, 'summary': NOT_IN_BUNDLE}
    path = root / 'items' / f'{digest}.json'
    try:
        require(_safe_file(path), DAMAGED)
        raw = _read_limited(path, MAX_BYTES)
        require(hashlib.sha256(raw).hexdigest() == digest, DAMAGED)
        return {'kind': kind, 'id': item_id, 'sha256': digest, 'path': str(path), 'summary': _summary(kind, raw)}
    except (OSError, ValueError):
        return {'kind': kind, 'id': item_id, 'sha256': digest, 'path': None, 'summary': DAMAGED}


def read_project(config, project_id):
    """The newest record of one project and the newest stored copy of each item it references."""
    require(isinstance(project_id, str) and valid_id('walk', project_id), 'Invalid project ID.')
    root = _root(config)
    records, unavailable = _records(root, project_id)
    require(records, 'This project is not in the Mobile projects library.')
    logs, broken_logs = _logs(root)
    newest = _newest_copies(logs)
    project = records[-1]
    items = [_item(root, ref['kind'], ref['id'], newest.get((ref['kind'], ref['id']))) for ref in project['items']]
    return {'project': project, 'items': items, 'records': len(records), 'unavailable': unavailable + broken_logs}


def unfiled_items(config):
    """The newest copy of every imported item that no project's newest record references."""
    root = _root(config)
    if not root.exists():
        return []
    referenced = set()
    for project_id in _project_ids(root):
        records, _ = _records(root, project_id)
        if records:
            referenced.update((ref['kind'], ref['id']) for ref in records[-1]['items'])
    logs, _ = _logs(root)
    newest = _newest_copies(logs)
    keys = sorted((key for key in newest if key not in referenced), key=lambda key: (KINDS.index(key[0]), key[1]))
    return [_item(root, kind, item_id, newest[(kind, item_id)]) for kind, item_id in keys]
