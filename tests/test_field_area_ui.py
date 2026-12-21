"""Saved survey-area controls retain operator settings and checked provenance."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtWidgets import QApplication
from veilbreaker.core import AppConfig
from veilbreaker.area_coverage import area_preview
from veilbreaker.regional_packs_ui import RegionalPacksDialog


class FieldAreaUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.config = AppConfig(data_dir=self.temp.name)
        self.dialog = RegionalPacksDialog(None, self.config)

    def tearDown(self):
        self.dialog.close()
        self.app.processEvents()
        self.temp.cleanup()

    def save_checked_area(self):
        self.dialog.coverage_bounds.setText('-87.123456789, 34.3, -86.2, 35.2')
        self.dialog.coverage_verify_map.setChecked(True)
        bounds, options = self.dialog.area_settings()
        snapshot = area_preview(bounds, [], [], Path(self.temp.name) / 'refs')
        snapshot['check_options'] = options
        self.dialog.job_ready({'coverage': snapshot})
        with patch('veilbreaker.field_area_ui.QInputDialog.getText', return_value=('Warehouse', True)):
            self.dialog.area_profiles.save_new()
        return snapshot

    def test_reopen_restores_exact_settings_and_saved_check_without_job(self):
        snapshot = self.save_checked_area()
        self.dialog.close()
        self.dialog = RegionalPacksDialog(None, self.config)
        panel = self.dialog.area_profiles
        self.assertEqual(panel.selector.count(), 1)
        with patch.object(self.dialog, 'start_job') as start:
            panel.load_selected()
            start.assert_not_called()
        self.assertEqual(self.dialog.area_settings()[0], snapshot['bounds'])
        self.assertTrue(self.dialog.coverage_verify_map.isChecked())
        self.assertEqual(self.dialog.coverage_result, snapshot)
        self.assertIn(snapshot['checked_utc'], self.dialog.coverage_notice.text())
        self.assertIn('Saved check', self.dialog.coverage_notice.text())
        self.assertEqual(self.dialog.coverage_table.rowCount(), 4)
        self.assertTrue(self.dialog.coverage_save.isEnabled())
        target = Path(self.temp.name) / 'restored.html'
        with patch('veilbreaker.regional_packs_ui.QFileDialog.getSaveFileName', return_value=(str(target), 'HTML')):
            self.dialog.save_coverage_report()
        self.assertIn(snapshot['checked_utc'], target.read_text(encoding='utf-8'))

    def test_editing_settings_clears_check_before_updating_saved_area(self):
        self.save_checked_area()
        self.dialog.coverage_bounds.setText('-87, 34, -86, 35')
        self.assertIsNone(self.dialog.coverage_result)
        self.assertFalse(self.dialog.coverage_save.isEnabled())
        self.dialog.area_profiles.update_selected()
        row = self.dialog.area_profiles.store.list()[0]
        self.assertIsNone(row['snapshot'])
        self.assertEqual(row['bounds'], [-87, 34, -86, 35])

    def test_invalid_area_is_not_saved_and_failed_update_preserves_record(self):
        self.dialog.coverage_bounds.setText('invalid')
        with patch('veilbreaker.field_area_ui.QInputDialog.getText', return_value=('Bad', True)):
            self.dialog.area_profiles.save_new()
        self.assertEqual(self.dialog.area_profiles.store.list(), [])
        self.save_checked_area()
        panel = self.dialog.area_profiles
        old = panel.store.list()[0]
        panel.store.save('New name', old['bounds'], old['options'], old['snapshot'],
                         area_id=old['area_id'], expected_revision=old['revision'])
        panel.update_selected()
        self.assertEqual(panel.store.list()[0]['name'], 'New name')
        self.assertIn('changed', self.dialog.status.text().lower())

    def test_saved_controls_are_disabled_during_area_checks(self):
        self.save_checked_area()
        self.dialog.set_busy(True)
        self.assertFalse(self.dialog.area_profiles.isEnabled())
        self.dialog.set_busy(False)
        self.assertTrue(self.dialog.area_profiles.isEnabled())

    def test_failed_nested_snapshot_load_preserves_current_area_and_report(self):
        previous = self.save_checked_area()
        panel = self.dialog.area_profiles
        loaded = panel.loaded
        selected = panel.selector.currentData()
        settings = self.dialog.area_settings()
        notice = self.dialog.coverage_notice.text()
        details = self.dialog.coverage_details.toPlainText()
        search_bounds = self.dialog.bounds.text()
        bad = area_preview([-88, 33, -87, 34], [], [], Path(self.temp.name) / 'refs')
        bad['check_options'] = settings[1]
        bad['terrain']['sample'] = {'status': 'sampled'}
        saved = panel.store.save('Unreadable check', bad['bounds'], settings[1], bad)
        panel.refresh(saved['area_id'])
        with patch.object(self.dialog, 'start_job') as start:
            panel.load_selected()
            start.assert_not_called()
        self.assertIn('Could not load area', self.dialog.status.text())
        self.assertIs(panel.loaded, loaded)
        self.assertEqual(panel.selector.currentData(), selected)
        self.assertEqual(self.dialog.area_settings(), settings)
        self.assertEqual(self.dialog.bounds.text(), search_bounds)
        self.assertIs(self.dialog.coverage_result, previous)
        self.assertEqual(self.dialog.coverage_notice.text(), notice)
        self.assertEqual(self.dialog.coverage_details.toPlainText(), details)
        self.assertTrue(self.dialog.coverage_save.isEnabled())

    def test_loading_fresh_revision_refreshes_renamed_profile_label(self):
        self.save_checked_area()
        panel = self.dialog.area_profiles
        previous = panel.loaded
        updated = panel.store.save('Renamed in another window', previous['bounds'],
            previous['options'], previous['snapshot'], area_id=previous['area_id'],
            expected_revision=previous['revision'])
        panel.load_selected()
        self.assertEqual(panel.selector.currentText(), updated['name'])
        self.assertEqual(panel.loaded['revision'], updated['revision'])


if __name__ == '__main__':
    unittest.main()
