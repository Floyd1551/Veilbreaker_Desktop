"""Evidence workspace disclosures keep existing actions accessible."""
import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from veilbreaker import core
from veilbreaker.gui import MainWindow


class EvidenceWorkspaceTests(unittest.TestCase):
    def test_row_menu_selects_clicked_run_and_respects_busy_state(self):
        from veilbreaker.evidence_ui import build_history_context_menu
        from veilbreaker.gui import fill
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as data_dir:
            window = MainWindow(core.AppConfig(data_dir=data_dir))
            try:
                window.resize(1000, 700)
                window.show()
                window.nav.setCurrentRow(2)
                window.history_rows = [{'run_id': 'first'}, {'run_id': 'second'}]
                fill(window.history, [['first'] + [''] * 7, ['second'] + [''] * 7])
                window.history.selectRow(0)
                window.workspace_busy = True
                window.update_history_actions()
                position = window.history.visualItemRect(window.history.item(1, 0)).center()
                calls = []

                def inspect(menu):
                    actions = {action.text(): action for action in menu.actions() if not action.isSeparator()}
                    self.assertFalse(actions['Delete selected test'].isEnabled())
                    self.assertFalse(actions['Add to survey…'].isEnabled())
                    self.assertTrue(actions['View report'].isEnabled())
                    self.assertEqual(window.selected_run()['run_id'], 'second')
                    actions['View report'].trigger()

                with patch.object(window.history_report, 'click', side_effect=lambda: calls.append(window.selected_run()['run_id'])):
                    inspect(build_history_context_menu(window, position))
                self.assertEqual(calls, ['second'])
            finally:
                window.close()
                app.processEvents()

    def test_row_menu_does_not_act_after_selection_changes(self):
        from veilbreaker.evidence_ui import build_history_context_menu
        from veilbreaker.gui import fill
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as data_dir:
            window = MainWindow(core.AppConfig(data_dir=data_dir))
            try:
                window.resize(1000, 700)
                window.show()
                window.nav.setCurrentRow(2)
                window.history_rows = [{'run_id': 'first'}, {'run_id': 'second'}]
                fill(window.history, [['first'] + [''] * 7, ['second'] + [''] * 7])
                position = window.history.visualItemRect(window.history.item(0, 0)).center()
                calls = []

                def change_selection(menu):
                    window.history.selectRow(1)
                    next(action for action in menu.actions() if action.text() == 'View report').trigger()

                with patch.object(window.history_report, 'click', side_effect=lambda: calls.append(True)):
                    change_selection(build_history_context_menu(window, position))
                self.assertEqual(calls, [])
            finally:
                window.close()
                app.processEvents()

    def test_evidence_actions_expand_without_losing_selection_state(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as data_dir:
            window = MainWindow(core.AppConfig(data_dir=data_dir))
            try:
                window.resize(760, 640)
                window.show()
                window.nav.setCurrentRow(2)
                QTest.qWait(30)
                self.assertFalse(window.history_open.isEnabled())
                self.assertFalse(window.history_compare.isEnabled())
                self.assertFalse(window.history_export.isVisible())
                self.assertFalse(window.verify_evidence_button.isVisible())

                window.history_more_button.click()
                window.evidence_utilities_button.click()
                QTest.qWait(30)
                self.assertTrue(window.history_export.isVisible())
                self.assertTrue(window.verify_evidence_button.isVisible())
                self.assertTrue(window.recover_button.isVisible())
                self.assertFalse(window.history_compare.isEnabled())
                self.assertEqual(window.pages.widget(2).horizontalScrollBar().maximum(), 0)

                window.history_more_button.click()
                window.evidence_utilities_button.click()
                self.assertFalse(window.history_export.isVisible())
                self.assertFalse(window.verify_evidence_button.isVisible())
            finally:
                window.close()
                app.processEvents()
