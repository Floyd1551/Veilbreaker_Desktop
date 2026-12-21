"""The command center shows only actual saved evidence."""
import json
import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtWidgets import QApplication, QPushButton

from veilbreaker import core
from veilbreaker.gui import MainWindow
from veilbreaker.overview_ui import _latest_metrics


class OverviewWorkspaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.config = core.AppConfig(data_dir=self.temp.name)
        self.window = MainWindow(self.config)

    def tearDown(self):
        self.window.close()
        self.app.processEvents()
        self.temp.cleanup()

    def test_empty_state_does_not_claim_hardware_or_measurements(self):
        overview = self.window.overview_panel
        self.assertEqual(overview.task_state.text(), 'Idle · no collection running')
        self.assertEqual(overview.card_values['network'].text(), 'No saved measurement')
        self.assertEqual(overview.card_values['wifi'].text(), 'No saved measurement')
        self.assertIn('No diagnostic saved', overview.latest_time.text())
        self.assertFalse(overview.card_values['network'].accessibleName())
        self.assertFalse(overview.task_state.accessibleName())
        self.assertFalse(overview.storage_state.accessibleName())

    def test_wifi_uses_a_renderable_domain_icon(self):
        from veilbreaker.ui_icons import ui_icon
        self.assertFalse(ui_icon('wifi').pixmap(24, 24).isNull())

    def test_latest_run_is_independent_of_history_search(self):
        store = core.VeilbreakerStore(self.config.db_path)
        try:
            store.db.execute('INSERT INTO runs VALUES (?,?,?,?,?,?,?,?)',
                ('run-one', '2026-11-01T00:00:00Z', 'Field site', 'field_validation',
                 json.dumps({'latency_ms': 18, 'rsrp': -96}), json.dumps({'status': 'complete'}), None, None))
            store.db.commit()
        finally:
            store.close()
        self.window.history_search.setText('not a matching test')
        self.window.refresh_history()
        overview = self.window.overview_panel
        self.assertIn('18 ms', overview.card_values['network'].text())
        self.assertIn('-96 dBm', overview.card_values['cellular'].text())
        self.assertEqual(overview.card_values['wifi'].text(), 'No saved measurement')
        self.assertEqual(overview.recent.rowCount(), 1)
        self.assertEqual(overview.recent.item(0, 1).text(), 'Field site')
        self.assertIn('2026-11-01', overview.latest_time.text())

    def test_invalid_and_nonfinite_values_are_not_rendered_as_measurements(self):
        self.assertEqual(_latest_metrics({'metrics_json': '{broken'}), {})
        self.assertEqual(_latest_metrics({'metrics_json': json.dumps({'latency_ms': True, 'rsrp': float('nan')})}), {})
        self.assertEqual(_latest_metrics({'metrics_json': json.dumps({'latency_ms': 10 ** 500})}), {})
        self.window.overview_panel.update_task(True)
        self.assertIn('in progress', self.window.overview_panel.task_state.text())
        self.window.overview_panel.update_task(False)
        self.assertIn('Idle', self.window.overview_panel.task_state.text())

    def test_workspace_storage_is_measured_and_handles_unavailable(self):
        from collections import namedtuple
        Usage = namedtuple('Usage', ['total', 'used', 'free'])
        with patch('veilbreaker.overview_ui.shutil.disk_usage', return_value=Usage(100, 20, 2 * 1024 ** 3)):
            self.window.overview_panel.refresh()
            self.assertEqual(self.window.overview_panel.storage_state.text(), 'Storage free  2.0 GiB')
        with patch('veilbreaker.overview_ui.shutil.disk_usage', side_effect=OSError('unavailable')):
            self.window.overview_panel.refresh()
            self.assertEqual(self.window.overview_panel.storage_state.text(), 'Storage unavailable')

    def test_saved_phone_metrics_keep_their_source_label(self):
        store = core.VeilbreakerStore(self.config.db_path)
        try:
            store.db.execute('INSERT INTO runs VALUES (?,?,?,?,?,?,?,?)',
                ('run-phone', '2026-11-02T00:00:00Z', 'Site', 'field_validation',
                 json.dumps({'phone_nr_rsrp': -88, 'live_phone_lte_rsrp': -101}), '{}', None, None))
            store.db.commit()
        finally:
            store.close()
        self.window.overview_panel.refresh()
        value = self.window.overview_panel.card_values['cellular'].text()
        self.assertIn('Phone NR SS-RSRP  -88 dBm', value)
        self.assertIn('USB LTE RSRP  -101 dBm', value)

    def test_primary_actions_open_the_existing_workspaces(self):
        buttons = {button.text(): button for button in self.window.overview_panel.findChildren(QPushButton)}
        for title, destination in (('New investigation', 1), ('View evidence', 2), ('Site surveys', 3)):
            with self.subTest(title=title):
                buttons[title].click()
                self.assertEqual(self.window.nav.currentRow(), destination)
        buttons['Spectrum inspector'].click()
        self.assertEqual(self.window.nav.currentRow(), 1)
        self.assertIs(self.window.tabs.currentWidget(), self.window.spectrum_panel)
        buttons['Explore demo'].click()
        self.assertEqual(self.window.nav.currentRow(), 1)
        self.assertIsNotNone(self.window.payload)

    def test_quick_links_open_their_targets(self):
        window = self.window
        links = window.overview_panel.quick_links
        tools = window.toolbox_page.workspace_tabs
        self.assertEqual(set(links), {'Field calculators', 'Spectrum inspector', 'Cellular channels',
                                      'Readiness check', 'Offline data packs', 'Evidence history'})
        with patch.object(window, 'start_job') as start_job:
            for title, workspace, check in (
                ('Field calculators', 'Tools', lambda: self.assertIs(tools.currentWidget(), window.toolbox_page.calculators)),
                ('Spectrum inspector', 'Investigate', lambda: self.assertIs(window.tabs.currentWidget(), window.spectrum_panel)),
                ('Cellular channels', 'Tools', lambda: self.assertEqual(tools.tabText(tools.currentIndex()), 'Cellular channels')),
                ('Readiness check', 'Configuration', lambda: self.assertEqual(
                    window.configuration_tabs.tabText(window.configuration_tabs.currentIndex()), 'Readiness')),
                ('Offline data packs', 'Configuration', lambda: self.assertEqual(
                    window.configuration_tabs.tabText(window.configuration_tabs.currentIndex()), 'Offline data')),
                ('Evidence history', 'Evidence', lambda: None),
            ):
                with self.subTest(title=title):
                    window.show_workspace('Overview')
                    links[title].click()
                    self.assertEqual(window.nav.currentItem().text(), workspace)
                    check()
            start_job.assert_not_called()

    def test_recent_evidence_opens_selected_run_independent_of_history_filter(self):
        store = core.VeilbreakerStore(self.config.db_path)
        try:
            store.db.execute('INSERT INTO runs VALUES (?,?,?,?,?,?,?,?)',
                ('recent-run', '2026-11-03T00:00:00Z', 'Site', 'field_validation', '{}', '{}', None, None))
            store.db.commit()
        finally:
            store.close()
        self.window.history_search.setText('another site')
        overview = self.window.overview_panel
        overview.refresh()
        self.assertFalse(overview.open_recent_button.isEnabled())
        overview.recent.selectRow(0)
        self.assertTrue(overview.open_recent_button.isEnabled())
        with patch.object(self.window, 'open_map_run') as open_run:
            overview.open_recent_button.click()
            open_run.assert_called_once_with('recent-run')

    def test_spectrum_shortcut_finds_tab_after_tabs_are_reordered(self):
        tabs = self.window.tabs
        spectrum = self.window.spectrum_panel
        tabs.removeTab(tabs.indexOf(spectrum))
        tabs.addTab(spectrum, 'Spectrum')
        self.window.overview_panel._open_spectrum()
        self.assertIs(tabs.currentWidget(), spectrum)

    def test_recent_evidence_reports_corrupt_run_without_crashing(self):
        store = core.VeilbreakerStore(self.config.db_path)
        try:
            store.db.execute('INSERT INTO runs VALUES (?,?,?,?,?,?,?,?)',
                ('bad-run', '2026-11-03T00:00:00Z', 'Site', 'field_validation', '{invalid', '{}', None, None))
            store.db.commit()
        finally:
            store.close()
        overview = self.window.overview_panel
        overview.refresh()
        overview.recent.selectRow(0)
        with patch.object(self.window, 'error') as error:
            overview.open_recent_button.click()
            error.assert_called_once()
            self.assertIn('could not be opened', error.call_args.args[0])

    def test_history_reports_corrupt_run_and_does_not_open_trashed_selection(self):
        from veilbreaker.library import trash_run
        store = core.VeilbreakerStore(self.config.db_path)
        try:
            store.db.execute('INSERT INTO runs VALUES (?,?,?,?,?,?,?,?)',
                ('bad-history', '2026-11-03T00:00:00Z', 'Site', 'field_validation', '{invalid', '{}', None, None))
            store.db.commit()
        finally:
            store.close()
        self.window.refresh_history()
        self.window.history.selectRow(0)
        with patch.object(self.window, 'error') as error:
            self.window.open_history()
            self.assertIn('could not be opened', error.call_args.args[0])
            trash_run(self.config, 'bad-history')
            self.window.open_history()
            self.assertIn('Trash', error.call_args.args[0])
            self.assertIsNone(self.window.payload)

    def test_history_and_startup_tolerate_non_object_saved_json(self):
        from pathlib import Path
        shapes = ('[]', 'null', '42', '"invalid object"')
        store = core.VeilbreakerStore(self.config.db_path)
        try:
            for index, raw in enumerate(shapes):
                folder = Path(self.temp.name) / f'artifacts-{index}'
                folder.mkdir()
                (folder / 'collection.json').write_text(raw, encoding='utf-8')
                store.db.execute('INSERT INTO runs VALUES (?,?,?,?,?,?,?,?)',
                    (f'invalid-{index}', '2026-11-03T00:00:00Z', 'Site',
                     'field_validation', '{}', raw, str(folder), None))
            store.db.commit()
        finally:
            store.close()
        self.window.refresh_history()
        self.assertEqual(self.window.history.rowCount(), len(shapes))
        for row in range(self.window.history.rowCount()):
            self.assertEqual(self.window.history.item(row, 4).text(), 'Unavailable')
            self.assertEqual(self.window.history.item(row, 5).text(), 'Unavailable')
        fresh = MainWindow(self.config)
        try:
            self.assertEqual(fresh.history.rowCount(), len(shapes))
        finally:
            fresh.close()

    def test_bad_nested_evidence_restores_previously_displayed_run(self):
        self.window.show_demo()
        previous = self.window.payload
        previous_caption = self.window.result_caption.text()
        previous_summary = self.window.summary.toPlainText()
        previous_metrics = self.window.metrics.rowCount()
        report = dict(previous['report'], normalized_metrics=[])
        row = {'run_id': 'bad-nested', 'site_id': 'Another site',
               'metrics_json': '{}', 'report_json': json.dumps(report)}
        with patch.object(self.window, 'error') as error:
            self.window.display_saved_run(row)
            error.assert_called_once()
        self.assertIs(self.window.payload, previous)
        self.assertEqual(self.window.result_caption.text(), previous_caption)
        self.assertEqual(self.window.summary.toPlainText(), previous_summary)
        self.assertEqual(self.window.metrics.rowCount(), previous_metrics)

    def test_bad_first_run_clears_only_results_and_preserves_prepared_inputs(self):
        from pathlib import Path
        from veilbreaker.jobs import demo_payload
        self.window.android_input = {'capture_id': 'prepared-input'}
        self.window.metric_search.setText('latency')
        (Path(self.temp.name) / 'sdr_summaries.json').write_text('[{}]', encoding='utf-8')
        row = {'run_id': 'bad-sweep', 'site_id': 'Field', 'artifact_dir': self.temp.name,
               'metrics_json': '{}', 'report_json': json.dumps(demo_payload()['report'])}
        with patch.object(self.window, 'error') as error:
            self.window.display_saved_run(row)
            error.assert_called_once()
        self.assertIsNone(self.window.payload)
        self.assertFalse(self.window.sweep_selector.signalsBlocked())
        self.assertEqual(self.window.findings.rowCount(), 0)
        self.assertEqual(self.window.android_input['capture_id'], 'prepared-input')
        self.assertEqual(self.window.metric_search.text(), 'latency')


if __name__ == '__main__':
    unittest.main()
