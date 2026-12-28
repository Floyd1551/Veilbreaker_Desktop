import hashlib
import io
import json
import os
import tempfile
import unittest
import uuid
import zipfile
from pathlib import Path
from unittest.mock import patch

from veilbreaker import mobile_project_bundle
from veilbreaker.mobile_project_bundle import FORMAT, MAX_TOTAL_BYTES, read_bundle, validate_project

NOW = '2026-12-28T09:00:00Z'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def walk_bytes():
    t, age = 12000, 1000
    sample = dict(received_utc=NOW, elapsed_realtime_ms=t,
        location=dict(status='available', source='phone', provider='gps', latitude_deg=34.7,
            longitude_deg=-86.6, horizontal_accuracy_m=5, fix_utc=NOW, fix_age_ms=age,
            fix_elapsed_realtime_ms=t - age, mock=False),
        cellular=dict(status='empty', source='android_cell_info', response_received_utc=NOW,
            timing_note='Position alignment not verified', cells=[]),
        wifi=dict(status='empty', source='cached_android_scan', timing_note='Position alignment not verified', results=[]))
    return json.dumps(dict(format='veilbreaker.mobile.walk', schema_version=1, session_id=str(uuid.uuid4()),
        status='completed', started_utc=NOW, ended_utc=NOW, samples=[sample])).encode('utf-8')


class BundleBuilder:
    """Builds a bundle the way the phone writes one, with hooks to break it."""

    def __init__(self):
        self.capture = Path('examples/android-cellular-v1.json').read_bytes()
        capture = json.loads(self.capture)
        self.capture_id = capture['capture_id']
        survey = {'format': 'veilbreaker.mobile.survey', 'schema_version': 1, 'survey_id': str(uuid.uuid4()),
                  'name': 'North roof', 'created_utc': capture['created_utc'], 'lifecycle': 'open',
                  'points': [{'attached_utc': capture['created_utc'], 'capture': capture, 'operator_note': None}]}
        self.survey = json.dumps(survey).encode('utf-8')
        self.survey_id = survey['survey_id']
        self.walk = walk_bytes()
        self.walk_id = json.loads(self.walk)['session_id']
        self.items = [('capture', self.capture_id, self.capture, True),
                      ('survey', self.survey_id, self.survey, False),
                      ('walk', self.walk_id, self.walk, False)]
        self.project = {'format': 'veilbreaker.mobile.project', 'schema_version': 1, 'project_id': str(uuid.uuid4()),
                        'name': 'Site A', 'site_name': 'Main St',
                        'location': {'latitude': 45.0, 'longitude': -93.25, 'source': 'operator', 'entered_utc': NOW},
                        'notes': 'Roof access\nby the east stair', 'created_utc': NOW, 'updated_utc': NOW,
                        'items': [{'kind': kind, 'id': id_, 'sha256_when_added': sha(raw), 'added_utc': NOW}
                                  for kind, id_, raw, _ in self.items]}

    def manifest(self, **changes):
        value = {'format': FORMAT, 'format_version': 1, 'app_version': '0.8.40-dev', 'created_utc': NOW,
                 'scope': 'project', 'projects': [self.project],
                 'items': [{'kind': kind, 'id': id_, 'file': f'items/{kind}-{id_}.json', 'sha256': sha(raw),
                            'bytes': len(raw), 'latest': latest} for kind, id_, raw, latest in self.items]}
        value.update(changes)
        return value

    def write(self, path, manifest=None, manifest_bytes=None, entries=None, extra=()):
        if manifest_bytes is None:
            manifest_bytes = json.dumps(self.manifest() if manifest is None else manifest).encode('utf-8')
        if entries is None:
            entries = [(f'items/{kind}-{id_}.json', raw) for kind, id_, raw, _ in self.items]
        with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as archive:
            archive.writestr('manifest.json', manifest_bytes)
            for name, raw in list(entries) + list(extra):
                archive.writestr(name, raw)
        return path


class MobileProjectBundleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.bundle = BundleBuilder()
        self.path = self.root / 'bundle.zip'

    def assertRejected(self, message_part):
        before = sorted(os.listdir(self.root))
        with self.assertRaises(ValueError) as caught:
            read_bundle(self.path)
        self.assertIn(message_part, str(caught.exception))
        self.assertEqual(sorted(os.listdir(self.root)), before)
        return str(caught.exception)

    def test_reads_valid_project_bundle(self):
        self.bundle.write(self.path)
        result = read_bundle(self.path)
        self.assertEqual(result['sha256'], sha(self.path.read_bytes()))
        self.assertEqual(result['manifest']['scope'], 'project')
        self.assertEqual(result['projects'], [self.bundle.project])
        self.assertEqual([(i['kind'], i['id'], i['latest']) for i in result['items']],
                         [('capture', self.bundle.capture_id, True), ('survey', self.bundle.survey_id, False),
                          ('walk', self.bundle.walk_id, False)])
        self.assertEqual(result['items'][1]['raw_bytes'], self.bundle.survey)
        self.assertEqual(result['items'][2]['sha256'], sha(self.bundle.walk))
        self.assertEqual(result['items'][0]['file'], f'items/capture-{self.bundle.capture_id}.json')
        self.assertEqual(result['items'][0]['bytes'], len(self.bundle.capture))
        self.assertEqual(MAX_TOTAL_BYTES, 256 * 1024 * 1024)

    def test_reads_phone_fixture_when_built(self):
        fixture = Path('android-companion/app/build/project-bundle-fixture.zip')
        if not fixture.exists():
            self.skipTest('Android fixture not built')
        result = read_bundle(fixture)
        self.assertEqual(result['projects'][0]['location']['latitude'], 45.0)

    def test_rejects_unknown_format_version(self):
        self.bundle.write(self.path, self.bundle.manifest(format_version=2))
        self.assertEqual(self.assertRejected('version 2'),
                         'Unsupported mobile project bundle version 2; nothing was imported.')

    def test_rejects_other_format(self):
        self.bundle.write(self.path, self.bundle.manifest(format='veilbreaker.mobile.survey'))
        self.assertRejected('not a Veilbreaker Mobile project bundle')

    def test_rejects_hash_mismatch(self):
        changed = [(name, raw.replace(b'North roof', b'North roog')) for name, raw in
                   [(f'items/{k}-{i}.json', r) for k, i, r, _ in self.bundle.items]]
        self.bundle.write(self.path, entries=changed)
        self.assertRejected(f'items/survey-{self.bundle.survey_id}.json does not match its fingerprint')

    def test_rejects_extra_entry(self):
        self.bundle.write(self.path, extra=[('notes.txt', b'hello')])
        self.assertRejected('unexpected file: notes.txt')

    def test_rejects_directory_and_traversal_names(self):
        for name in ('items/', '../evil.json', '/abs.json', 'items\\..\\x.json'):
            with self.subTest(name=name):
                self.bundle.write(self.path, extra=[(name, b'{}')])
                self.assertRejected('unexpected file')

    def test_rejects_duplicate_entry(self):
        first = self.bundle.items[1]
        with self.assertWarns(UserWarning):
            self.bundle.write(self.path, extra=[(f'items/survey-{first[1]}.json', first[2])])
        self.assertRejected('twice')

    def test_rejects_missing_entry(self):
        entries = [(f'items/{k}-{i}.json', r) for k, i, r, _ in self.bundle.items[:2]]
        self.bundle.write(self.path, entries=entries)
        self.assertRejected(f'missing items/walk-{self.bundle.walk_id}.json')

    def test_stops_at_declared_bytes(self):
        manifest = self.bundle.manifest()
        manifest['items'][2]['bytes'] = 10
        big = b' ' * (50 * 1024 * 1024)
        entries = [(f'items/{k}-{i}.json', r) for k, i, r, _ in self.bundle.items[:2]] + [(f'items/walk-{self.bundle.walk_id}.json', big)]
        self.bundle.write(self.path, manifest, entries=entries)
        counts = {}
        real_open = zipfile.ZipFile.open

        def counting_open(archive, name, *args, **kwargs):
            stream = real_open(archive, name, *args, **kwargs)
            key = name if isinstance(name, str) else name.filename
            counts[key] = 0
            real_read = stream.read

            def read(size=-1):
                data = real_read(size)
                counts[key] += len(data)
                return data
            stream.read = read
            return stream

        with patch.object(zipfile.ZipFile, 'open', counting_open):
            self.assertRejected('not the size the bundle declares')
        self.assertLessEqual(counts.get(f'items/walk-{self.bundle.walk_id}.json', 0), 11)

    def test_rejects_archive_id_as_survey(self):
        archive_id = '00000000-0000-0000-0000-000000000001'
        manifest = self.bundle.manifest()
        manifest['items'][1]['id'] = archive_id
        manifest['items'][1]['file'] = f'items/survey-{archive_id}.json'
        self.bundle.write(self.path, manifest)
        self.assertRejected('capture archive is not a survey item')

    def test_rejects_duplicate_json_keys_in_manifest(self):
        text = json.dumps(self.bundle.manifest())
        text = text.replace('"scope": "project"', '"scope": "project", "scope": "everything"', 1)
        self.bundle.write(self.path, manifest_bytes=text.encode('utf-8'))
        self.assertRejected('Duplicate JSON key')

    def test_rejects_nonfinite_number_in_manifest(self):
        text = json.dumps(self.bundle.manifest()).replace('"latitude": 45.0', '"latitude": NaN', 1)
        self.bundle.write(self.path, manifest_bytes=text.encode('utf-8'))
        self.assertRejected('Nonfinite')

    def test_missing_referenced_item_is_allowed(self):
        self.bundle.items = self.bundle.items[:2]
        self.bundle.write(self.path)
        result = read_bundle(self.path)
        self.assertEqual(len(result['projects'][0]['items']), 3)
        self.assertEqual(len(result['items']), 2)

    def test_project_scope_needs_one_project(self):
        other = dict(self.bundle.project, project_id=str(uuid.uuid4()), items=[])
        self.bundle.write(self.path, self.bundle.manifest(projects=[self.bundle.project, other]))
        self.assertRejected('exactly one project')
        self.bundle.write(self.path, self.bundle.manifest(scope='everything', projects=[self.bundle.project, other]))
        self.assertEqual(len(read_bundle(self.path)['projects']), 2)

    def test_item_must_carry_its_own_id(self):
        other = str(uuid.uuid4())
        manifest = self.bundle.manifest()
        manifest['items'][2].update(id=other, file=f'items/walk-{other}.json')
        entries = [(f'items/{k}-{i}.json', r) for k, i, r, _ in self.bundle.items[:2]] + [(f'items/walk-{other}.json', self.bundle.walk)]
        self.bundle.write(self.path, manifest, entries=entries)
        self.assertRejected('does not match its own id')

    def test_only_one_latest_capture(self):
        manifest = self.bundle.manifest()
        manifest['items'][1]['latest'] = True
        self.bundle.write(self.path, manifest)
        self.assertRejected('Only a capture can be the latest capture')

    def test_not_a_zip(self):
        self.path.write_bytes(b'not a zip at all')
        self.assertRejected('not a Veilbreaker Mobile project bundle')

    def test_validate_project_rules(self):
        project = self.bundle.project
        self.assertIs(validate_project(project), project)
        bad = [dict(project, name=' Site A'), dict(project, name='A' * 81), dict(project, name='Tab\there'),
               dict(project, notes='x\ty'), dict(project, schema_version=True), dict(project, updated_utc='2026-12-28T09:00:00+01:00'),
               dict(project, location={'latitude': 91, 'longitude': 0, 'source': 'operator', 'entered_utc': NOW}),
               dict(project, location={'latitude': 1, 'longitude': 0, 'source': 'guess', 'entered_utc': NOW}),
               dict(project, items=project['items'] + [project['items'][0]]),
               dict(project, items=[dict(project['items'][0], extra=1)]),
               {k: v for k, v in project.items() if k != 'site_name'},
               {k: v for k, v in project.items() if k != 'location'},
               dict(project, colour='red')]
        for record in bad:
            with self.subTest(record=record):
                with self.assertRaises(ValueError):
                    validate_project(record)
        capture_location = {'latitude': 1.5, 'longitude': 2.5, 'source': 'capture', 'capture_id': self.bundle.capture_id,
                            'fix_utc': None, 'mock': None}
        self.assertEqual(validate_project(dict(project, location=capture_location))['location']['mock'], None)

    def test_reading_writes_nothing(self):
        self.bundle.write(self.path)
        read_bundle(self.path)
        self.assertEqual(os.listdir(self.root), ['bundle.zip'])


if __name__ == '__main__':
    unittest.main()
