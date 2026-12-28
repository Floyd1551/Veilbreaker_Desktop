import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtWidgets import QApplication, QDialog

from tests.test_mobile_project_bundle import BundleBuilder
from veilbreaker.core import AppConfig
from veilbreaker.mobile_project_library_ui import MobileProjectLibraryDialog

PICKER = 'veilbreaker.mobile_project_library_ui.QFileDialog.getOpenFileName'


class MobileProjectLibraryUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = AppConfig(data_dir=str(self.root / 'workspace'))
        self.bundle = BundleBuilder()
        self.path = self.bundle.write(self.root / 'site-a.zip')

    def wait_idle(self, dialog):
        # QTest.qWait keeps the GIL while it waits, which starves the worker thread on Windows.
        deadline = time.monotonic() + 10
        while dialog.worker is not None and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(0.02)
        self.assertIsNone(dialog.worker)
        self.app.processEvents()

    def open(self, **kwargs):
        dialog = MobileProjectLibraryDialog(None, self.config, **kwargs)
        self.addCleanup(lambda: (dialog.close(), self.app.processEvents()))
        self.wait_idle(dialog)
        return dialog

    def import_(self, dialog):
        with patch(PICKER, return_value=(str(self.path), 'Mobile project bundle')):
            dialog.import_bundle_file()
        self.wait_idle(dialog)

    def project_texts(self, dialog):
        return [dialog.projects.item(row, 0).text() for row in range(dialog.projects.rowCount())]

    def item_texts(self, dialog, column=1):
        return [dialog.items.item(row, column).text() for row in range(dialog.items.rowCount())]

    def select_project(self, dialog, row):
        dialog.projects.selectRow(row)
        self.wait_idle(dialog)

    def select_item(self, dialog, row):
        dialog.items.selectRow(row)
        self.app.processEvents()

    def test_import_lists_project_and_items(self):
        dialog = self.open()
        self.assertEqual(self.project_texts(dialog), [])
        self.import_(dialog)
        self.assertIn('Imported 3 items and 1 project. 0 were already present.', dialog.status.text())
        self.assertIn('1 survey was added to Imported mobile surveys.', dialog.status.text())
        self.assertEqual(self.project_texts(dialog), ['Site A'])
        self.select_project(dialog, 0)
        self.assertEqual(self.item_texts(dialog, 0), ['Capture', 'Survey', 'Walk'])
        self.assertEqual(self.item_texts(dialog, 2)[1], 'North roof · open · 1 point')

    def test_reimport_says_already_present(self):
        dialog = self.open()
        self.import_(dialog)
        self.import_(dialog)
        self.assertIn('Imported 0 items and 0 projects. 4 were already present.', dialog.status.text())
        self.assertEqual(self.project_texts(dialog), ['Site A'])

    def test_invalid_bundle_says_nothing_was_imported(self):
        self.bundle.write(self.path, self.bundle.manifest(format_version=2))
        dialog = self.open()
        self.import_(dialog)
        self.assertEqual(dialog.status.text(), 'Unsupported mobile project bundle version 2; nothing was imported.')
        self.assertEqual(self.project_texts(dialog), [])

    def test_capture_button_hands_path_to_attach_input(self):
        attach = Mock(return_value=True)
        dialog = self.open(attach_input=attach)
        self.import_(dialog)
        self.select_project(dialog, 0)
        self.assertFalse(dialog.capture_button.isEnabled())
        self.select_item(dialog, 0)
        self.assertTrue(dialog.capture_button.isEnabled())
        self.assertFalse(dialog.open_survey_button.isEnabled())
        dialog.capture_button.click()
        path = Path(attach.call_args.args[0])
        self.assertEqual(path.read_bytes(), self.bundle.capture)
        self.assertEqual(dialog.result(), QDialog.DialogCode.Accepted)

    def test_walk_button_disabled_without_open_survey(self):
        dialog = self.open()
        self.import_(dialog)
        self.select_project(dialog, 0)
        self.select_item(dialog, 2)
        self.assertFalse(dialog.walk_button.isEnabled())
        self.assertEqual(dialog.walk_button.toolTip(), 'Open a Desktop survey first.')

    def test_walk_button_attaches(self):
        attach = Mock(return_value=True)
        dialog = self.open(attach_walk=attach)
        self.import_(dialog)
        self.select_project(dialog, 0)
        self.select_item(dialog, 1)
        self.assertFalse(dialog.walk_button.isEnabled())
        self.select_item(dialog, 2)
        self.assertTrue(dialog.walk_button.isEnabled())
        dialog.walk_button.click()
        self.assertEqual(Path(attach.call_args.args[0]).read_bytes(), self.bundle.walk)
        self.assertEqual(dialog.status.text(), 'Walk attached to the open survey.')

    def test_open_survey_opens_review(self):
        dialog = self.open(attach_input=Mock())
        self.import_(dialog)
        self.select_project(dialog, 0)
        self.select_item(dialog, 1)
        with patch('veilbreaker.mobile_project_library_ui.MobileSurveyReviewDialog') as review:
            review.return_value.exec.return_value = QDialog.DialogCode.Rejected
            dialog.open_survey_button.click()
            self.wait_idle(dialog)
            review.assert_called_once()
            self.assertEqual(review.call_args.args[2]['survey']['name'], 'North roof')
            self.assertEqual(Path(review.call_args.args[1]).read_bytes(), self.bundle.survey)

    def test_missing_item_row_says_not_in_bundle(self):
        self.bundle.items = self.bundle.items[:2]
        self.bundle.write(self.path)
        dialog = self.open(attach_walk=Mock())
        self.import_(dialog)
        self.select_project(dialog, 0)
        self.assertEqual(self.item_texts(dialog, 2)[2], 'Not in this bundle')
        self.select_item(dialog, 2)
        self.assertFalse(dialog.walk_button.isEnabled())

    def test_unfiled_row_present(self):
        self.bundle.project = dict(self.bundle.project, items=self.bundle.project['items'][:1])
        self.bundle.write(self.path)
        dialog = self.open()
        self.import_(dialog)
        self.assertEqual(self.project_texts(dialog), ['Site A', 'Unfiled items'])
        self.select_project(dialog, 1)
        self.assertEqual(self.item_texts(dialog, 0), ['Survey', 'Walk'])


if __name__ == '__main__':
    unittest.main()
