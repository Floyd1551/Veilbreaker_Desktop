"""Survey navigation reflects current saved state and opens at the summary."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from veilbreaker import core
from veilbreaker.gui import MainWindow
from veilbreaker.survey import create_survey, set_lifecycle
from veilbreaker.library import trash_survey
from veilbreaker.survey_templates import save_template


class SurveyWorkspaceUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.window = MainWindow(core.AppConfig(data_dir=self.temp.name))
        self.errors = []
        self.window.error = self.errors.append
        self.window.resize(760, 640)
        self.window.show()
        self.window.nav.setCurrentRow(3)
        QTest.qWait(20)

    def tearDown(self):
        self.window.close()
        self.app.processEvents()
        self.temp.cleanup()

    def test_listing_reloads_lifecycle_and_starts_at_the_survey_summary(self):
        result = create_survey(self.window.config, 'Survey', [{'label': 'Lobby'}])
        page = self.window.survey_page
        page.refresh()
        page.session_list.selectRow(0)
        set_lifecycle(self.window.config, result['survey_path'], True)
        page.open_listing()
        QTest.qWait(30)
        self.assertEqual(page.session['lifecycle'], 'completed')
        self.assertEqual(page.complete_button.text(), 'Reopen survey')
        self.assertFalse(page.add_tests_button.isEnabled())
        self.assertEqual(self.window.pages.widget(3).verticalScrollBar().value(), 0)
        self.assertEqual(self.errors, [])

    def test_removed_survey_is_not_opened_from_cached_listing(self):
        result = create_survey(self.window.config, 'Survey', [{'label': 'Lobby'}])
        page = self.window.survey_page
        page.refresh()
        page.session_list.selectRow(0)
        Path(result['survey_path']).unlink()
        page.open_listing()
        self.assertTrue(page.detail.isHidden())
        self.assertEqual(page.session_list.rowCount(), 0)
        self.assertEqual(len(self.errors), 1)

    def test_trashed_survey_is_not_opened_from_cached_listing(self):
        result = create_survey(self.window.config, 'Survey', [{'label': 'Lobby'}])
        page = self.window.survey_page
        page.refresh()
        page.session_list.selectRow(0)
        trash_survey(self.window.config, result['survey_path'])
        self.assertTrue(Path(result['survey_path']).exists())
        page.open_listing()
        self.assertTrue(page.detail.isHidden())
        self.assertEqual(page.session_list.rowCount(), 0)
        self.assertEqual(len(self.errors), 1)

    def test_loaded_template_scrolls_the_survey_page_to_the_queue(self):
        path = Path(self.temp.name) / 'template.json'
        save_template(path, 'Plan', [{'label': 'Lobby', 'options': {}}], True)
        page = self.window.survey_page
        with patch('veilbreaker.survey_ui.QFileDialog.getOpenFileName', return_value=(str(path), '')), \
                patch.object(page, '_ensure_visible', wraps=page._ensure_visible) as ensure_visible:
            page.load_queue_template()
            QTest.qWait(50)
            ensure_visible.assert_called_once_with(page.queue)
        self.assertIs(page._scroll_area(), self.window.pages.widget(3))
        self.assertTrue(page.queue.isVisible())
        self.assertEqual(self.window.pages.widget(5).verticalScrollBar().value(), 0)


if __name__ == '__main__':
    unittest.main()
