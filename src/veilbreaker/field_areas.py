"""Local named area profiles and historical offline-data availability snapshots."""
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import UUID, uuid4

from .core import utcnow_iso
from .regional_packs import _bounds


MAX_SNAPSHOT_BYTES = 8 * 1024 * 1024
MAX_PROFILE_BYTES = MAX_SNAPSHOT_BYTES + 4096
OPTION_KEYS = {'sample_grid', 'verify_integrity', 'verify_cell', 'verify_map'}
PROFILE_KEYS = {'area_id', 'revision', 'name', 'bounds', 'options', 'snapshot', 'created_utc', 'updated_utc'}


def _area_id(value):
    try:
        if not isinstance(value, str) or str(UUID(value)) != value:
            raise ValueError
    except (ValueError, AttributeError, TypeError) as exc:
        raise ValueError('Invalid saved area identifier.') from exc
    return value


def _revision(value):
    if type(value) is not int or value < 1:
        raise ValueError('Choose a saved area revision before updating or deleting it.')
    return value


def _options(value):
    if not isinstance(value, dict) or set(value) != OPTION_KEYS:
        raise ValueError('Area check options must include the sampling and three verification choices.')
    grid = value['sample_grid']
    if grid is not None and grid != 'full' and (type(grid) is not int or grid not in (11, 21, 41)):
        raise ValueError('Terrain sampling must be off, use an 11, 21 or 41 point grid, or scan at full resolution.')
    if any(type(value[key]) is not bool for key in OPTION_KEYS - {'sample_grid'}):
        raise ValueError('Area verification choices must be true or false.')
    return dict(value)


def _snapshot(value, bounds, options):
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ValueError('A saved area snapshot must be a coverage report object.')
    if _bounds(value.get('bounds')) != bounds:
        raise ValueError('The saved check must use the same bounds as the area.')
    checked = value.get('checked_utc')
    if not isinstance(checked, str) or not checked.strip():
        raise ValueError('The saved check must include its original checked time.')
    for key in ('map', 'terrain', 'cell', 'structures'):
        layer = value.get(key)
        if (not isinstance(layer, dict) or not isinstance(layer.get('status'), str)
                or not layer['status'].strip() or not isinstance(layer.get('note'), str)):
            raise ValueError('The saved check must include each layer status and note.')
    if 'check_options' in value and _options(value['check_options']) != options:
        raise ValueError('The saved check must use the same check options as the area.')
    try:
        encoded = json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
        if len(encoded.encode('utf-8')) > MAX_SNAPSHOT_BYTES:
            raise ValueError('The saved area snapshot exceeds the size limit.')
        # json.dumps otherwise silently converts tuple values and non-string keys.
        pending = [value]
        while pending:
            item = pending.pop()
            if type(item) is dict:
                if any(type(key) is not str for key in item):
                    raise ValueError('Saved snapshot JSON keys must be strings.')
                pending.extend(item.values())
            elif type(item) is list:
                pending.extend(item)
            elif type(item) not in (str, int, float, bool, type(None)):
                raise ValueError('Saved snapshots must contain JSON values.')
        return json.loads(encoded)
    except (TypeError, ValueError, RecursionError, OverflowError) as exc:
        raise ValueError('The saved area snapshot is invalid: ' + str(exc)) from exc


def _fields(name, bounds, options, snapshot):
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 160:
        raise ValueError('Area name must contain 1–160 characters.')
    try:
        normalized_bounds = _bounds(bounds)
        normalized_options = _options(options)
        saved_snapshot = _snapshot(snapshot, normalized_bounds, normalized_options)
    except (TypeError, OverflowError) as exc:
        raise ValueError('The saved area contains invalid bounds or check data.') from exc
    return dict(name=name.strip(), bounds=normalized_bounds, options=normalized_options, snapshot=saved_snapshot)


class FieldAreaStore:
    """Persist independent profiles with optimistic revisions for concurrent dialogs."""

    def __init__(self, path):
        # Resolving a concurrently created Windows path can yield a device-prefix
        # path that SQLite's file URI parser cannot open.
        self.path = Path(path).expanduser().absolute()

    def _open(self, *, write=False, create=False):
        if not self.path.exists() and not create:
            return None
        if create:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        mode = 'rwc' if create else 'rw' if write else 'ro'
        database = sqlite3.connect(self.path.as_uri() + '?mode=' + mode, uri=True, timeout=5)
        database.row_factory = sqlite3.Row
        return database

    @staticmethod
    def _schema(database, *, initialize=False):
        version = database.execute('PRAGMA user_version').fetchone()[0]
        if version == 0 and initialize:
            if database.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchone():
                raise ValueError('The saved area database has an unsupported format.')
            database.execute('CREATE TABLE field_areas (area_id TEXT PRIMARY KEY, revision INTEGER NOT NULL, document TEXT NOT NULL)')
            database.execute('PRAGMA user_version = 1')
        elif version != 1:
            raise ValueError('The saved area database has an unsupported format.')

    @staticmethod
    def _decode(row):
        try:
            raw = row['document']
            if not isinstance(raw, str) or len(raw.encode('utf-8')) > MAX_PROFILE_BYTES:
                raise ValueError('Saved area record exceeds the size limit.')
            profile = json.loads(raw)
            if not isinstance(profile, dict) or set(profile) != PROFILE_KEYS:
                raise ValueError('Saved area record is incomplete.')
            if _area_id(profile['area_id']) != row['area_id'] or _revision(profile['revision']) != row['revision']:
                raise ValueError('Saved area identity or revision does not match its index.')
            for key in ('created_utc', 'updated_utc'):
                if not isinstance(profile[key], str) or not profile[key].strip():
                    raise ValueError('Saved area timestamps are missing.')
            clean = _fields(profile['name'], profile['bounds'], profile['options'], profile['snapshot'])
            if clean != {key: profile[key] for key in clean}:
                raise ValueError('Saved area fields are invalid.')
            return profile
        except (ValueError, TypeError, KeyError, OverflowError, RecursionError) as exc:
            raise ValueError('Saved area data is invalid: ' + str(exc)) from exc

    def list(self):
        database = self._open()
        if database is None:
            return []
        with closing(database):
            self._schema(database)
            rows = database.execute('SELECT area_id, revision, document FROM field_areas ORDER BY area_id').fetchall()
            return [self._decode(row) for row in rows]

    def get(self, area_id):
        area_id = _area_id(area_id)
        database = self._open()
        if database is None:
            return None
        with closing(database):
            self._schema(database)
            row = database.execute('SELECT area_id, revision, document FROM field_areas WHERE area_id = ?', (area_id,)).fetchone()
            return self._decode(row) if row is not None else None

    def save(self, name, bounds, options, snapshot=None, *, area_id=None, expected_revision=None):
        values = _fields(name, bounds, options, snapshot)
        if area_id is None:
            if expected_revision is not None:
                raise ValueError('A new area cannot specify an existing revision.')
        else:
            area_id = _area_id(area_id)
            expected_revision = _revision(expected_revision)
        database = self._open(write=True, create=area_id is None)
        if database is None:
            raise ValueError('This saved area no longer exists. Reload the saved area list.')
        with closing(database), database:
            database.execute('BEGIN IMMEDIATE')
            self._schema(database, initialize=area_id is None)
            now = utcnow_iso()
            if area_id is None:
                profile = dict(area_id=str(uuid4()), revision=1, **values, created_utc=now, updated_utc=now)
            else:
                row = database.execute('SELECT area_id, revision, document FROM field_areas WHERE area_id = ?', (area_id,)).fetchone()
                if row is None:
                    raise ValueError('This saved area no longer exists. Reload the saved area list.')
                old = self._decode(row)
                if old['revision'] != expected_revision:
                    raise ValueError('This saved area changed in another window. Reload it before saving.')
                profile = dict(area_id=area_id, revision=old['revision'] + 1, **values,
                               created_utc=old['created_utc'], updated_utc=now)
            encoded = json.dumps(profile, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
            if len(encoded.encode('utf-8')) > MAX_PROFILE_BYTES:
                raise ValueError('The saved area record exceeds the size limit.')
            if area_id is None:
                database.execute('INSERT INTO field_areas (area_id, revision, document) VALUES (?, ?, ?)',
                                 (profile['area_id'], profile['revision'], encoded))
            else:
                database.execute('UPDATE field_areas SET revision = ?, document = ? WHERE area_id = ?',
                                 (profile['revision'], encoded, area_id))
        return profile

    def delete(self, area_id, *, expected_revision):
        area_id = _area_id(area_id)
        expected_revision = _revision(expected_revision)
        database = self._open(write=True)
        if database is None:
            raise ValueError('This saved area no longer exists. Reload the saved area list.')
        with closing(database), database:
            database.execute('BEGIN IMMEDIATE')
            self._schema(database)
            row = database.execute('SELECT area_id, revision, document FROM field_areas WHERE area_id = ?', (area_id,)).fetchone()
            if row is None:
                raise ValueError('This saved area no longer exists. Reload the saved area list.')
            current = self._decode(row)
            if current['revision'] != expected_revision:
                raise ValueError('This saved area changed in another window. Reload it before deleting.')
            database.execute('DELETE FROM field_areas WHERE area_id = ?', (area_id,))
