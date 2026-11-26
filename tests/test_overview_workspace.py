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
        self.assertEqual(self.window.tabs.currentIndex(), 6)
        buttons['Explore demo'].click()
        self.assertEqual(self.window.nav.currentRow(), 1)
        self.assertIsNotNone(self.window.payload)


if __name__ == '__main__':
    unittest.main()
