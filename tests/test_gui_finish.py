"""Layout and finish checks for the desktop shell (GUI overhaul, December 2026)."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import re
import tempfile
import unittest
from pathlib import Path

from PySide6.QtCore import QEvent, QPoint
from PySide6.QtWidgets import QApplication, QLabel, QLineEdit, QPushButton, QTabWidget
from PySide6.QtTest import QTest

from veilbreaker import core
from veilbreaker.gui import MainWindow, STYLE, WORKSPACES, RESULT_GROUPS, CONFIGURATION_GROUPS


class GuiFinishBase(unittest.TestCase):
    size = (1440, 900)

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.previous_style = cls.app.styleSheet()
        # setStyleSheet re-polishes every live widget even for an identical sheet; skip no-ops.
        if cls.previous_style != STYLE:
            cls.app.setStyleSheet(STYLE)

    @classmethod
    def tearDownClass(cls):
        # Leave the shared QApplication as found so later test modules see their own state.
        if cls.app.styleSheet() != cls.previous_style:
            cls.app.setStyleSheet(cls.previous_style)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.window = MainWindow(core.AppConfig(data_dir=self.temp.name))
        self.window.error = lambda *args: None
        self.window.resize(*self.size)
        self.window.show()
        QTest.qWait(50)

    def tearDown(self):
        # Destroy the window so later modules do not pay for its widgets.
        self.window.close()
        self.window.deleteLater()
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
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

    def test_style_themes_tab_scroll_buttons(self):
        # A full tab bar scrolls; its arrows must be visible on the dark theme
        # and the default tear mark must not draw over the first label.
        self.assertIn('QTabBar::tear', STYLE)
        for arrow in ('left', 'right'):
            rule = STYLE[STYLE.index(f'QTabBar QToolButton::{arrow}-arrow'):].split('}', 1)[0]
            match = re.search(r'url\(([^)]+)\)', rule)
            self.assertIsNotNone(match, f'{arrow} arrow has no image')
            self.assertTrue(Path(match.group(1)).is_file(), f'{arrow} arrow image is missing')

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



class InvestigateSectionTests(GuiFinishBase):
    def names(self):
        tabs = self.window.tabs
        return [tabs.tabText(i) for i in range(tabs.count())]

    def test_result_sections_follow_groups(self):
        expected = [name for _group, names in RESULT_GROUPS for name in names]
        self.assertEqual(len(expected), 16)
        self.assertEqual(self.names(), expected)
        investigate = self.window.pages.widget(1)
        self.assertFalse([t for t in investigate.findChildren(QTabWidget)])

    def test_ctrl_f_on_investigate_opens_metrics_filter(self):
        self.window.show_workspace('Investigate')
        self.window.show_result('Summary')
        self.window.focus_search()
        QTest.qWait(20)
        self.assertEqual(self.window.tabs.tabText(self.window.tabs.currentIndex()), 'Metrics')
        # focusWidget is the child that gets focus whenever the window is active; hasFocus
        # also depends on the window manager activating the window (not so under bare xvfb).
        self.assertIs(self.window.focusWidget(), self.window.metric_search)

    def test_workflow_steps_are_a_flat_guide(self):
        strip = self.window.workflow_strip
        separators = [w for w in strip.findChildren(QLabel) if w.text() == '›']
        self.assertEqual(len(separators), 3)
        self.assertEqual(strip.findChildren(QPushButton), [])
        rule = STYLE[STYLE.index('QLabel#workflowStep'):].split('}', 1)[0]
        self.assertNotIn('border:', rule)

    def test_table_headers_elide_instead_of_clipping(self):
        from PySide6.QtCore import Qt
        header = self.window.metrics.horizontalHeader()
        self.assertEqual(header.textElideMode(), Qt.TextElideMode.ElideRight)
        self.assertTrue(header.defaultAlignment() & Qt.AlignmentFlag.AlignLeft)

    def test_unknown_result_name_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Summary'):
            self.window.show_result('Nope')


class InvestigateCompactTests(GuiFinishBase):
    size = (1280, 720)

    def test_every_result_section_reachable_at_1280x720(self):
        self.window.show_workspace('Investigate')
        QTest.qWait(30)
        tabs = self.window.tabs
        self.assertEqual(tabs.section_list.verticalScrollBar().maximum(), 0)
        for _group, names in RESULT_GROUPS:
            for name in names:
                self.window.show_result(name)
                self.assertEqual(tabs.tabText(tabs.currentIndex()), name)



PINNED_TOOLS = ['Browse', 'Calculators', 'Networking', 'Wi-Fi channels', 'Cellular channels',
                'Signal guide', 'References && charts']


class ToolsBrowserTests(GuiFinishBase):
    def page(self):
        self.window.show_workspace('Tools')
        QTest.qWait(30)
        return self.window.toolbox_page

    def test_tools_has_no_nested_tab_layer(self):
        page = self.page()
        self.assertEqual(page.PINNED_TAB_COUNT, 7)
        self.assertEqual(page.findChildren(QTabWidget), [page.workspace_tabs])
        tabs = page.workspace_tabs
        self.assertEqual([tabs.tabText(i) for i in range(7)], PINNED_TOOLS)

    def test_calculated_result_is_in_view_after_calculate(self):
        # The value and its limitations must not hide behind the chart in the
        # output scroll area at the default window size.
        page = self.page()
        page.open_record_tab('calculator:fspl')
        panel = page.workspace_tabs.currentWidget()
        panel.run_calculation()
        QTest.qWait(50)
        self.assertFalse(panel.chart.isHidden())
        visible = panel.result.visibleRegion().boundingRect().height()
        self.assertGreaterEqual(visible, 80, 'result text is scrolled out of view')

    def test_calculated_result_is_in_view_in_short_windows(self):
        # 1280x720 at 100% and 125% Windows scaling (1024x576 logical): the Tools
        # page itself scrolls, so Calculate must bring the result into the page's
        # view as well as the output area's.
        for size in ((1280, 720), (1024, 576)):
            for tool in ('fspl', 'link_budget'):
                with self.subTest(size=size, tool=tool):
                    self.window.resize(*size)
                    page = self.page()
                    page.open_record_tab(f'calculator:{tool}')
                    panel = page.workspace_tabs.currentWidget()
                    QTest.qWait(30)
                    panel.run_calculation()
                    QTest.qWait(50)
                    visible = panel.result.visibleRegion().boundingRect().height()
                    self.assertGreaterEqual(visible, 80, 'result text is scrolled out of view')

    def test_tab_labels_stay_whole_in_narrow_windows(self):
        # 1280x720 at 125% scaling is 1024x576 logical. Opening a calculator must
        # not cut every pinned label short; the bar scrolls instead.
        self.window.resize(1024, 576)
        page = self.page()
        page.open_record_tab('calculator:link_budget')
        QTest.qWait(50)
        bar = page.workspace_tabs.tabBar()
        for index in range(bar.count()):
            with self.subTest(tab=bar.tabText(index)):
                # tabSizeHint is the width the whole label and its padding need.
                self.assertGreaterEqual(bar.tabRect(index).width(), bar.tabSizeHint(index).width())
        current = bar.tabRect(bar.currentIndex())
        self.assertTrue(bar.rect().contains(current), 'the opened calculator tab is scrolled out of the bar')

    def test_pinned_tabs_cannot_close(self):
        page = self.page()
        for index in range(7):
            page.close_workspace_tab(index)
        self.assertEqual(page.workspace_tabs.count(), 7)
        bar = page.workspace_tabs.tabBar()
        for index in range(7):
            self.assertIsNone(bar.tabButton(index, bar.ButtonPosition.RightSide))

    def test_browse_grid_uses_page_height(self):
        page = self.page()
        self.assertIs(page.workspace_tabs.currentWidget(), page.browse)
        self.assertTrue(page.browse.isAncestorOf(page.discovery))
        self.assertGreaterEqual(page.discovery.height(), 400)

    def test_search_returns_to_browse_and_keeps_open_tabs(self):
        page = self.page()
        page.open_record_tab('calculator:fspl')
        self.assertEqual(page.workspace_tabs.count(), 8)
        page.global_search.setText('fresnel')
        self.assertIs(page.workspace_tabs.currentWidget(), page.browse)
        self.assertEqual(page.workspace_tabs.count(), 8)

    def test_activate_record_selects_pinned_tool(self):
        page = self.page()
        for record_id, panel in (('calculator:fspl', page.calculators), ('inspector:subnet', page.network_panel),
                                 ('planner:wifi_channels', page.wifi_planner), ('inspector:cell_channel', page.cell_channel),
                                 ('inspector:signal_guide', page.signal_guide)):
            with self.subTest(record=record_id):
                page.activate_record(record_id)
                self.assertIs(page.workspace_tabs.currentWidget(), panel)


class CompactSectionTests(GuiFinishBase):
    size = (760, 640)

    def test_section_lists_become_pickers_below_the_sidebar_breakpoint(self):
        for navigator in (self.window.tabs, self.window.configuration_tabs):
            with self.subTest(navigator=navigator.accessibleName()):
                # Pages other than the current one are hidden, so check each widget's own flag.
                self.assertTrue(navigator.section_list.isHidden())
                self.assertFalse(navigator.section_picker.isHidden())
        self.window.resize(1280, 900)
        QTest.qWait(30)
        for navigator in (self.window.tabs, self.window.configuration_tabs):
            self.assertFalse(navigator.section_list.isHidden())
            self.assertTrue(navigator.section_picker.isHidden())

    def test_compact_configuration_does_not_clip(self):
        self.window.show_workspace('Configuration')
        for name in [n for _g, names in CONFIGURATION_GROUPS for n in names]:
            with self.subTest(section=name):
                self.window.configuration_tabs.show_section(name)
                QTest.qWait(20)
                self.assertEqual(self.window.pages.currentWidget().horizontalScrollBar().maximum(), 0)


class ToolsCompactTests(GuiFinishBase):
    size = (1280, 720)

    def test_pinned_tabs_fit_at_1280(self):
        self.window.show_workspace('Tools')
        QTest.qWait(30)
        bar = self.window.toolbox_page.workspace_tabs.tabBar()
        self.assertLessEqual(bar.tabRect(6).right(), bar.width())

    def test_styled_tools_page_fits_laptop_height_after_calculation(self):
        # Same check as test_visual_toolbox, under the application stylesheet.
        from veilbreaker.toolbox_ui import ToolboxPage
        page = ToolboxPage()
        try:
            page.resize(760, 650)
            page.open_record_tab('calculator:polarization')
            panel = page.workspace_tabs.currentWidget()
            panel.inputs['angle'].setText('45')
            panel.run_calculation()
            self.assertIsNotNone(panel.chart.data)
            page.show()
            self.app.processEvents()
            self.assertFalse(panel.chart.isHidden())
            self.assertLessEqual(page.height(), 900)
        finally:
            page.close()
            page.deleteLater()
            QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)



class ConfigurationSectionTests(GuiFinishBase):
    def test_configuration_sections_flat(self):
        tabs = self.window.configuration_tabs
        expected = [name for _group, names in CONFIGURATION_GROUPS for name in names]
        self.assertEqual(expected, ['Network', 'Cellular', 'Starlink', 'Spectrum receivers', 'GPS', 'Instruments', 'RF receiver', 'Wireless survey', 'Readiness', 'Offline data', 'Hardware catalog'])
        self.assertEqual([tabs.tabText(i) for i in range(tabs.count())], expected)
        self.assertEqual(self.window.pages.widget(4).findChildren(QTabWidget), [])
        self.assertFalse(hasattr(self.window, 'settings_tabs'))

    def test_connection_save_bar_follows_section(self):
        self.window.show_configuration('Starlink')
        QTest.qWait(20)
        self.assertEqual(self.window.current_workspace(), 'Configuration')
        self.assertTrue(self.window.connection_actions.isVisible())
        self.window.show_configuration('Readiness')
        QTest.qWait(20)
        self.assertFalse(self.window.connection_actions.isVisible())

    def test_readiness_points_to_configuration(self):
        self.window.show_configuration('Readiness')
        QTest.qWait(20)
        panel = self.window.configuration_tabs.currentWidget()
        texts = [w.text() for w in panel.findChildren(QLabel) if w.isVisible()]
        self.assertFalse([t for t in texts if 'in Settings' in t])
        edit = [b for b in panel.findChildren(QPushButton) if b.text() == 'Edit connections']
        self.assertEqual(len(edit), 1)
        edit[0].click()
        tabs = self.window.configuration_tabs
        self.assertEqual(tabs.tabText(tabs.currentIndex()), 'Network')

    def test_user_facing_text_does_not_send_operators_to_settings_for_connections(self):
        from veilbreaker import followup, readiness
        import inspect
        for module in (followup, readiness):
            self.assertNotIn('in Settings', inspect.getsource(module), module.__name__)

    def test_advanced_json_collapsed_but_unchanged(self):
        import json
        self.window.show_workspace('Settings')
        QTest.qWait(20)
        self.assertFalse(self.window.config_editor.isVisible())
        self.window.advanced_json_toggle.click()
        QTest.qWait(20)
        self.assertTrue(self.window.config_editor.isVisible())
        self.assertEqual(json.loads(self.window.config_editor.toPlainText()), self.window.config.to_dict())

    def test_unknown_configuration_name_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Network'):
            self.window.show_configuration('Connections')


if __name__ == '__main__':
    unittest.main()
