"""Workspace navigation uses names, so adding or reordering a workspace cannot misroute actions."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from veilbreaker.gui import MainWindow, WORKSPACES

SOURCE = Path(__file__).resolve().parents[1] / 'src' / 'veilbreaker'


class WorkspaceNavigationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.folder = tempfile.TemporaryDirectory()
        cls.env = patch.dict(os.environ, {'VEILBREAKER_DATA_DIR': cls.folder.name})
        cls.env.start()
        cls.window = MainWindow()

    @classmethod
    def tearDownClass(cls):
        cls.window.close()
        cls.env.stop()
        cls.folder.cleanup()

    def test_navigation_list_matches_workspace_names(self):
        names = [self.window.nav.item(i).text() for i in range(self.window.nav.count())]
        self.assertEqual(names, list(WORKSPACES))
        self.assertEqual(self.window.pages.count(), len(WORKSPACES))

    def test_each_name_selects_its_own_page(self):
        for name in WORKSPACES:
            self.window.show_workspace(name)
            self.assertEqual(self.window.current_workspace(), name)
            self.assertEqual(self.window.nav.currentItem().text(), name)
            self.assertEqual(self.window.pages.currentIndex(), WORKSPACES.index(name))

    def test_unknown_workspace_is_rejected(self):
        with self.assertRaises(ValueError):
            self.window.show_workspace('Reports')

    def test_no_numeric_workspace_indices_remain(self):
        pattern = re.compile(r'nav\.setCurrentRow\(\s*\d+\s*\)|nav\.currentRow\(\)\s*==\s*\d+|nav\.row\([^)]*\)\s*==\s*\d+')
        offenders = [f'{path.name}:{number}: {line.strip()}'
                     for path in SOURCE.glob('*.py')
                     for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1)
                     if pattern.search(line)]
        self.assertEqual(offenders, [])


if __name__ == '__main__':
    unittest.main()
