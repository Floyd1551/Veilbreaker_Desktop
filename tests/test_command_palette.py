"""Keyboard discovery opens existing workspaces and tools without collecting data."""
import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from veilbreaker import core
from veilbreaker.gui import MainWindow
from veilbreaker.command_palette import CommandPalette


class CommandPaletteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.window = MainWindow(core.AppConfig(data_dir=self.temp.name))
        self.palette = CommandPalette(self.window)

    def tearDown(self):
        self.palette.close()
        self.window.close()
        self.app.processEvents()
        self.temp.cleanup()

    def test_find_navigation_and_open_it(self):
        self.palette.search.setText('evidence')
        self.assertEqual(self.palette.results.item(0).text(), 'Evidence  ·  Workspace')
        self.palette.activate_current()
        self.assertEqual(self.window.nav.currentRow(), 2)

    def test_search_tool_by_keyword_and_open_real_tool(self):
        self.palette.search.setText('n77')
        self.assertGreater(self.palette.results.count(), 0)
        item = self.palette.results.item(0)
        self.assertIn('channel', item.text().lower())
        self.palette.activate_current()
        self.assertEqual(self.window.nav.currentRow(), 5)
        self.assertIs(self.window.toolbox_page.workspace_tabs.currentWidget(), self.window.toolbox_page.cell_channel)
        self.assertIsNone(self.window.process)

    def test_no_matches_cannot_run_or_change_workspace(self):
        self.palette.search.setText('no-such-tool-71340')
        self.assertEqual(self.palette.results.count(), 0)
        self.palette.activate_current()
        self.assertEqual(self.window.nav.currentRow(), 0)
        self.assertIsNone(self.window.process)

    def test_reference_opens_in_existing_tool_tab(self):
        record = next(r for r in self.window.toolbox_page.records if r.kind == 'reference')
        self.palette.search.setText(record.title)
        for index in range(self.palette.results.count()):
            if self.palette.results.item(index).data(256) == ('tool', record.record_id):
                self.palette.results.setCurrentRow(index)
                break
        else:
            self.fail('Reference not found')
        self.palette.activate_current()
        self.assertEqual(self.window.nav.currentRow(), 5)
        self.assertIn(record.record_id, self.window.toolbox_page.opened_tabs)

    def test_configuration_search_opens_existing_page_without_running_a_check(self):
        for query, section, connection in [
            ('iperf', 'Connections', 'Network'),
            ('serial modem', 'Connections', 'Cellular'),
            ('dish endpoint', 'Connections', 'Starlink'),
            ('hackrf', 'Connections', 'HackRF'),
            ('sweep preset', 'RF receiver', None),
            ('prerequisites', 'Readiness', None),
            ('terrain packs', 'Offline data', None),
        ]:
            with self.subTest(query=query), patch.object(self.window, 'start_job') as start:
                self.palette.search.setText(query)
                self.palette.activate_current()
                self.assertEqual(self.window.nav.currentRow(), 4)
                tabs = self.window.configuration_tabs
                self.assertEqual(tabs.tabText(tabs.currentIndex()), section)
                if connection:
                    tabs = self.window.settings_tabs
                    self.assertEqual(tabs.tabText(tabs.currentIndex()), connection)
                start.assert_not_called()

    def test_keyboard_shortcut_opens_search_and_enter_opens_result(self):
        self.window.show()
        self.window.activateWindow()
        QTest.qWaitForWindowActive(self.window)
        QTest.keyClick(self.window, Qt.Key.Key_K, Qt.KeyboardModifier.ControlModifier)
        self.app.processEvents()
        dialog = self.window.command_palette
        self.assertTrue(dialog.isVisible())
        QTest.keyClicks(dialog.search, 'terrain packs')
        QTest.keyClick(dialog.search, Qt.Key.Key_Return)
        self.app.processEvents()
        self.assertFalse(dialog.isVisible())
        tabs = self.window.configuration_tabs
        self.assertEqual(tabs.tabText(tabs.currentIndex()), 'Offline data')


if __name__ == '__main__':
    unittest.main()
