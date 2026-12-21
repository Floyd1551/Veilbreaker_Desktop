"""Field-planning workflows preserve calculated provenance from search to survey."""
import copy
import json
import os
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtWidgets import QApplication, QWidget

from veilbreaker.core import AppConfig
from veilbreaker.field_tools import REGISTRY, calculate, format_snapshot
from veilbreaker.rf_tools_ui import RFToolsDialog
from veilbreaker.survey import create_survey, export_session, read_session
from veilbreaker.survey_calculations import attach_calculation, validate_snapshot
from veilbreaker.toolbox_ui import ToolboxPage
from veilbreaker.tool_registry import build_registry, search_registry


NEW_TOOLS = ('rf_loss_stack', 'sinr_margin', 'doppler_shift', 'power_density',
             'propagation_delay', 'optical_attenuator')


class PlanningWorkbenchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def require_tool(self, key):
        self.assertTrue(key in REGISTRY, 'New planning calculator must be reachable through the shared dispatcher: ' + key)
        return REGISTRY[key]

    def test_all_planning_routes_are_searchable_in_the_correct_category(self):
        records = build_registry()
        for key in NEW_TOOLS:
            with self.subTest(tool=key):
                tool = self.require_tool(key)
                matches = search_registry(records, tool.title)
                record = next((r for r in matches if r.record_id == 'calculator:' + key), None)
                self.assertIsNotNone(record)
                expected = 'Networking' if key == 'propagation_delay' else 'Fiber & Power' if key == 'optical_attenuator' else 'RF'
                self.assertEqual(record.category, expected)
        self.assertTrue(any(r.kind == 'reference' for r in search_registry(records, 'attenuator', 'References')))
        self.assertTrue(any(r.kind == 'reference' for r in search_registry(records, 'Doppler', 'References')))

    def test_each_tool_displays_exports_and_clears_its_schematic(self):
        with tempfile.TemporaryDirectory() as folder:
            dialog = RFToolsDialog(preset_path=Path(folder) / 'presets.json')
            try:
                for key in NEW_TOOLS:
                    with self.subTest(tool=key):
                        self.require_tool(key)
                        dialog.selector.setCurrentIndex(dialog.selector.findData(key))
                        dialog.run_calculation()
                        self.assertIsNotNone(dialog.snapshot)
                        self.assertEqual(dialog.snapshot['tool_id'], key)
                        self.assertEqual(dialog.snapshot['kind'], 'calculated estimate')
                        self.assertEqual(dialog.result.toPlainText(), format_snapshot(dialog.snapshot))
                        self.assertEqual(dialog.planning_diagram.data['kind'], key)
                        self.assertFalse(dialog.planning_diagram.isHidden())
                        self.assertTrue(dialog.diagram.isHidden())
                        self.assertTrue(dialog.flow_diagram.isHidden())
                        self.assertTrue(dialog.planning_diagram.accessibleDescription())
                        dialog.copy_result()
                        self.assertEqual(self.app.clipboard().text(), format_snapshot(dialog.snapshot))
                        target = Path(folder) / (key + '.json')
                        with patch('veilbreaker.rf_tools_ui.QFileDialog.getSaveFileName', return_value=(str(target), 'JSON snapshot (*.json)')):
                            dialog.save_result()
                        saved = json.loads(target.read_text(encoding='utf-8'))
                        self.assertEqual(validate_snapshot(saved), saved)
                        next(iter(dialog.inputs.values())).setText('nan')
                        self.assertIsNone(dialog.snapshot)
                        self.assertIsNone(dialog.planning_diagram.data)
                        self.assertFalse(dialog.save_button.isEnabled())
                        dialog.run_calculation()
                        self.assertIsNone(dialog.snapshot)
                        self.assertTrue(dialog.planning_diagram.isHidden())
            finally:
                dialog.close()

    def test_open_tool_and_reference_tabs_keep_inputs_independent(self):
        self.require_tool('sinr_margin')
        self.require_tool('optical_attenuator')
        with tempfile.TemporaryDirectory() as folder:
            parent = QWidget()
            parent.config = AppConfig(data_dir=folder)
            page = ToolboxPage(parent)
            try:
                page.open_record_tab('calculator:sinr_margin')
                signal = page.workspace_tabs.currentWidget()
                signal.inputs['signal'].setText('-73')
                signal.run_calculation()
                original = copy.deepcopy(signal.snapshot)
                page.open_record_tab('calculator:optical_attenuator')
                optical = page.workspace_tabs.currentWidget()
                optical.run_calculation()
                self.assertIsNot(signal, optical)
                reference = next(r for r in page.records if r.kind == 'reference' and 'attenuator' in r.title.casefold())
                page.open_record_tab(reference.record_id)
                self.assertIn('attenuat', page.workspace_tabs.currentWidget().body.toPlainText().casefold())
                page.global_search.setText('Doppler')
                page.open_record_tab('calculator:sinr_margin')
                self.assertIs(page.workspace_tabs.currentWidget(), signal)
                self.assertEqual(signal.inputs['signal'].text(), '-73')
                self.assertEqual(signal.snapshot, original)
                self.assertEqual(optical.snapshot['tool_id'], 'optical_attenuator')
            finally:
                page.close()
                parent.close()
                self.app.processEvents()

    def test_saved_inputs_reopen_without_becoming_a_saved_measurement(self):
        self.require_tool('propagation_delay')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'presets.json'
            dialog = RFToolsDialog(preset_path=path)
            try:
                dialog.selector.setCurrentIndex(dialog.selector.findData('propagation_delay'))
                dialog.inputs['length'].setText('299.792458')
                dialog.inputs['velocity_factor'].setText('1')
                self.assertTrue(dialog.save_current_preset('Known cable transit', 'Operator-entered length'))
            finally:
                dialog.close()
            reopened = RFToolsDialog(preset_path=path)
            try:
                reopened.selector.setCurrentIndex(reopened.selector.findData('propagation_delay'))
                reopened.load_selected_preset()
                self.assertEqual(float(reopened.inputs['length'].text()), 299.792458)
                self.assertIsNone(reopened.snapshot)
                self.assertFalse(reopened.copy_button.isEnabled())
                reopened.run_calculation()
                self.assertAlmostEqual(reopened.snapshot['outputs']['One-way propagation delay (µs)'], 1)
                self.assertEqual(reopened.snapshot['kind'], 'calculated estimate')
            finally:
                reopened.close()

    def test_survey_exports_new_calculations_separately_from_measurements(self):
        for key in NEW_TOOLS:
            self.require_tool(key)
        with tempfile.TemporaryDirectory() as folder:
            cfg = AppConfig(data_dir=folder)
            made = create_survey(cfg, 'Planning assumptions', [{'label': 'Donor path'}])
            path = made['survey_path']
            run = made['survey']['steps'][0]['run_id']
            for key in NEW_TOOLS:
                snapshot = calculate(key, {field.key: field.default for field in REGISTRY[key].fields})
                attach_calculation(cfg, path, snapshot, run_id=run, notes='Entered assumptions: ' + key)
                bad = copy.deepcopy(snapshot)
                first = next(iter(bad['outputs']))
                bad['outputs'][first] += 1
                with self.assertRaises(ValueError):
                    validate_snapshot(bad)
            reopened = read_session(cfg, path)
            self.assertEqual(len(reopened['calculations']), 6)
            self.assertEqual(reopened['steps'][0]['metrics'], {})
            old = calculate('fspl', {'frequency': 5800, 'distance': 2})
            self.assertEqual(validate_snapshot(old), old)
            with zipfile.ZipFile(export_session(cfg, path)) as archive:
                rows = json.loads(archive.read('calculations.json'))['calculations']
                self.assertEqual({r['snapshot']['tool_id'] for r in rows}, set(NEW_TOOLS))
                report = archive.read('survey_report.html').decode('utf-8')
                self.assertIn('not measured evidence', report)
                self.assertIn('Entered assumptions: optical_attenuator', report)


if __name__ == '__main__':
    unittest.main()
