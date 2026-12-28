import json
import os
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

from tests.test_mobile_project_bundle import NOW, BundleBuilder, sha
from veilbreaker import mobile_project_library, mobile_survey_library
from veilbreaker.core import AppConfig
from veilbreaker.mobile_project_bundle import read_bundle
from veilbreaker.mobile_project_library import import_bundle, list_projects, read_project, unfiled_items
from veilbreaker.mobile_survey_library import list_mobile_surveys


def files_under(path):
    path = Path(path)
    return sorted(str(p.relative_to(path)) for p in path.rglob('*') if p.is_file()) if path.exists() else []


class MobileProjectLibraryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = AppConfig(data_dir=str(self.root / 'workspace'))
        self.library = Path(self.config.root) / 'mobile-projects'
        self.bundle = BundleBuilder()

    def write(self, name='bundle.zip', builder=None, **kwargs):
        path = (builder or self.bundle).write(self.root / name, **kwargs)
        return path, read_bundle(path)['sha256']

    def import_(self, name='bundle.zip', builder=None, **kwargs):
        path, digest = self.write(name, builder, **kwargs)
        return import_bundle(self.config, path, digest)

    def test_imports_items_and_project(self):
        result = self.import_()
        self.assertEqual((result['items_added'], result['items_present'], result['projects_added'], result['projects_present']),
                         (3, 0, 1, 0))
        self.assertEqual(result['surveys_added'], 1)
        self.assertEqual(result['notes'], [])
        for _, _, raw, _ in self.bundle.items:
            self.assertEqual((self.library / 'items' / f'{sha(raw)}.json').read_bytes(), raw)
        rows, unavailable = list_projects(self.config)
        self.assertEqual(unavailable, 0)
        self.assertEqual(rows, [{'project_id': self.bundle.project['project_id'], 'name': 'Site A', 'site_name': 'Main St',
                                 'updated_utc': NOW, 'item_count': 3}])
        project = read_project(self.config, self.bundle.project['project_id'])
        self.assertEqual(project['project'], self.bundle.project)
        self.assertEqual([(i['kind'], i['id'], i['sha256']) for i in project['items']],
                         [(k, i, sha(r)) for k, i, r, _ in self.bundle.items])
        self.assertEqual(Path(project['items'][1]['path']).read_bytes(), self.bundle.survey)
        self.assertEqual(project['items'][1]['summary'], 'North roof · open · 1 point')
        self.assertTrue(project['items'][0]['summary'].startswith('Capture of '))
        self.assertEqual(project['items'][2]['summary'], f'Walk started {NOW} · completed · 1 sample')

    def test_second_import_reports_all_present(self):
        self.import_()
        before = files_under(self.library)
        result = self.import_()
        self.assertEqual((result['items_added'], result['items_present'], result['projects_added'], result['projects_present'],
                          result['surveys_added']), (0, 3, 0, 1, 0))
        self.assertEqual(files_under(self.library), before)

    def test_shared_items_across_bundles_stored_once(self):
        self.import_('first.zip')
        other = BundleBuilder()
        other.items = self.bundle.items
        other.capture_id, other.survey_id, other.walk_id = self.bundle.capture_id, self.bundle.survey_id, self.bundle.walk_id
        other.project = dict(self.bundle.project, project_id=str(uuid.uuid4()), name='Site B')
        result = self.import_('second.zip', other)
        self.assertEqual((result['items_added'], result['items_present'], result['projects_added']), (0, 3, 1))
        self.assertEqual(len(list((self.library / 'items').iterdir())), 3)
        self.assertEqual(sorted(row['name'] for row in list_projects(self.config)[0]), ['Site A', 'Site B'])

    def test_surveys_also_enter_survey_library(self):
        self.import_()
        rows, _ = list_mobile_surveys(self.config)
        self.assertEqual([row['sha256'] for row in rows], [sha(self.bundle.survey)])

    def test_full_survey_library_adds_a_note(self):
        with patch.object(mobile_survey_library, 'MAX_SURVEYS', 0):
            result = self.import_()
        self.assertEqual(result['notes'], ['Survey North roof is in the project library but not the survey library, which is full.'])
        self.assertEqual((result['items_added'], result['projects_added'], result['surveys_added']), (3, 1, 0))

    def test_nothing_written_for_invalid_bundle(self):
        manifest = self.bundle.manifest(format_version=2)
        path, _ = self.root / 'bad.zip', None
        self.bundle.write(path, manifest)
        with self.assertRaises(ValueError):
            import_bundle(self.config, path, 'a' * 64)
        self.assertFalse(self.library.exists())
        self.assertFalse((Path(self.config.root) / 'mobile-surveys').exists())

    def test_changed_bundle_since_preview_is_refused(self):
        path, digest = self.write()
        self.bundle.project['name'] = 'Site Z'
        self.bundle.write(path)
        with self.assertRaises(ValueError) as caught:
            import_bundle(self.config, path, digest)
        self.assertIn('changed since', str(caught.exception))
        self.assertFalse(self.library.exists())

    def test_newer_project_record_is_shown_older_kept(self):
        self.import_('v1.zip')
        older = dict(self.bundle.project)
        self.bundle.project = dict(older, name='Site A (east)', updated_utc='2026-12-28T10:00:00Z')
        result = self.import_('v2.zip')
        self.assertEqual((result['projects_added'], result['items_present']), (1, 3))
        self.bundle.project = older
        self.import_('v1-again.zip')
        rows, _ = list_projects(self.config)
        self.assertEqual([(row['name'], row['updated_utc']) for row in rows], [('Site A (east)', '2026-12-28T10:00:00Z')])
        self.assertEqual(len(list((self.library / 'projects' / older['project_id']).iterdir())), 2)

    def test_newest_copy_of_an_item_is_shown(self):
        self.import_('v1.zip')
        survey = json.loads(self.bundle.survey)
        survey['lifecycle'], survey['completed_utc'] = 'completed', '2026-12-28T11:00:00Z'
        updated = json.dumps(survey).encode('utf-8')
        self.bundle.survey = updated
        self.bundle.items[1] = ('survey', self.bundle.survey_id, updated, False)
        result = self.import_('v2.zip')
        self.assertEqual((result['items_added'], result['items_present']), (1, 2))
        item = read_project(self.config, self.bundle.project['project_id'])['items'][1]
        self.assertEqual(item['sha256'], sha(updated))
        self.assertEqual(item['summary'], 'North roof · completed · 1 point')

    def test_older_bundle_imported_later_does_not_replace_newer_copy(self):
        older_survey = self.bundle.survey
        survey = json.loads(older_survey)
        survey['name'] = 'North roof v2'
        newer_survey = json.dumps(survey).encode('utf-8')
        older_project = dict(self.bundle.project)
        self.bundle.survey = newer_survey
        self.bundle.items[1] = ('survey', self.bundle.survey_id, newer_survey, False)
        self.bundle.project = dict(older_project, updated_utc='2026-12-28T10:00:00Z',
                                   items=[dict(item, sha256_when_added=sha(newer_survey)) if item['kind'] == 'survey' else item
                                          for item in older_project['items']])
        self.import_('newer.zip', manifest=self.bundle.manifest(created_utc='2026-12-28T10:00:00Z'))
        self.bundle.survey = older_survey
        self.bundle.items[1] = ('survey', self.bundle.survey_id, older_survey, False)
        self.bundle.project = older_project
        self.import_('older.zip', manifest=self.bundle.manifest(created_utc='2026-12-20T10:00:00Z'))
        shown = read_project(self.config, older_project['project_id'])
        item = shown['items'][1]
        self.assertEqual(shown['project']['updated_utc'], '2026-12-28T10:00:00Z')
        self.assertEqual((item['sha256'], item['summary']), (sha(newer_survey), 'North roof v2 · open · 1 point'))
        unfiled = {(i['kind'], i['id']): i['sha256'] for i in unfiled_items(self.config)}
        self.assertNotIn(('survey', self.bundle.survey_id), unfiled)

    def test_record_without_site_name_key_is_refused_and_listing_still_works(self):
        self.bundle.project = {k: v for k, v in self.bundle.project.items() if k != 'site_name'}
        with self.assertRaises(ValueError):
            self.import_()
        self.assertEqual(files_under(self.library / 'projects'), [])
        self.assertEqual(list_projects(self.config), ([], 0))

    def test_missing_item_is_reported(self):
        self.bundle.items = self.bundle.items[:2]
        self.import_()
        item = read_project(self.config, self.bundle.project['project_id'])['items'][2]
        self.assertEqual((item['kind'], item['path'], item['sha256'], item['summary']), ('walk', None, None, 'Not in this bundle'))

    def test_unfiled_items_listed(self):
        self.bundle.project = dict(self.bundle.project, items=self.bundle.project['items'][:1])
        self.import_()
        unfiled = unfiled_items(self.config)
        self.assertEqual([(i['kind'], i['id']) for i in unfiled],
                         [('survey', self.bundle.survey_id), ('walk', self.bundle.walk_id)])
        self.assertTrue(all(Path(i['path']).is_file() for i in unfiled))

    def test_unsafe_link_refused(self):
        outside = self.root / 'outside'
        outside.mkdir()
        Path(self.config.root).mkdir(parents=True, exist_ok=True)
        try:
            os.symlink(outside, self.library, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest('symbolic links are not available')
        with self.assertRaises(ValueError) as caught:
            self.import_()
        self.assertIn('not a safe directory', str(caught.exception))
        self.assertEqual(list(outside.iterdir()), [])

    def test_damaged_stored_item_is_preserved_and_reported(self):
        self.import_()
        stored = self.library / 'items' / f'{sha(self.bundle.walk)}.json'
        stored.write_bytes(b'damaged')
        with self.assertRaises(ValueError) as caught:
            self.import_('again.zip')
        self.assertIn('preserved', str(caught.exception))
        self.assertEqual(stored.read_bytes(), b'damaged')

    def test_limits_enforced(self):
        with patch.object(mobile_project_library, 'MAX_ITEM_FILES', 2):
            with self.assertRaises(ValueError) as caught:
                self.import_()
        self.assertIn('full', str(caught.exception))
        self.assertEqual(files_under(self.library / 'items'), [])
        with patch.object(mobile_project_library, 'MAX_STORED_BYTES', len(self.bundle.capture)):
            with self.assertRaises(ValueError):
                self.import_()
        with patch.object(mobile_project_library, 'MAX_PROJECT_RECORDS', 0):
            with self.assertRaises(ValueError):
                self.import_()
        self.assertEqual(files_under(self.library / 'projects'), [])


if __name__ == '__main__':
    unittest.main()
