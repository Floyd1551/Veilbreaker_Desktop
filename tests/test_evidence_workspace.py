"""Evidence workspace disclosures keep existing actions accessible."""
import os
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from veilbreaker import core
from veilbreaker.gui import MainWindow


class EvidenceWorkspaceTests(unittest.TestCase):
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
