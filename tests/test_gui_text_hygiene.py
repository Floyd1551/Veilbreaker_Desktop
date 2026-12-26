"""Visible-text and styling defects that only show with the production stylesheet."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import re
import tempfile
import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QAbstractButton, QApplication, QGroupBox, QLabel, QTabBar
from PySide6.QtTest import QTest

from veilbreaker.gui import MainWindow, STYLE, button

SINGLE_AMPERSAND = re.compile(r'(?<!&)&(?!&)')


class GuiTextHygieneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.previous = cls.app.styleSheet(), cls.app.style().name()
        cls.app.setStyle('Fusion')
        cls.app.setStyleSheet(STYLE)
        cls.folder = tempfile.TemporaryDirectory()
        cls.env = patch.dict(os.environ, {'VEILBREAKER_DATA_DIR': cls.folder.name})
        cls.env.start()
        cls.window = MainWindow()
        cls.window.resize(1366, 768)
        cls.window.show()
        QTest.qWait(50)

    @classmethod
    def tearDownClass(cls):
        cls.window.close()
        cls.env.stop()
        cls.folder.cleanup()
        cls.app.setStyleSheet(cls.previous[0])
        cls.app.setStyle(cls.previous[1])

    def visible_texts(self):
        for bar in self.window.findChildren(QTabBar):
            for index in range(bar.count()):
                yield 'tab', bar.tabText(index)
        for widget in self.window.findChildren(QAbstractButton):
            yield 'button', widget.text()
        for widget in self.window.findChildren(QGroupBox):
            yield 'group', widget.title()
        for action in self.window.menuBar().actions():
            yield 'menu', action.text()
            if action.menu():
                for item in action.menu().actions():
                    yield 'menu item', item.text()

    def test_no_label_contains_an_accidental_mnemonic(self):
        texts = list(self.visible_texts())
        self.assertGreater(len(texts), 50)
        # Mnemonics added on purpose in the 1.0 review (G-19, G-24); any other single & is accidental.
        intentional = {'&Navigate', '&Help', '&Run diagnostic', '&Keyboard shortcuts', '&User guide',
                       'Third-party &notices', 'Open &data folder', '&About Veilbreaker'}
        offenders = [(kind, text) for kind, text in texts
                     if SINGLE_AMPERSAND.search(text or '') and text not in intentional]
        self.assertEqual(offenders, [])
        self.assertTrue(intentional <= {text for _, text in texts})

    def test_references_tab_shows_ampersand(self):
        tabs = [bar.tabText(i) for bar in self.window.findChildren(QTabBar) for i in range(bar.count())]
        self.assertIn('References && charts', tabs)

    def test_sidebar_wordmark_is_not_clipped(self):
        brand = next(label for label in self.window.sidebar.findChildren(QLabel) if label.objectName() == 'brand')
        self.assertGreaterEqual(brand.width(), brand.sizeHint().width())
        self.assertGreaterEqual(self.window.sidebar.width(), 210)

    def test_disabled_primary_button_drops_the_accent_border(self):
        enabled = button('Primary', lambda: None, True)
        disabled = button('Primary', lambda: None, True)
        disabled.setEnabled(False)
        for widget in (enabled, disabled):
            widget.resize(160, 36)
            widget.ensurePolished()
        border = lambda widget: widget.grab().toImage().pixelColor(0, 18)
        accent = border(enabled)
        muted = border(disabled)
        self.assertGreater(abs(accent.lightness() - muted.lightness()), 40, (accent.name(), muted.name()))


if __name__ == '__main__':
    unittest.main()
