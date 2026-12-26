"""1.0 review wave 3 (GUI): each test failed before its fix. See docs/qualification/1.0-review-2026-12-25.md."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtWidgets import QApplication  # noqa: E402

from veilbreaker import core  # noqa: E402

APP = QApplication.instance() or QApplication([])
TOOLS = Path(__file__).resolve().parents[1] / 'tools'


class ScreenshotSizes(unittest.TestCase):
    """G-8: a 125% check renders the logical size a Windows user really gets."""

    def test_logical_client_size(self):
        sys.path.insert(0, str(TOOLS))
        import gui_screenshots
        self.assertEqual(gui_screenshots.logical_client_size(1280, 720, 1.25), (1024, 496))
        self.assertEqual(gui_screenshots.logical_client_size(1366, 768, 1.25), (1093, 534))
        self.assertEqual(gui_screenshots.logical_client_size(1920, 1080, 1.0), (1920, 1000))



ROOT = Path(__file__).resolve().parents[1]


def use_style():
    from veilbreaker.gui import STYLE
    # Restyling repolishes every live widget, so only set it once per process.
    if APP.styleSheet() != STYLE:
        APP.setStyleSheet(STYLE)


def dispose(window):
    """Close and really delete a window, so later tests do not repolish leftovers."""
    from PySide6.QtCore import QEvent
    window.close()
    window.deleteLater()
    APP.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    APP.processEvents()


class WindowCase(unittest.TestCase):
    def setUp(self):
        from veilbreaker.gui import MainWindow
        use_style()
        self.temp = tempfile.TemporaryDirectory()
        self.config = core.AppConfig(data_dir=self.temp.name)
        self.window = MainWindow(self.config)
        self.errors = []
        self.window.error = self.errors.append

    def tearDown(self):
        dispose(self.window)
        self.temp.cleanup()

    def column(self, table, index):
        return [table.item(r, index).text() for r in range(table.rowCount())]

    def header(self, table):
        return [table.horizontalHeaderItem(c).text() for c in range(table.columnCount())]


class ResultTables(WindowCase):
    def test_hypotheses_are_readable_and_scores_are_not_probabilities(self):
        """G-1"""
        self.window.show_demo()
        table = self.window.hypotheses
        self.assertTrue(table.rowCount())
        self.assertIn('Heuristic score', self.header(table))
        self.assertTrue(all(text.endswith(' / 100') for text in self.column(table, 1)), self.column(table, 1))
        self.assertTrue(all(text[:1].isupper() for text in self.column(table, 2)), self.column(table, 2))
        evidence = '\n'.join(self.column(table, 3))
        self.assertNotIn('Direction.', evidence)
        self.assertTrue(evidence.startswith(('Supports:', 'Contradicts:')), evidence[:40])

    def test_metrics_have_title_unit_and_source(self):
        """G-17"""
        self.window.show_demo()
        table = self.window.metrics
        self.assertEqual(self.header(table)[:3], ['Measurement', 'Value', 'Unit'])
        titles = self.column(table, 0)
        row = titles.index('Latency')
        self.assertEqual(table.item(row, 2).text(), 'ms')
        self.assertIn('latency_ms', table.item(row, 0).toolTip())
        self.window.metric_search.setText('latency_ms')
        self.assertFalse(table.isRowHidden(row))

    def test_demo_cannot_open_an_empty_map(self):
        """G-21"""
        self.window.show_demo()
        self.assertFalse(self.window.map_button.isEnabled())

    def test_window_title(self):
        """G-23"""
        from veilbreaker import __version__
        self.assertEqual(self.window.windowTitle(), f'Veilbreaker Desktop {__version__}')



class CloseDuringTask(WindowCase):
    """G-2: closing while a diagnostic or survey runs asks first."""

    class Process:
        def waitForFinished(self, ms):
            return True

    def close_with(self, answer):
        from PySide6.QtGui import QCloseEvent
        from PySide6.QtWidgets import QMessageBox
        self.window.process = self.Process()
        cancelled = []
        event = QCloseEvent()
        with patch.object(QMessageBox, 'question', return_value=answer) as asked, \
                patch.object(self.window, 'cancel_task', side_effect=lambda: cancelled.append(True)):
            self.window.closeEvent(event)
        self.window.process = None
        return asked.called, event.isAccepted(), cancelled

    def test_keep_running(self):
        from PySide6.QtWidgets import QMessageBox
        asked, accepted, cancelled = self.close_with(QMessageBox.No)
        self.assertTrue(asked)
        self.assertFalse(accepted)
        self.assertEqual(cancelled, [])

    def test_cancel_and_close(self):
        from PySide6.QtWidgets import QMessageBox
        asked, accepted, cancelled = self.close_with(QMessageBox.Yes)
        self.assertTrue(asked)
        self.assertTrue(accepted)
        self.assertEqual(cancelled, [True])



class ConnectionSaveKeepsWirelessEdits(WindowCase):
    """G-3: saving connection settings keeps, and reports, unsaved Wireless survey edits."""

    def test_wireless_edit_counts_as_unsaved_and_is_saved(self):
        destination = Path(self.temp.name) / 'settings.json'
        wireless = self.window.wireless_settings
        wireless.threshold.setValue(17.5)
        self.assertIn('Unsaved', self.window.settings_feedback.text())
        self.window.network_fields['dns_test_host'].setText('test.example')
        with patch('veilbreaker.core.default_config_path', return_value=destination):
            self.window.save_network_settings()
        saved = json.loads(destination.read_text(encoding='utf-8'))
        self.assertEqual(saved['wireless']['threshold_db'], 17.5)
        self.assertEqual(saved['dns_test_host'], 'test.example')
        self.assertEqual(wireless.threshold.value(), 17.5)
        self.assertIn('match', self.window.settings_feedback.text())

    def test_wireless_save_keeps_connection_edits(self):
        destination = Path(self.temp.name) / 'settings.json'
        self.window.network_fields['dns_test_host'].setText('other.example')
        self.window.wireless_settings.threshold.setValue(12.0)
        with patch('veilbreaker.core.default_config_path', return_value=destination):
            self.window.save_wireless_settings()
        saved = json.loads(destination.read_text(encoding='utf-8'))
        self.assertEqual(saved['wireless']['threshold_db'], 12.0)
        self.assertEqual(saved['dns_test_host'], 'other.example')
        self.assertEqual(self.errors, [])



class EvidenceUtilityResults(WindowCase):
    """G-4: Verify and Recover report on the Evidence page in words, not raw JSON elsewhere."""

    def show(self, action, result):
        self.window.show_workspace('Evidence')
        self.window.show_tool_result(action, result)
        return self.window.evidence_result.text()

    def test_failed_verification_is_visible_on_evidence(self):
        text = self.show('verify', {'text': json.dumps({'status': 'failed', 'message': 'Integrity mismatch: report.json'}),
                                    'returncode': 1})
        self.assertIn('failed verification', text)
        self.assertIn('Integrity mismatch: report.json', text)
        self.assertFalse(self.window.evidence_result.isHidden())
        self.assertEqual(self.window.current_workspace(), 'Evidence')

    def test_verified_and_recovered(self):
        self.assertIn('Verified', self.show('verify', {'text': json.dumps({'status': 'verified', 'message': 'All 9 files match.'}),
                                                       'returncode': 0}))
        text = self.show('recover', {'text': json.dumps({'recovered': [{'run_id': 'r1'}], 'notes': ['x: unreadable']}),
                                     'returncode': True})
        self.assertIn('Recovered 1 interrupted capture', text)
        self.assertIn('x: unreadable', text)
        self.assertIn('No interrupted captures', self.show('recover', {'text': json.dumps({'recovered': [], 'notes': []}),
                                                                       'returncode': False}))



# 1280x720 at 125%, less the taskbar and title bar (tools/gui_screenshots.py).
SMALL = (1024, 496)


class WindowsFitSmallScreens(unittest.TestCase):
    """G-5, G-11: the map and fixed-size dialogs fit 1280x720 at 125% and the offscreen screen."""

    def assertFits(self, widget):
        hint = widget.minimumSizeHint()
        self.assertLessEqual(hint.width(), SMALL[0], hint)
        self.assertLessEqual(hint.height(), SMALL[1], hint)
        available = widget.screen().availableGeometry()
        self.assertLessEqual(widget.width(), available.width())
        self.assertLessEqual(widget.height(), available.height())

    def test_map_window(self):
        from veilbreaker.map_ui import MapWindow
        from veilbreaker.map_data import build_map_data
        with tempfile.TemporaryDirectory() as folder:
            window = MapWindow(None, build_map_data([]), lambda _: None, enable_web=False, restore_pack=False,
                               config=core.AppConfig(data_dir=folder))
            try:
                self.assertFits(window)
            finally:
                window.close()

    def test_cell_reference_dialog(self):
        from veilbreaker.cell_reference_ui import CellReferenceDialog
        with tempfile.TemporaryDirectory() as folder:
            dialog = CellReferenceDialog(None, core.AppConfig(data_dir=folder))
            try:
                self.assertFits(dialog)
            finally:
                dialog.close()

    def test_fit_to_screen(self):
        from PySide6.QtWidgets import QDialog
        from veilbreaker.widgets import fit_to_screen
        dialog = QDialog()
        fit_to_screen(dialog, 5000, 5000)
        available = dialog.screen().availableGeometry()
        self.assertLess(dialog.width(), available.width())
        self.assertLess(dialog.height(), available.height())
        fit_to_screen(dialog, 300, 200)
        self.assertEqual((dialog.width(), dialog.height()), (300, 200))



class CompactLayout(WindowCase):
    """G-6, G-7: short windows drop the sidebar footer, and Run stays near the top of Investigate."""

    def test_sidebar_footer_hides_on_short_windows(self):
        self.window.show()
        self.window.resize(1300, 534)
        APP.processEvents()
        self.assertTrue(self.window.sidebar.isVisible())
        self.assertFalse(self.window.sidebar_footer.isVisible())
        self.window.resize(1300, 900)
        APP.processEvents()
        self.assertTrue(self.window.sidebar_footer.isVisible())
        # Transparent, so the footer does not draw a darker box on the sidebar.
        self.assertEqual(self.window.sidebar_footer.objectName(), 'surfaceContainer')

    def test_run_is_near_the_top_with_setup_expanded_or_collapsed(self):
        self.window.show()
        self.window.resize(*SMALL)
        self.window.show_workspace('Investigate')
        for expanded in (True, False):
            self.window.show_setup.setChecked(expanded)
            APP.processEvents()
            self.assertTrue(self.window.run_button.isVisible())
            page = self.window.pages.currentWidget().widget()
            top = self.window.run_button.mapTo(page, self.window.run_button.rect().topLeft()).y()
            self.assertLess(top, 200, f'expanded={expanded}')
            self.assertIn('Runs:', self.window.run_button.toolTip())



class MapCatalogInDataFolder(unittest.TestCase):
    """G-9: the map catalog lives in the data folder; the Outpost Relay copy is migrated, never deleted."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / 'data'
        self.legacy = Path(self.temp.name) / 'Outpost Relay' / 'Veilbreaker' / 'map-catalog.json'

    def tearDown(self):
        self.temp.cleanup()

    def test_copies_legacy_catalog_once_and_keeps_it(self):
        from veilbreaker.map_catalog import catalog_path
        self.legacy.parent.mkdir(parents=True)
        self.legacy.write_text('[{"path": "C:/maps/conus.pmtiles"}]', encoding='utf-8')
        target = catalog_path(self.root, legacy=self.legacy)
        self.assertEqual(target, self.root / 'map-catalog.json')
        self.assertEqual(json.loads(target.read_text(encoding='utf-8'))[0]['path'], 'C:/maps/conus.pmtiles')
        self.assertTrue(self.legacy.is_file())
        # A catalog already in the data folder is never overwritten by the old one.
        target.write_text('[]', encoding='utf-8')
        catalog_path(self.root, legacy=self.legacy)
        self.assertEqual(target.read_text(encoding='utf-8'), '[]')

    def test_no_legacy_catalog(self):
        from veilbreaker.map_catalog import catalog_path
        target = catalog_path(self.root, legacy=self.legacy)
        self.assertFalse(target.exists())
        self.assertTrue(self.root.is_dir())

    def test_legacy_location_is_outpost_relay_under_generic_data(self):
        from veilbreaker.map_catalog import legacy_catalog_path
        self.assertEqual(legacy_catalog_path().parts[-3:], ('Outpost Relay', 'Veilbreaker', 'map-catalog.json'))

    def test_map_window_and_coverage_use_the_data_folder(self):
        from veilbreaker.map_ui import MapWindow
        from veilbreaker.map_data import build_map_data
        config = core.AppConfig(data_dir=str(self.root))
        with patch('veilbreaker.map_catalog.legacy_catalog_path', return_value=self.legacy):
            window = MapWindow(None, build_map_data([]), lambda _: None, enable_web=False, restore_pack=False, config=config)
        try:
            # config.root is resolved (on Windows that expands 8.3 names such as RUNNER~1).
            self.assertEqual(window.catalog.path, config.root / 'map-catalog.json')
        finally:
            window.close()
        source = (ROOT / 'src' / 'veilbreaker' / 'regional_packs_ui.py').read_text(encoding='utf-8')
        self.assertNotIn('AppLocalDataLocation', source)

    def test_outpost_relay_names_are_gone(self):
        self.assertNotIn('setOrganizationName', (ROOT / 'src' / 'veilbreaker' / 'gui.py').read_text(encoding='utf-8'))
        iss = (ROOT / 'installer' / 'Veilbreaker.iss').read_text(encoding='utf-8')
        self.assertNotIn('OutpostRelay', iss)
        self.assertIn('AppUserModelID: "Veilbreaker.Desktop"', iss)



class BusyConfiguration(WindowCase):
    """G-10: while a task runs, Configuration stays browsable; only start and save controls lock."""

    def test_only_start_and_save_controls_lock(self):
        from PySide6.QtWidgets import QPushButton
        self.window.set_busy(True)
        try:
            page = self.window.pages.widget(4)
            self.assertTrue(page.isEnabled())
            self.assertTrue(self.window.configuration_tabs.isEnabled())
            buttons = {b.text(): b for b in page.findChildren(QPushButton)}
            self.assertTrue(buttons['Cancel running task'].isEnabled())
            for text in ('Save connection settings', 'Reload saved settings', 'Check readiness', 'Engine self-test',
                         'Discover receivers', 'Capture selected preset', 'Save wireless survey settings'):
                self.assertFalse(buttons[text].isEnabled(), text)
        finally:
            self.window.set_busy(False)
        self.assertTrue(buttons['Check readiness'].isEnabled())
        self.assertTrue(buttons['Save connection settings'].isEnabled())



class PaletteCoverage(WindowCase):
    """G-12: Ctrl+K finds Instruments, Wireless survey and the Investigate result sections."""

    def results(self, query):
        from veilbreaker.command_palette import CommandPalette
        palette = CommandPalette(self.window)
        palette.search.setText(query)
        found = [palette.results.item(i).text() for i in range(palette.results.count())]
        return palette, found

    def test_finds_instruments_and_wireless_configuration(self):
        self.assertIn('Instruments connection settings  ·  Configuration', self.results('radar')[1])
        self.assertIn('Wireless survey  ·  Configuration', self.results('bluetooth threshold')[1])

    def test_opens_an_investigate_result_section(self):
        palette, found = self.results('band activity')
        self.assertIn('Band activity  ·  Investigate result', found)
        palette.results.setCurrentRow(found.index('Band activity  ·  Investigate result'))
        palette.activate_current()
        self.assertEqual(self.window.current_workspace(), 'Investigate')
        self.assertEqual(self.window.tabs.tabText(self.window.tabs.currentIndex()), 'Band activity')



class PrimaryButtonIcons(WindowCase):
    """G-13, G-14: icons on teal primary buttons are dark, and every primary button uses #primary."""

    def test_dark_variant_for_every_icon(self):
        from veilbreaker.ui_icons import ASSETS, ICON_NAMES, PRIMARY_ICON_COLOR, ui_icon
        for name in ICON_NAMES:
            light = (ASSETS / 'icons' / f'{name}.svg').read_text(encoding='utf-8')
            dark = (ASSETS / 'icons' / f'{name}-dark.svg').read_text(encoding='utf-8')
            self.assertEqual(dark, light.replace('#67DCE9', PRIMARY_ICON_COLOR), name)
            self.assertFalse(ui_icon(name, on_primary=True).isNull())

    def test_primary_buttons_use_dark_icons(self):
        from PySide6.QtWidgets import QPushButton
        from veilbreaker.ui_icons import icon_key
        for widget in self.window.findChildren(QPushButton):
            if widget.objectName() == 'primary' and not widget.icon().isNull():
                self.assertTrue(icon_key(widget).endswith('-dark'), widget.text())
        self.assertEqual(icon_key(self.window.run_button), 'investigate-dark')

    def test_no_primary_button_alias(self):
        self.assertNotIn("'primaryButton'", (ROOT / 'src' / 'veilbreaker' / 'wireless_survey_ui.py').read_text(encoding='utf-8'))
        self.assertEqual(self.window.wireless_settings.save_button.objectName(), 'primary')



class SpinBoxStyle(WindowCase):
    """G-15: decimal spin boxes (busy and occupancy thresholds) get the same style as whole-number ones."""

    def test_style_targets_every_spin_box(self):
        from veilbreaker.gui import STYLE
        for rule in ('QAbstractSpinBox { padding', 'QAbstractSpinBox::up-button', 'QAbstractSpinBox::up-arrow',
                     'QAbstractSpinBox::down-arrow', 'QAbstractSpinBox:focus'):
            self.assertIn(rule, STYLE)
        self.assertNotIn('QSpinBox::', STYLE)

    def test_decimal_spin_box_editor_is_flat(self):
        from PySide6.QtWidgets import QDoubleSpinBox
        spins = self.window.findChildren(QDoubleSpinBox)
        self.assertIn(self.window.wireless_settings.threshold, spins)
        for spin in spins:
            self.assertIn('border: none', spin.lineEdit().styleSheet())



class CurrentLocationNames(WindowCase):
    """G-16: labels name the places where the controls now live."""

    def texts(self, widget):
        from PySide6.QtWidgets import QCheckBox, QLabel
        return [w.text() for w in widget.findChildren(QLabel) + widget.findChildren(QCheckBox)]

    def test_rf_receiver_note_and_survey_preset(self):
        texts = ' '.join(self.texts(self.window))
        self.assertNotIn('diagnostic SDR sweeps use Settings', texts)
        self.assertIn('diagnostic SDR sweeps use Configuration › Spectrum receivers', texts)
        self.assertNotIn('Use Tools receive preset', texts)
        self.assertEqual(self.window.survey_page.preset.text(), 'Use the Configuration › RF receiver preset for SDR steps')



class OverviewPage(WindowCase):
    """G-18: the page is called Overview, its cards show recorded values, and actions are not repeated."""

    def save_run(self, metrics):
        store = core.VeilbreakerStore(self.config.db_path)
        try:
            store.db.execute('INSERT INTO runs VALUES (?,?,?,?,?,?,?,?)',
                             ('run-1', '2026-12-01T00:00:00Z', 'Roof', 'field_validation', json.dumps(metrics), '{}', None, None))
            store.db.commit()
        finally:
            store.close()
        self.window.refresh_history()
        return self.window.overview_panel.card_values

    def test_title_and_single_spectrum_action(self):
        from PySide6.QtWidgets import QLabel, QPushButton
        overview = self.window.overview_panel
        titles = [w.text() for w in overview.findChildren(QLabel) if w.objectName() == 'title']
        self.assertEqual(titles, ['Overview'])
        self.assertEqual([b.text() for b in overview.findChildren(QPushButton)].count('Spectrum inspector'), 1)

    def test_satellite_and_spectrum_cards_show_recorded_values(self):
        cards = self.save_run({'satellite_latency_ms': 41.5, 'satellite_obstructed_pct': 2,
                               'sdr_lte700_median_db': -60.0, 'sdr_lte700_peak_excess_db': 18.5,
                               'sdr_ism915_median_db': -70.0, 'sdr_ism915_peak_excess_db': 7})
        self.assertIn('Latency  41.5 ms', cards['satellite'].text())
        self.assertIn('Obstructed  2 %', cards['satellite'].text())
        self.assertIn('Ranges swept  2', cards['spectrum'].text())
        self.assertIn('Strongest peak  18.5 dB above median (relative)', cards['spectrum'].text())

    def test_missing_satellite_and_spectrum_say_so(self):
        cards = self.save_run({'latency_ms': 12})
        self.assertEqual(cards['satellite'].text(), 'No saved measurement')
        self.assertEqual(cards['spectrum'].text(), 'No saved measurement')

    def test_non_finite_spectrum_values_are_ignored(self):
        cards = self.save_run({'sdr_x_median_db': 'loud', 'sdr_x_peak_excess_db': None, 'satellite_latency_ms': True})
        self.assertEqual(cards['spectrum'].text(), 'No saved measurement')
        self.assertEqual(cards['satellite'].text(), 'No saved measurement')



class MenusAndMnemonics(WindowCase):
    """G-19, G-24: menus have mnemonics, the Help menu has useful items, the spectrum ± buttons are named."""

    def menu(self, title):
        menus = {a.text().replace('&', ''): a.menu() for a in self.window.menuBar().actions()}
        return menus[title]

    def test_menu_mnemonics(self):
        self.assertEqual([a.text() for a in self.window.menuBar().actions()], ['&Navigate', '&Help'])
        letters = [a.text().split('&', 1)[1][0].lower() for a in self.menu('Help').actions() if '&' in a.text()]
        self.assertEqual(len(letters), len(set(letters)))
        self.assertEqual(self.window.run_button.text(), '&Run diagnostic')

    def test_help_menu_items(self):
        from PySide6.QtWidgets import QMessageBox
        items = {a.text().replace('&', ''): a for a in self.menu('Help').actions() if not a.isSeparator()}
        self.assertEqual(list(items), ['Keyboard shortcuts', 'User guide', 'Third-party notices', 'Open data folder',
                                       'About Veilbreaker'])
        items['Keyboard shortcuts'].trigger()
        text = self.window.shortcuts_box.text() + self.window.shortcuts_box.informativeText()
        for shortcut in ('Ctrl+K', 'Ctrl+F', 'Alt+1'):
            self.assertIn(shortcut, text)
        self.window.shortcuts_box.close()
        opened = []
        with patch('veilbreaker.gui.QDesktopServices.openUrl', side_effect=lambda url: opened.append(url.toLocalFile()) or True):
            items['Open data folder'].trigger()
            items['User guide'].trigger()
        self.assertEqual(Path(opened[0]), self.config.root)
        self.assertEqual(Path(opened[1]).name, 'README.md')
        with patch('veilbreaker.gui.application_folder', return_value=Path(self.temp.name)):
            items['Third-party notices'].trigger()
        self.assertIn('installed', self.errors[-1])

    def test_spectrum_zoom_buttons_are_named(self):
        from PySide6.QtWidgets import QPushButton
        named = {b.text(): b.accessibleName() for b in self.window.spectrum_panel.findChildren(QPushButton)}
        self.assertEqual(named['+'], 'Zoom in on the spectrum')
        self.assertEqual(named['−'], 'Zoom out on the spectrum')



class FindOnCurrentPage(WindowCase):
    """G-20: Ctrl+F focuses the current page's own search; pages without one open Search Veilbreaker."""

    def test_each_page_focuses_its_own_search(self):
        self.window.show()
        expected = {'Evidence': self.window.history_search, 'Surveys': self.window.survey_page.session_search,
                    'Tools': self.window.toolbox_page.global_search, 'Investigate': self.window.metric_search}
        for name, field in expected.items():
            self.window.show_workspace(name)
            self.window.focus_search()
            APP.processEvents()
            self.assertEqual(self.window.current_workspace(), name)
            self.assertIs(self.window.focusWidget(), field, name)
            self.assertTrue(field.isVisible(), name)

    def test_pages_without_search_open_the_palette(self):
        self.window.show()
        for name in ('Overview', 'Configuration', 'Settings'):
            self.window.show_workspace(name)
            self.window.focus_search()
            self.assertEqual(self.window.current_workspace(), name)
            self.assertTrue(self.window.command_palette.isVisible(), name)
            self.window.command_palette.close()



def ui_icon_pixmap_null(name):
    from veilbreaker.ui_icons import ui_icon
    return ui_icon(name).pixmap(22, 22).isNull()


class SetupCardAndWording(WindowCase):
    """G-22: no dark band in the setup card, a Bluetooth icon, and Evidence calls a saved item a run."""

    def test_action_panels_are_transparent(self):
        from veilbreaker.gui import STYLE
        rule = 'QWidget#diagnosticCollectionActions, QWidget#diagnosticInputActions { background: transparent; }'
        self.assertIn(rule, STYLE)

    def test_bluetooth_has_its_own_icon(self):
        from veilbreaker.ui_icons import ICON_NAMES, ASSETS
        self.assertIn('bluetooth', ICON_NAMES)
        self.assertTrue((ASSETS / 'icons' / 'bluetooth.svg').is_file())
        self.assertEqual(self.window.flags['ble_scan'].property('iconKey'), 'bluetooth')
        self.assertEqual(self.window.flags['wifi_scan'].property('iconKey'), 'wifi')
        self.assertFalse(ui_icon_pixmap_null('bluetooth'))

    def test_evidence_says_run(self):
        self.assertEqual(self.window.history_delete.text(), 'Delete selected run')
        source = (ROOT / 'src' / 'veilbreaker' / 'gui.py').read_text(encoding='utf-8')
        self.assertIn("'Delete saved run?'", source)
        self.assertIn("'Run is referenced by '", source)



class RememberedWindow(unittest.TestCase):
    """G-25: window size and the last workspace come back next time; a damaged state file is ignored."""

    def setUp(self):
        use_style()
        self.temp = tempfile.TemporaryDirectory()
        self.config = core.AppConfig(data_dir=self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def window(self):
        from veilbreaker.gui import MainWindow
        window = MainWindow(self.config)
        window.error = lambda message: None
        return window

    def test_size_and_workspace_are_restored(self):
        first = self.window()
        first.show()
        first.resize(781, 555)
        first.show_workspace('Surveys')
        APP.processEvents()
        dispose(first)
        state = json.loads((self.config.root / 'desktop-window.json').read_text(encoding='utf-8'))
        self.assertEqual(state['workspace'], 'Surveys')
        second = self.window()
        try:
            self.assertEqual(second.current_workspace(), 'Surveys')
            self.assertEqual((second.width(), second.height()), (781, 555))
        finally:
            dispose(second)

    def test_size_from_a_larger_screen_is_fitted_to_this_one(self):
        first = self.window()
        first.show()
        first.resize(1900, 1000)
        APP.processEvents()
        dispose(first)
        second = self.window()
        try:
            available = second.screen().availableGeometry()
            self.assertLessEqual(second.width(), available.width())
            self.assertLessEqual(second.height(), available.height())
        finally:
            dispose(second)

    def test_damaged_or_unknown_state_is_ignored(self):
        path = self.config.root / 'desktop-window.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        for text in ('{broken', json.dumps({'workspace': 'Nowhere', 'geometry': 'not base64!'}), json.dumps([1])):
            path.write_text(text, encoding='utf-8')
            window = self.window()
            try:
                self.assertEqual(window.current_workspace(), 'Overview')
            finally:
                dispose(window)



class SurveyBuilderShowsSelection(WindowCase):
    """G-26: the builder shows the tests, site and scenario new points will use, and links to change them."""

    def test_summary_follows_investigate_controls(self):
        survey = self.window.survey_page
        for box in self.window.flags.values():
            box.setChecked(False)
        self.window.flags['wifi_scan'].setChecked(True)
        self.window.site.setText('North roof')
        text = survey.selection_summary.text()
        self.assertIn(self.window.flags['wifi_scan'].text(), text)
        self.assertNotIn(self.window.flags['ble_scan'].text(), text)
        self.assertIn('Site: North roof', text)
        self.assertIn('Scenario: ' + self.window.scenario.currentText(), text)
        self.window.flags['ble_scan'].setChecked(True)
        self.assertIn(self.window.flags['ble_scan'].text(), survey.selection_summary.text())

    def test_change_opens_investigate_setup(self):
        survey = self.window.survey_page
        self.window.show_setup.setChecked(False)
        survey.change_selection_button.click()
        self.assertEqual(self.window.current_workspace(), 'Investigate')
        self.assertTrue(self.window.show_setup.isChecked())

    def test_no_selected_tests_says_so(self):
        for box in self.window.flags.values():
            box.setChecked(False)
        self.assertIn('host and link snapshot only', self.window.survey_page.selection_summary.text())


if __name__ == '__main__':
    unittest.main()
