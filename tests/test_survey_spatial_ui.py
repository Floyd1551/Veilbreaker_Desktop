import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import tempfile
import copy
import json
import uuid
from pathlib import Path
import unittest
from unittest.mock import patch
from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import QImage, QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox, QGraphicsEllipseItem, QGraphicsRectItem, QPushButton
from veilbreaker.core import AppConfig
from veilbreaker.survey import create_survey
from veilbreaker.survey_spatial import import_floor, load_spatial, save_placement
from veilbreaker.survey_spatial_ui import SpatialDialog, FloorCanvas


class SpatialUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_dialog_fits_720_pixel_screen_with_production_style(self):
        """The production stylesheet, not the unstyled default, determines the real layout."""
        from veilbreaker.gui import STYLE
        previous_sheet, previous_style = self.app.styleSheet(), self.app.style().name()
        self.app.setStyle('Fusion')
        self.app.setStyleSheet(STYLE)
        try:
            with tempfile.TemporaryDirectory() as folder:
                cfg = AppConfig(data_dir=folder)
                made = create_survey(cfg, 'Indoor', [{'label': 'Lobby'}, {'label': 'Hall'}])
                path = made['survey_path']
                image = QImage(200, 100, QImage.Format.Format_RGB32)
                image.fill(QColor('white'))
                source = Path(folder) / 'floor.png'
                image.save(str(source))
                floor = import_floor(cfg, path, source, 'Floor 1')
                for step in made['survey']['steps']:
                    save_placement(cfg, path, step['run_id'], {'kind': 'floor', 'floor_id': floor, 'x': .25, 'y': .5})
                session = copy.deepcopy(made['survey'])
                for step, value in zip(session['steps'], (-110, -80)):
                    step['metrics'] = {'rsrp': value}
                with patch('veilbreaker.survey_spatial_ui.read_session', return_value=session):
                    dialog = SpatialDialog(None, cfg, path)
                try:
                    dialog.metric_selector.setCurrentIndex(dialog.metric_selector.findData('rsrp'))
                    dialog.surface.setCurrentIndex(dialog.surface.findData(floor))
                    dialog.cell_row.show()
                    dialog.integrity_warning.setText('Mobile evidence unavailable or invalid. ' * 4)
                    dialog.resize(900, 680)
                    dialog.show()
                    QTest.qWait(30)
                    self.assertLessEqual(dialog.minimumSizeHint().height(), 720)
                    self.assertLessEqual(dialog.height(), 720)
                    self.assertGreaterEqual(dialog.canvas.height(), 280)
                    for button in (dialog.save_button, dialog.clear_button):
                        self.assertTrue(button.isVisible())
                        bottom = button.mapTo(dialog, button.rect().bottomLeft()).y()
                        self.assertLessEqual(bottom, dialog.height())
                    for control in (dialog.point, dialog.surface, dialog.metric_selector, dialog.cell_selector,
                                    dialog.source_filter, dialog.calibrate_button):
                        dialog.controls_scroll.ensureWidgetVisible(control)
                        QTest.qWait(5)
                        viewport = dialog.controls_scroll.viewport()
                        top_left = control.mapTo(viewport, control.rect().topLeft())
                        self.assertTrue(viewport.rect().contains(top_left), control.accessibleName() or control.text())
                finally:
                    dialog.close()
        finally:
            self.app.setStyleSheet(previous_sheet)
            self.app.setStyle(previous_style)

    def test_refresh_revalidates_sources_and_preserves_healthy_point_selection(self):
        from veilbreaker.survey_mobile_evidence import attach_mobile_survey
        with tempfile.TemporaryDirectory() as folder:
            cfg = AppConfig(data_dir=folder)
            path = create_survey(cfg, 'Indoor', [{'label': 'Desktop point'}])['survey_path']
            capture = json.loads(Path('examples/android-cellular-v1.json').read_text(encoding='utf-8'))
            keys = []
            for index in range(2):
                phone = copy.deepcopy(capture); phone['capture_id'] = str(uuid.uuid4())
                mobile = {'format':'veilbreaker.mobile.survey', 'schema_version':1, 'survey_id':str(uuid.uuid4()),
                          'name':f'Phone {index}', 'created_utc':phone['created_utc'], 'lifecycle':'open',
                          'points':[{'capture':phone, 'attached_utc':phone['created_utc']}]}
                source = Path(folder) / f'phone-{index}.json'
                source.write_text(json.dumps(mobile), encoding='utf-8')
                session = attach_mobile_survey(cfg, path, source)
                keys.append('mobile-' + session['mobile_sources'][-1]['sha256'] + '-1')
            image = QImage(200, 100, QImage.Format.Format_RGB32); image.fill(QColor('white'))
            source = Path(folder) / 'floor.png'; image.save(str(source))
            floor = import_floor(cfg, path, source, 'Floor 1')
            for index, key in enumerate(keys):
                save_placement(cfg, path, key, {'kind':'floor', 'floor_id':floor, 'x':.25 + index * .5, 'y':.5})
            dialog = SpatialDialog(None, cfg, path)
            try:
                dialog.point.setCurrentIndex(dialog.point.findData(keys[0]))
                self.assertEqual(dialog.surface.currentData(), floor)
                self.assertFalse(dialog.read_only)
                bad = Path(folder) / 'surveys' / 'mobile-evidence' / Path(path).stem / (session['mobile_sources'][1]['sha256'] + '.json')
                original = bad.read_bytes()
                bad.write_text('corrupt', encoding='utf-8')
                dialog.refresh()
                self.assertEqual(dialog.point.currentData(), keys[0])
                self.assertEqual(dialog.surface.currentData(), floor)
                self.assertEqual(dialog.point.findData(keys[1]), -1)
                self.assertIn('read-only', dialog.integrity_warning.text().lower())
                self.assertFalse(dialog.save_button.isEnabled())
                self.assertFalse(any(marker[3] == keys[1] for marker in dialog.canvas.marker_positions))
            finally:
                dialog.close()
            bad.write_bytes(original)
            dialog = SpatialDialog(None, cfg, path)
            try:
                dialog.point.setCurrentIndex(dialog.point.findData(keys[1]))
                bad.write_text('corrupt', encoding='utf-8')
                dialog.refresh()
                self.assertEqual(dialog.point.findData(keys[1]), -1)
                self.assertNotEqual(dialog.point.currentData(), keys[1])
                self.assertTrue(dialog.read_only)
                self.assertFalse(dialog.save_button.isEnabled())
            finally:
                dialog.close()

    def test_unavailable_mobile_source_keeps_other_points_visible_but_disables_edits(self):
        from veilbreaker.survey_mobile_evidence import attach_mobile_survey
        with tempfile.TemporaryDirectory() as folder:
            cfg = AppConfig(data_dir=folder)
            path = create_survey(cfg, 'Indoor', [{'label': 'Desktop point'}])['survey_path']
            capture = json.loads(Path('examples/android-cellular-v1.json').read_text(encoding='utf-8'))
            keys = []
            for index in range(2):
                phone = copy.deepcopy(capture); phone['capture_id'] = str(uuid.uuid4())
                survey = {'format': 'veilbreaker.mobile.survey', 'schema_version': 1,
                    'survey_id': str(uuid.uuid4()), 'name': f'Phone {index}',
                    'created_utc': phone['created_utc'], 'lifecycle': 'open',
                    'points': [{'capture': phone, 'attached_utc': phone['created_utc']}]}
                source = Path(folder) / f'mobile-{index}.json'
                source.write_text(json.dumps(survey), encoding='utf-8')
                session = attach_mobile_survey(cfg, path, source)
                keys.append('mobile-' + session['mobile_sources'][-1]['sha256'] + '-1')
            image = QImage(200, 100, QImage.Format.Format_RGB32); image.fill(QColor('white'))
            source = Path(folder) / 'floor.png'; image.save(str(source))
            floor = import_floor(cfg, path, source, 'Floor 1')
            save_placement(cfg, path, keys[0], {'kind': 'floor', 'floor_id': floor, 'x': .25, 'y': .75})
            bad = Path(folder) / 'surveys' / 'mobile-evidence' / Path(path).stem / (session['mobile_sources'][1]['sha256'] + '.json')
            bad.write_text('corrupt', encoding='utf-8')
            from veilbreaker.survey_spatial import clear_placement
            with self.assertRaises(ValueError):
                clear_placement(cfg, path, keys[0])
            self.assertIn(keys[0], load_spatial(cfg, path)['placements'])
            dialog = SpatialDialog(None, cfg, path)
            try:
                self.assertGreaterEqual(dialog.point.findData(keys[0]), 0)
                self.assertEqual(dialog.point.findData(keys[1]), -1)
                self.assertIn('unavailable', dialog.integrity_warning.text().lower())
                self.assertIn('read-only', dialog.integrity_warning.text().lower())
                self.assertFalse(dialog.save_button.isEnabled())
                self.assertFalse(dialog.add_floor_button.isEnabled())
                dialog.point.setCurrentIndex(dialog.point.findData(keys[0]))
                self.assertEqual(dialog.surface.currentData(), floor)
                with patch('veilbreaker.survey_spatial_ui.save_placement') as save:
                    dialog.save()
                    save.assert_not_called()
                self.assertEqual(load_spatial(cfg, path)['placements'][keys[0]]['source'], 'operator')
            finally:
                dialog.close()

    def test_attached_mobile_point_is_selectable_and_placeable_on_floor(self):
        from veilbreaker.survey_mobile_evidence import attach_mobile_survey
        with tempfile.TemporaryDirectory() as folder:
            cfg = AppConfig(data_dir=folder)
            path = create_survey(cfg, 'Indoor', [{'label': 'Planned'}])['survey_path']
            capture = json.loads(Path('examples/android-cellular-v1.json').read_text(encoding='utf-8'))
            mobile = {'format': 'veilbreaker.mobile.survey', 'schema_version': 1,
                      'survey_id': str(uuid.uuid4()), 'name': 'Phone', 'created_utc': capture['created_utc'],
                      'lifecycle': 'open', 'points': [{'capture': capture, 'attached_utc': capture['created_utc']}]}
            source = Path(folder) / 'mobile.json'
            source.write_text(json.dumps(mobile), encoding='utf-8')
            session = attach_mobile_survey(cfg, path, source)
            key = 'mobile-' + session['mobile_sources'][0]['sha256'] + '-1'
            image = QImage(200, 100, QImage.Format.Format_RGB32); image.fill(QColor('white'))
            floor_source = Path(folder) / 'floor.png'; image.save(str(floor_source))
            floor = import_floor(cfg, path, floor_source, 'Floor 1')
            dialog = SpatialDialog(None, cfg, path)
            try:
                self.assertIn('Unplaced measurements: 1', dialog.placement_summary.text())
                self.assertGreaterEqual(dialog.point.findData(key), 0)
                dialog.point.setCurrentIndex(dialog.point.findData(key))
                dialog.surface.setCurrentIndex(dialog.surface.findData(floor))
                dialog.floor_picked(.25, .75); dialog.save()
                self.assertEqual(load_spatial(cfg, path)['placements'][key]['source'], 'operator')
                self.assertIn('Unplaced measurements: 0', dialog.placement_summary.text())
                self.assertIn('mobile', dialog.measurement_detail.text().lower())
                self.assertNotIn(key, dialog.map_model.get('run_metrics', {}))
            finally:
                dialog.close()
            reopened = SpatialDialog(None, cfg, path)
            try:
                reopened.point.setCurrentIndex(reopened.point.findData(key))
                self.assertEqual(reopened.surface.currentData(), floor)
                self.assertIn('mobile', reopened.measurement_detail.text().lower())
                reopened.surface.setCurrentIndex(reopened.surface.findData('geographic'))
                reopened.latitude.setText('34.73'); reopened.longitude.setText('-86.59')
                reopened.save()
                self.assertEqual(load_spatial(cfg, path)['placements'][key]['kind'], 'geographic')
                self.assertEqual(load_spatial(cfg, path)['placements'][key]['source'], 'operator')
            finally:
                reopened.close()

    def test_floor_click_conversion_after_zoom(self):
        image = QImage(200, 100, QImage.Format.Format_RGB32)
        image.fill(QColor('white'))
        canvas = FloorCanvas()
        canvas.resize(600, 400)
        canvas.set_floor(image, [])
        canvas.show()
        self.app.processEvents()
        canvas.fit_floor()
        points = []
        canvas.picked.connect(lambda x, y: points.append((x, y)))
        for scale in (1, 1.5):
            canvas.scale(scale, scale)
            pos = canvas.mapFromScene(QPointF(100, 50))
            QTest.mouseClick(canvas.viewport(), Qt.MouseButton.LeftButton, pos=pos)
            self.assertAlmostEqual(points[-1][0], .5, delta=.01)
            self.assertAlmostEqual(points[-1][1], .5, delta=.01)
        canvas.close()

    def test_floor_marker_colors_keep_manual_outline_and_missing_values_gray(self):
        image = QImage(200, 100, QImage.Format.Format_RGB32)
        image.fill(QColor('white'))
        canvas = FloorCanvas()
        canvas.set_floor(image, [
            {'x': .2, 'y': .3, 'number': 1, 'scan_label': 'Lobby', 'metric': {'value': -91, 'unit': 'dBm', 'label': 'RSRP', 'color': '#4877ca'}},
            {'x': .8, 'y': .7, 'number': 2, 'scan_label': 'Hall', 'metric': None},
        ], metric_mode=True)
        dots = sorted((item for item in canvas.scene().items() if isinstance(item, QGraphicsEllipseItem)),
                      key=lambda item: item.rect().x())
        self.assertEqual([item.brush().color().name() for item in dots], ['#4877ca', '#65748b'])
        self.assertEqual([item.pen().color().name() for item in dots], ['#ba95f5', '#ba95f5'])
        self.assertIn('saved run metric', dots[0].toolTip().lower())
        self.assertIn('unavailable', dots[1].toolTip().lower())
        self.assertEqual(len([item for item in canvas.scene().items() if isinstance(item, QGraphicsRectItem)]), 2)
        canvas.close()

    def test_clicking_existing_floor_marker_selects_scan_without_moving_it(self):
        image = QImage(200, 100, QImage.Format.Format_RGB32)
        image.fill(QColor('white'))
        canvas = FloorCanvas()
        canvas.resize(600, 400)
        canvas.set_floor(image, [{'run_id': 'saved-run', 'x': .5, 'y': .5,
                                  'number': 1, 'scan_label': 'Room', 'metric': None}])
        canvas.show()
        self.app.processEvents()
        canvas.fit_floor()
        selected, picked = [], []
        canvas.marker_selected.connect(selected.append)
        canvas.picked.connect(lambda x, y: picked.append((x, y)))
        QTest.mouseClick(canvas.viewport(), Qt.MouseButton.LeftButton,
                         pos=canvas.mapFromScene(QPointF(100, 50)))
        self.assertEqual(selected, ['saved-run'])
        self.assertEqual(picked, [])
        canvas.close()

    def test_save_and_clear_floor_placement(self):
        with tempfile.TemporaryDirectory() as folder:
            cfg = AppConfig(data_dir=folder)
            made = create_survey(cfg, 'Test', [{'label': 'Room'}])
            path = made['survey_path']
            image = QImage(200, 100, QImage.Format.Format_RGB32)
            image.fill(QColor('white'))
            source = Path(folder) / 'floor.png'
            image.save(str(source))
            floor = import_floor(cfg, path, source, 'Level 1')
            dialog = SpatialDialog(None, cfg, path)
            with patch('veilbreaker.map_sources.load_survey_map_data', return_value={
                    'representatives': ['p0'], 'rows': [{'id': 'p0', 'run_id': 'gps-run', 'renderable': True}]}):
                dialog.refresh()
            self.assertIn('Unplaced measurements: 0', dialog.placement_summary.text())
            dialog.surface.setCurrentIndex(dialog.surface.findData(floor))
            dialog.floor_picked(.2, .8)
            dialog.save()
            run = made['survey']['steps'][0]['run_id']
            self.assertEqual(load_spatial(cfg, path)['placements'][run]['x'], .2)
            with patch('veilbreaker.survey_spatial_ui.QMessageBox.question', return_value=QMessageBox.StandardButton.Yes):
                dialog.clear()
            self.assertNotIn(run, load_spatial(cfg, path)['placements'])
            dialog.close()

    def test_floor_metric_selector_legend_and_selected_scan_details(self):
        with tempfile.TemporaryDirectory() as folder:
            cfg = AppConfig(data_dir=folder)
            made = create_survey(cfg, 'Indoor', [{'label': 'Lobby'}, {'label': 'Hall'}, {'label': 'Roof'}])
            path = made['survey_path']
            image = QImage(200, 100, QImage.Format.Format_RGB32)
            image.fill(QColor('white'))
            source = Path(folder) / 'floor.png'
            image.save(str(source))
            f1 = import_floor(cfg, path, source, 'Floor 1')
            f2 = import_floor(cfg, path, source, 'Roof')
            runs = [step['run_id'] for step in made['survey']['steps']]
            for run_id, floor in zip(runs, (f1, f1, f2)):
                save_placement(cfg, path, run_id, {'kind': 'floor', 'floor_id': floor, 'x': .25, 'y': .5})
            session = copy.deepcopy(made['survey'])
            for step, value in zip(session['steps'], (-110, -80, -30)):
                step['metrics'] = {'rsrp': value}
            context = {
                runs[0]: {'rsrp': {'sources': ['cellular_modem'], 'started_utc': '2026-10-28T09:00:00Z', 'duration_s': 1}},
                runs[1]: {'rsrp': {'sources': ['android_import'], 'received_utc': '2026-10-28T09:01:00Z', 'age_ms': 50}},
                runs[2]: {'rsrp': {'sources': ['cellular_modem']}},
            }
            map_model = {'rows': [], 'representatives': [], 'run_context': context}
            with patch('veilbreaker.survey_spatial_ui.read_session', return_value=session), \
                 patch('veilbreaker.map_sources.load_survey_map_data', return_value=map_model):
                dialog = SpatialDialog(None, cfg, path)
            try:
                dialog.metric_selector.setCurrentIndex(dialog.metric_selector.findData('rsrp'))
                dialog.surface.setCurrentIndex(dialog.surface.findData(f1))
                self.assertIn('-110 to -80 dBm', dialog.metric_legend.text())
                self.assertIn('RSRP -110 dBm', dialog.measurement_detail.text())
                self.assertIn(runs[0], dialog.measurement_detail.text())
                self.assertIn('Operator placed', dialog.measurement_detail.text())
                dialog.source_filter.setCurrentIndex(dialog.source_filter.findData('android_import'))
                self.assertIn('single value -80 dBm', dialog.metric_legend.text())
                dialog.point.setCurrentIndex(1)
                self.assertIn('Phone observation received 2026-10-28T09:01:00Z', dialog.measurement_detail.text())
                dialog.source_filter.setCurrentIndex(0)
                dialog.point.setCurrentIndex(0)
                dialog.canvas.scale(1.5, 1.5)
                zoom = dialog.canvas.transform().m11()
                dialog.floor_picked(.4, .6)
                dialog.metric_selector.setCurrentIndex(0)
                self.assertAlmostEqual(dialog.canvas.transform().m11(), zoom)
                self.assertEqual(dialog.pending['x'], .4)
                self.assertIsNotNone(dialog.canvas.preview)
                dialog.metric_selector.setCurrentIndex(dialog.metric_selector.findData('rsrp'))
                dialog.surface.setCurrentIndex(dialog.surface.findData(f2))
                self.assertIn('single value -30 dBm', dialog.metric_legend.text())
                self.assertNotIn('-110', dialog.metric_legend.text())
                dialog.resize(900, 680)
                dialog.show()
                QTest.qWait(30)
                self.assertLessEqual(dialog.height(), 720)
                QTest.mouseClick(dialog.canvas.viewport(), Qt.MouseButton.LeftButton,
                                 pos=dialog.canvas.mapFromScene(QPointF(50, 50)))
                self.assertEqual(dialog.point.currentData(), runs[2])
                self.assertIn('RSRP -30 dBm', dialog.measurement_detail.text())
                close = next(button for button in dialog.findChildren(QPushButton) if button.text() == 'Close')
                self.assertLessEqual(close.mapTo(dialog, close.rect().bottomRight()).y(), dialog.height())
            finally:
                dialog.close()

    def test_floor_uses_read_only_live_cell_metric_from_map_model(self):
        with tempfile.TemporaryDirectory() as folder:
            cfg = AppConfig(data_dir=folder)
            made = create_survey(cfg, 'Indoor live', [{'label': 'Lobby'}])
            path = made['survey_path']
            image = QImage(100, 100, QImage.Format.Format_RGB32)
            image.fill(QColor('white'))
            source = Path(folder) / 'floor.png'
            image.save(str(source))
            floor = import_floor(cfg, path, source, 'Floor 1')
            run_id = made['survey']['steps'][0]['run_id']
            save_placement(cfg, path, run_id, {'kind': 'floor', 'floor_id': floor, 'x': .5, 'y': .5})
            model = {'rows': [], 'representatives': [],
                'run_metrics': {run_id: {'live_phone_lte_rsrp': -95}},
                'run_context': {run_id: {'live_phone_lte_rsrp': {'sources': ['android_usb'],
                    'statistic': 'single fresh sample', 'sample_count': 1,
                    'window_start_utc': '2026-10-28T10:00:00Z',
                    'window_end_utc': '2026-10-28T10:00:00Z',
                    'cell_identity': {'cell_id': '1234'}, 'radio': 'LTE'}}}}
            with patch('veilbreaker.map_sources.load_survey_map_data', return_value=model):
                dialog = SpatialDialog(None, cfg, path)
            try:
                dialog.metric_selector.setCurrentIndex(dialog.metric_selector.findData('live_phone_lte_rsrp'))
                dialog.surface.setCurrentIndex(dialog.surface.findData(floor))
                self.assertIn('single value -95 dBm', dialog.metric_legend.text())
                self.assertIn('cell_id 1234', dialog.measurement_detail.text())
            finally:
                dialog.close()

    def test_floor_explicit_cell_selection_keeps_series_separate(self):
        with tempfile.TemporaryDirectory() as folder:
            cfg=AppConfig(data_dir=folder);made=create_survey(cfg,'Indoor',[{'label':'Lobby'}]);path=made['survey_path']
            image=QImage(100,100,QImage.Format.Format_RGB32);image.fill(QColor('white'))
            source=Path(folder)/'floor.png';image.save(str(source))
            floor=import_floor(cfg,path,source,'Floor 1');run=made['survey']['steps'][0]['run_id']
            save_placement(cfg,path,run,{'kind':'floor','floor_id':floor,'x':.5,'y':.5})
            def group(label,value,cell):
                return {'label':label,'runs':{run:{'metrics':{'live_phone_lte_rsrp':value},
                    'context':{'live_phone_lte_rsrp':{'sources':['android_usb'],'statistic':'single fresh sample',
                        'sample_count':1,'window_start_utc':'2026-10-28T10:00:00Z','window_end_utc':'2026-10-28T10:00:00Z',
                        'cell_identity':{'cell_id':cell},'radio':'LTE'}}}}}
            model={'rows':[],'representatives':[],'run_metrics':{},'run_context':{},
                   'cell_groups':{'first':group('LTE cell 1234',-95,'1234'),'second':group('LTE cell 5678',-110,'5678')}}
            with patch('veilbreaker.map_sources.load_survey_map_data',return_value=model):dialog=SpatialDialog(None,cfg,path)
            try:
                dialog.surface.setCurrentIndex(dialog.surface.findData(floor))
                dialog.metric_selector.setCurrentIndex(dialog.metric_selector.findData('live_phone_lte_rsrp'))
                dialog.cell_selector.setCurrentIndex(dialog.cell_selector.findData('second'))
                self.assertIn('single value -110 dBm',dialog.metric_legend.text())
                self.assertIn('cell_id 5678',dialog.measurement_detail.text())
                with patch('veilbreaker.map_sources.load_survey_map_data',return_value=model):
                    dialog.refresh(floor)
                self.assertEqual(dialog.cell_selector.currentData(),'second')
                self.assertIn('single value -110 dBm',dialog.metric_legend.text())
                self.assertEqual(model['run_metrics'],{})
            finally:dialog.close()

    def test_floor_automatic_live_values_do_not_compare_multiple_runs(self):
        with tempfile.TemporaryDirectory() as folder:
            cfg=AppConfig(data_dir=folder);made=create_survey(cfg,'Indoor',[{'label':'Lobby'},{'label':'Hall'}]);path=made['survey_path']
            image=QImage(100,100,QImage.Format.Format_RGB32);image.fill(QColor('white'))
            source=Path(folder)/'floor.png';image.save(str(source))
            floor=import_floor(cfg,path,source,'Floor 1');runs=[s['run_id'] for s in made['survey']['steps']]
            for run in runs:save_placement(cfg,path,run,{'kind':'floor','floor_id':floor,'x':.5,'y':.5})
            model={'rows':[],'representatives':[],'run_metrics':{runs[0]:{'live_phone_lte_rsrp':-95},runs[1]:{'live_phone_lte_rsrp':-110}},
                   'run_context':{},'cell_groups':{}}
            with patch('veilbreaker.map_sources.load_survey_map_data',return_value=model):dialog=SpatialDialog(None,cfg,path)
            try:
                dialog.surface.setCurrentIndex(dialog.surface.findData(floor))
                dialog.metric_selector.setCurrentIndex(dialog.metric_selector.findData('live_phone_lte_rsrp'))
                self.assertIn('Automatic comparison is unavailable',dialog.metric_legend.text())
                self.assertTrue(all('live_phone_lte_rsrp' not in s['metrics'] for s in dialog.metric_steps))
            finally:dialog.close()
