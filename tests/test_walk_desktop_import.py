import json
import os
import tempfile
import unittest
import uuid
import zipfile
from pathlib import Path

from veilbreaker import core
from veilbreaker.survey import create_survey, export_session, read_session, set_lifecycle
from veilbreaker.survey_walk_evidence import attach_walk, read_attached_walks
from veilbreaker.mobile_walk_import import parse_walk_bytes
from veilbreaker.map_sources import load_survey_map_data
from veilbreaker.evidence import verify_bundle

NOW = '2026-11-23T15:00:00Z'

def sample(t=12000, age=1000):
    return dict(received_utc=NOW, elapsed_realtime_ms=t,
        location=dict(status='available', source='phone', provider='gps', latitude_deg=34.7,
          longitude_deg=-86.6, horizontal_accuracy_m=5, fix_utc=NOW, fix_age_ms=age,
          fix_elapsed_realtime_ms=t-age, mock=False),
        cellular=dict(status='empty', source='android_cell_info', response_received_utc=NOW,
          timing_note='Position alignment not verified', cells=[]),
        wifi=dict(status='available', source='cached_android_scan', timing_note='Position alignment not verified',
          results=[dict(ssid='test', bssid='aa:bb:cc:dd:ee:ff', frequency_mhz=2412, rssi_dbm=-60,
            scan_elapsed_realtime_us=(t-2000)*1000, age_ms=2000)]))

def walk():
    return dict(format='veilbreaker.mobile.walk', schema_version=1, session_id=str(uuid.uuid4()),
        status='completed', started_utc=NOW, ended_utc=NOW, samples=[sample()])

class WalkDesktopImportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name); self.cfg = core.AppConfig(data_dir=str(self.root))
        self.path = create_survey(self.cfg, 'Walk site', [{}])['survey_path']
        self.source = self.root / 'walk.json'; self.source.write_text(json.dumps(walk()), encoding='utf-8')

    def test_attachment_reopen_bundle_and_map_never_assigns_radio_metrics(self):
        raw = self.source.read_bytes()
        session = attach_walk(self.cfg, self.path, self.source)
        self.assertEqual(len(session['steps']), 1)
        self.assertEqual(len(session['walk_sources']), 1)
        self.source.unlink()
        sources = read_attached_walks(self.cfg, self.path, read_session(self.cfg, self.path))
        self.assertEqual(sources[0]['raw_bytes'], raw)
        model = load_survey_map_data(self.cfg, self.path)
        row = next(row for row in model['rows'] if row.get('source_kind') == 'mobile_walk')
        self.assertEqual(row['latitude_deg'], 34.7)
        self.assertNotIn('mobile_aligned', row)
        self.assertNotIn(row['run_id'], model['run_metrics'])
        bundle = export_session(self.cfg, self.path)
        self.assertEqual(verify_bundle(bundle)['status'], 'verified')
        with zipfile.ZipFile(bundle) as archive:
            self.assertEqual(archive.read('mobile-walk-' + sources[0]['sha256'] + '.json'), raw)
            self.assertIn('walk', archive.read('survey_report.html').decode('utf-8').lower())

    def test_duplicate_completed_and_corruption_rejected(self):
        first = attach_walk(self.cfg, self.path, self.source)
        with self.assertRaisesRegex(ValueError, 'already'): attach_walk(self.cfg, self.path, self.source)
        saved = Path(read_attached_walks(self.cfg, self.path, first)[0]['path'])
        saved.write_text('{}', encoding='utf-8')
        with self.assertRaises(ValueError): export_session(self.cfg, self.path)
        set_lifecycle(self.cfg, self.path, True)
        with self.assertRaisesRegex(ValueError, 'Reopen'): attach_walk(self.cfg, self.path, self.source)

    def test_parser_rejects_duplicate_keys_age_mismatch_and_out_of_order(self):
        with self.assertRaises(ValueError): parse_walk_bytes(b'{"format":"a","format":"b"}')
        bad = walk(); bad['samples'][0]['wifi']['results'][0]['age_ms'] = 1
        with self.assertRaises(ValueError): parse_walk_bytes(json.dumps(bad).encode())
        bad = walk(); bad['samples'].append(sample())
        with self.assertRaises(ValueError): parse_walk_bytes(json.dumps(bad).encode())

    def test_duplicate_gps_fix_is_not_mapped_twice(self):
        item = walk(); item['samples'].append(sample(13000, 2000))
        self.source.write_text(json.dumps(item), encoding='utf-8')
        attach_walk(self.cfg, self.path, self.source)
        model = load_survey_map_data(self.cfg, self.path)
        rows = [r for r in model['rows'] if r.get('source_kind') == 'mobile_walk']
        self.assertEqual(len(rows), 1)

    def test_changed_copy_is_omitted_from_map_with_warning(self):
        session = attach_walk(self.cfg, self.path, self.source)
        saved = Path(read_attached_walks(self.cfg, self.path, session)[0]['path'])
        saved.write_bytes(b'{}')
        model = load_survey_map_data(self.cfg, self.path)
        self.assertFalse(any(r.get('source_kind') == 'mobile_walk' for r in model['rows']))
        self.assertTrue(any('Walk evidence' in warning for warning in model['warnings']))

    def test_no_fabricated_locations_or_radio_measurements_for_missing_fix(self):
        item = walk(); item['samples'][0]['location'] = dict(status='unavailable', source='phone', provider='gnss')
        self.source.write_text(json.dumps(item), encoding='utf-8')
        attach_walk(self.cfg, self.path, self.source)
        model = load_survey_map_data(self.cfg, self.path)
        rows = [r for r in model['rows'] if r.get('source_kind') == 'mobile_walk']
        self.assertEqual(len(rows), 1)
        self.assertFalse(rows[0]['renderable'])
        self.assertFalse(model['features']['features'])
        self.assertNotIn(rows[0]['run_id'], model['run_metrics'])

    def test_distinct_bytes_with_same_session_identity_cannot_attach_twice(self):
        attach_walk(self.cfg, self.path, self.source)
        item = json.loads(self.source.read_text(encoding='utf-8'))
        item['samples'][0]['wifi']['results'][0]['rssi_dbm'] = -70
        self.source.write_text(json.dumps(item), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'already'): attach_walk(self.cfg, self.path, self.source)

    def test_recording_checkpoint_must_be_finalized_before_attachment(self):
        item = walk(); item['status'] = 'recording'; item.pop('ended_utc')
        self.source.write_text(json.dumps(item), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'finalize.*Mobile'):
            attach_walk(self.cfg, self.path, self.source)
        self.assertFalse(read_session(self.cfg, self.path).get('walk_sources'))
        item['status'] = 'interrupted'; item['ended_utc'] = NOW
        self.source.write_text(json.dumps(item), encoding='utf-8')
        self.assertEqual(len(attach_walk(self.cfg, self.path, self.source)['walk_sources']), 1)

    def test_aggregate_limit_blocks_attach_and_map_before_loading_sources(self):
        from unittest.mock import patch
        attached = attach_walk(self.cfg, self.path, self.source)
        item = walk(); self.source.write_text(json.dumps(item), encoding='utf-8')
        with patch('veilbreaker.survey_walk_evidence.MAX_TOTAL_WALK_BYTES', 1):
            with self.assertRaisesRegex(ValueError, 'storage limit'):
                read_attached_walks(self.cfg, self.path, attached)
            with self.assertRaisesRegex(ValueError, 'storage limit'):
                attach_walk(self.cfg, self.path, self.source)
            model = load_survey_map_data(self.cfg, self.path)
            self.assertFalse(any(row.get('source_kind') == 'mobile_walk' for row in model['rows']))
            self.assertTrue(any('storage limit' in warning for warning in model['warnings']))

    def test_trash_and_restore_keep_attached_walk(self):
        from veilbreaker.library import trash_survey, restore_entry
        attached = attach_walk(self.cfg, self.path, self.source)
        source = read_attached_walks(self.cfg, self.path, attached)[0]
        entry = trash_survey(self.cfg, self.path)
        restore_entry(self.cfg, entry)
        reopened = read_attached_walks(self.cfg, self.path, read_session(self.cfg, self.path))
        self.assertEqual(reopened[0]['raw_bytes'], source['raw_bytes'])

    def test_map_overview_shows_each_qualified_walk_fix_not_a_diagnostic(self):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        from PySide6.QtWidgets import QApplication
        from veilbreaker.map_ui import MapWindow
        app = QApplication.instance() or QApplication([])
        item = walk(); second = sample(13000, 1000)
        second['location']['latitude_deg'] = 34.701
        item['samples'].append(second)
        self.source.write_text(json.dumps(item), encoding='utf-8')
        attach_walk(self.cfg, self.path, self.source)
        model = load_survey_map_data(self.cfg, self.path)
        window = MapWindow(None, model, lambda _: None, enable_web=False, restore_pack=False)
        try:
            visible = [f for f in window.visible_features() if f['properties'].get('source_kind') == 'mobile_walk']
            self.assertEqual(len(visible), 2)
            self.assertTrue(all('metric_color' not in f['properties'] for f in visible))
            window.select_feature(visible[0]['id'])
            self.assertFalse(window.open_button.isEnabled())
            self.assertFalse(window._structure_receiver_allowed(visible[0]['properties']))
        finally:
            window.close(); app.processEvents()
