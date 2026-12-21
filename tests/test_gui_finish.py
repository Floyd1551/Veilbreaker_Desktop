"""Layout and finish checks for the desktop shell (GUI overhaul, December 2026)."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import tempfile
import unittest

from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QApplication, QLabel, QLineEdit, QPushButton
from PySide6.QtTest import QTest

from veilbreaker import core
from veilbreaker.gui import MainWindow, STYLE, WORKSPACES


class GuiFinishBase(unittest.TestCase):
    size = (1440, 900)

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyleSheet(STYLE)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.window = MainWindow(core.AppConfig(data_dir=self.temp.name))
        self.window.error = lambda *args: None
        self.window.resize(*self.size)
        self.window.show()
        QTest.qWait(50)

    def tearDown(self):
        self.window.close()
        self.app.processEvents()
        self.temp.cleanup()

    def visible_on_page(self, kind):
        page = self.window.pages.currentWidget()
        return [w for w in page.findChildren(kind) if w.isVisible()]


class SharedFinishTests(GuiFinishBase):
    def test_style_has_themed_scrollbars_and_menus(self):
        self.assertIn('QScrollBar:vertical', STYLE)
        rule = STYLE[STYLE.index('QScrollBar::add-line:vertical'):].split('}', 1)[0]
        self.assertIn('height: 0', rule)
        self.assertIn('QMenuBar', STYLE)
        self.assertIn('QMenu::item:selected', STYLE)

    def test_page_titles_share_one_left_edge(self):
        edges = {}
        for name in WORKSPACES:
            self.window.show_workspace(name)
            QTest.qWait(20)
            titles = [w for w in self.visible_on_page(QLabel) if w.objectName() == 'title']
            self.assertTrue(titles, name)
            # Overview keeps its emblem left of the title; the header row starts at the emblem.
            lead = self.window.overview_mark if name == 'Overview' else titles[0]
            edges[name] = lead.mapTo(self.window, QPoint(0, 0)).x()
        self.assertEqual(len(set(edges.values())), 1, edges)

    def test_no_stretched_action_buttons(self):
        for name in WORKSPACES:
            self.window.show_workspace(name)
            QTest.qWait(20)
            wide = [(b.text(), b.width()) for b in self.visible_on_page(QPushButton) if b.width() > 600]
            self.assertEqual(wide, [], name)

    def test_storage_locations_are_read_only_fields(self):
        expected = {
            'settings_location': str(core.default_config_path()),
            'settings_data_path': str(self.window.config.root),
            'overview_status': str(self.window.config.root),
        }
        for attribute, text in expected.items():
            with self.subTest(field=attribute):
                field = getattr(self.window, attribute)
                self.assertIsInstance(field, QLineEdit)
                self.assertTrue(field.isReadOnly())
                self.assertEqual(field.text(), text)
                self.assertEqual(field.toolTip(), text)


if __name__ == '__main__':
    unittest.main()
