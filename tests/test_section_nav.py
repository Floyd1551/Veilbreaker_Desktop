import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import unittest

from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QApplication, QLabel
from PySide6.QtTest import QTest

from veilbreaker.gui import STYLE
from veilbreaker.section_nav import SectionNavigator


class SectionNavigatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.previous_style = cls.app.styleSheet()
        # setStyleSheet re-polishes every live widget even for an identical sheet; skip no-ops.
        if cls.previous_style != STYLE:
            cls.app.setStyleSheet(STYLE)

    @classmethod
    def tearDownClass(cls):
        if cls.app.styleSheet() != cls.previous_style:
            cls.app.setStyleSheet(cls.previous_style)

    def setUp(self):
        self.nav = SectionNavigator('Test sections')
        self.emitted = []
        self.nav.currentChanged.connect(self.emitted.append)
        self.panels = [QLabel(name) for name in ('p0', 'p1', 'p2')]
        self.nav.add_group('A')
        self.nav.addTab(self.panels[0], 'One')
        self.nav.addTab(self.panels[1], 'Two')
        self.nav.add_group('B')
        self.nav.addTab(self.panels[2], 'Three')
        self.nav.resize(700, 500)
        self.nav.show()
        QTest.qWait(20)

    def tearDown(self):
        self.nav.close()
        self.nav.deleteLater()
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def test_tab_widget_compatible_api(self):
        nav = self.nav
        self.assertEqual(nav.count(), 3)
        self.assertEqual(nav.tabText(2), 'Three')
        self.assertEqual(nav.indexOf(self.panels[1]), 1)
        self.assertEqual(nav.indexOf(QLabel('absent')), -1)
        self.assertIsNone(nav.widget(5))
        self.assertEqual(self.emitted, [0])  # first panel selected on add, like QTabWidget
        nav.setCurrentWidget(self.panels[2])
        self.assertEqual(nav.currentIndex(), 2)
        self.assertIs(nav.currentWidget(), self.panels[2])
        self.assertIs(nav.stack.currentWidget(), self.panels[2])
        self.assertEqual(self.emitted[-1], 2)
        self.assertEqual(nav.accessibleName(), 'Test sections')

    def test_heading_click_changes_nothing(self):
        heading = self.nav.section_list.item(0)
        self.assertEqual(heading.text(), 'A')
        before = list(self.emitted)
        rect = self.nav.section_list.visualItemRect(heading)
        QTest.mouseClick(self.nav.section_list.viewport(), Qt.MouseButton.LeftButton, pos=rect.center())
        self.assertEqual(self.nav.currentIndex(), 0)
        self.assertEqual(self.emitted, before)

    def test_click_on_panel_row_selects_it(self):
        row = self.nav.section_list.item(4)
        self.assertEqual(row.text(), 'Three')
        rect = self.nav.section_list.visualItemRect(row)
        QTest.mouseClick(self.nav.section_list.viewport(), Qt.MouseButton.LeftButton, pos=rect.center())
        self.assertEqual(self.nav.currentIndex(), 2)

    def test_arrow_keys_skip_headings(self):
        self.nav.show_section('Two')
        self.nav.section_list.setFocus()
        QTest.keyClick(self.nav.section_list, Qt.Key.Key_Down)
        self.assertEqual(self.nav.tabText(self.nav.currentIndex()), 'Three')
        QTest.keyClick(self.nav.section_list, Qt.Key.Key_Up)
        self.assertEqual(self.nav.tabText(self.nav.currentIndex()), 'Two')

    def test_show_section_by_name_and_unknown_name(self):
        self.nav.show_section('Three')
        self.nav.show_section('One')
        self.assertEqual(self.nav.currentIndex(), 0)
        with self.assertRaisesRegex(ValueError, 'One'):
            self.nav.show_section('Nope')

    def test_long_titles_have_tooltips_and_fit(self):
        title = 'A very long section title that will not fit in the list width'
        self.assertEqual(len(title), 61)
        self.nav.addTab(QLabel('long'), title)
        QTest.qWait(20)
        row = self.nav.section_list.item(self.nav.section_list.count() - 1)
        self.assertEqual(row.toolTip(), title)
        self.assertEqual(self.nav.section_list.horizontalScrollBar().maximum(), 0)

    def test_all_sections_visible_without_internal_scroll(self):
        nav = SectionNavigator('Eleven')
        for group, names in (('G1', 4), ('G2', 3), ('G3', 4)):
            nav.add_group(group)
            for index in range(names):
                nav.addTab(QLabel(f'{group}-{index}'), f'{group} section {index}')
        nav.resize(900, 200)
        nav.show()
        QTest.qWait(20)
        self.assertEqual(nav.count(), 11)
        self.assertEqual(nav.section_list.verticalScrollBar().maximum(), 0)
        self.assertGreaterEqual(nav.height(), nav.section_list.minimumHeight())
        nav.close()

    def test_remove_tab_keeps_identity_navigation(self):
        nav = self.nav
        nav.setCurrentWidget(self.panels[2])
        nav.removeTab(nav.indexOf(self.panels[0]))
        self.assertEqual([nav.tabText(i) for i in range(nav.count())], ['Two', 'Three'])
        self.assertIs(nav.currentWidget(), self.panels[2])
        self.assertEqual(nav.currentIndex(), 1)
        nav.addTab(self.panels[0], 'One')
        nav.setCurrentWidget(self.panels[0])
        self.assertEqual(nav.currentIndex(), 2)
        self.assertIs(nav.stack.currentWidget(), self.panels[0])

    def test_navigator_works_in_a_narrow_window(self):
        self.nav.resize(420, 500)
        QTest.qWait(20)
        self.assertEqual(self.nav.section_list.horizontalScrollBar().maximum(), 0)
        self.assertLessEqual(self.nav.section_list.width(), 184)


    def test_compact_mode_swaps_the_list_for_a_picker_with_every_section(self):
        self.nav.set_compact(True)
        QTest.qWait(20)
        picker = self.nav.section_picker
        self.assertFalse(self.nav.section_list.isVisible())
        self.assertTrue(picker.isVisible())
        self.assertTrue(picker.accessibleName())
        self.assertEqual([picker.itemText(i) for i in range(picker.count())], ['A', 'One', 'Two', 'B', 'Three'])
        headings = [i for i in range(picker.count()) if not picker.model().item(i).isEnabled()]
        self.assertEqual([picker.itemText(i) for i in headings], ['A', 'B'])
        picker.setCurrentIndex(4)
        self.assertIs(self.nav.currentWidget(), self.panels[2])
        self.assertEqual(self.emitted[-1], 2)
        self.nav.setCurrentIndex(1)
        self.assertEqual(picker.currentText(), 'Two')
        self.nav.set_compact(False)
        QTest.qWait(20)
        self.assertTrue(self.nav.section_list.isVisible())
        self.assertFalse(picker.isVisible())

    def test_picker_follows_removed_sections(self):
        self.nav.removeTab(0)
        picker = self.nav.section_picker
        self.assertEqual([picker.itemText(i) for i in range(picker.count())], ['A', 'Two', 'B', 'Three'])
        self.assertEqual(picker.currentText(), 'Two')


if __name__ == '__main__':
    unittest.main()
