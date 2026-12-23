import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from veilbreaker import core
from veilbreaker.instrument_capture import CaptureRecorder
from veilbreaker.survey import create_survey, export_session, read_session, set_lifecycle
from veilbreaker.survey_instrument_evidence import attach_capture, read_attached_captures
from veilbreaker.survey_report import report_html
from test_instrument_capture import ld2450


def device(name, port, mounting='wall'):
    return {'name': name, 'model': 'hlk_ld2450', 'port': port, 'mounting': mounting}


class SurveyInstrumentEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.cfg = core.AppConfig(data_dir=str(self.root))
        self.path = create_survey(self.cfg, 'Radar site', [{}, {}])['survey_path']
        self.captures = self.root / 'captures'

    def capture(self, devices=1):
        recorder = CaptureRecorder(self.captures, [device(f'Unit {i + 1}', f'COM{i + 1}') for i in range(devices)], t0=0.0)
        for step in range(5):
            for index in range(devices):
                recorder.add(index, 0.1 * step, ld2450((0, 1000 + 10 * step)))
        return recorder.stop()

    def test_attach_and_read(self):
        source = self.capture()
        run_id = read_session(self.cfg, self.path)['steps'][1]['run_id']
        session = attach_capture(self.cfg, self.path, source, run_id=run_id)
        record = session['instrument_sources'][0]
        self.assertEqual(set(record), {'sha256', 'capture_id', 'models', 'status', 'frame_count', 'run_id', 'attached_utc'})
        self.assertEqual(record['models'], ['HLK-LD2450 (24 GHz radar)'])
        self.assertEqual((record['status'], record['frame_count'], record['run_id']), ('complete', 5, run_id))
        stored = Path(self.path).parent / 'instrument-evidence' / Path(self.path).stem / (record['sha256'] + '.json')
        self.assertTrue(stored.is_file())
        source.unlink()
        entries = read_attached_captures(self.cfg, self.path, read_session(self.cfg, self.path))
        self.assertEqual(entries[0]['sha256'], record['sha256'])
        self.assertEqual(entries[0]['capture']['capture_id'], record['capture_id'])
        self.assertEqual(entries[0]['raw_bytes'], stored.read_bytes())
        with self.assertRaisesRegex(ValueError, 'Choose a point from this survey.'):
            attach_capture(self.cfg, self.path, self.capture(), run_id='not-a-step')

    def test_attach_rejects_tampered_capture(self):
        source = self.capture()
        data = json.loads(source.read_text(encoding='utf-8'))
        data['devices'][0]['frames'][0]['targets'][0]['x_m'] = 2.5
        source.write_text(json.dumps(data), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'failed integrity validation'):
            attach_capture(self.cfg, self.path, source)
        self.assertNotIn('instrument_sources', read_session(self.cfg, self.path))

    def test_stored_copy_tampering_detected_on_read(self):
        session = attach_capture(self.cfg, self.path, self.capture())
        stored = Path(self.path).parent / 'instrument-evidence' / Path(self.path).stem / (session['instrument_sources'][0]['sha256'] + '.json')
        stored.write_bytes(stored.read_bytes().replace(b'"complete"', b'"complete" '))
        with self.assertRaisesRegex(ValueError, 'integrity'):
            read_attached_captures(self.cfg, self.path, read_session(self.cfg, self.path))

    def test_attach_refuses_duplicates_limits_and_completed_survey(self):
        source = self.capture()
        attach_capture(self.cfg, self.path, source)
        with self.assertRaisesRegex(ValueError, 'already attached'):
            attach_capture(self.cfg, self.path, source)
        with patch('veilbreaker.survey_instrument_evidence.MAX_CAPTURES', 1):
            with self.assertRaisesRegex(ValueError, 'at most'):
                attach_capture(self.cfg, self.path, self.capture())
        with patch('veilbreaker.survey_instrument_evidence.MAX_TOTAL_CAPTURE_BYTES', source.stat().st_size + 10):
            with self.assertRaisesRegex(ValueError, '64 MiB'):
                attach_capture(self.cfg, self.path, self.capture())
        set_lifecycle(self.cfg, self.path, True)
        with self.assertRaisesRegex(ValueError, 'Reopen the survey'):
            attach_capture(self.cfg, self.path, self.capture())
        self.assertEqual(len(read_session(self.cfg, self.path)['instrument_sources']), 1)

    def test_partial_journal_refused(self):
        recorder = CaptureRecorder(self.captures, [device('A', 'COM1')], t0=0.0)
        recorder._journal.close()
        partial = recorder.partial_path
        with self.assertRaisesRegex(ValueError, 'Finalize'):
            attach_capture(self.cfg, self.path, partial)

    def test_export_and_report(self):
        session = attach_capture(self.cfg, self.path, self.capture(devices=2))
        digest = session['instrument_sources'][0]['sha256']
        target = self.root / 'export.zip'
        export_session(self.cfg, self.path, target)
        with zipfile.ZipFile(target) as archive:
            names = archive.namelist()
            name = next(n for n in names if n.endswith(f'instrument-capture-{digest}.json'))
            manifest = json.loads(archive.read(next(n for n in names if n.endswith('manifest.json'))))
            report = archive.read(next(n for n in names if n.endswith('survey_report.html'))).decode('utf-8')
        self.assertIn(Path(name).name, json.dumps(manifest))
        for phrase in ('Attached instrument captures', 'HLK-LD2450 (24 GHz radar)', 'sensor-reported', 'calculated',
                       'Coincidence, not cause'):
            self.assertIn(phrase, report)
        bare = report_html(read_session(self.cfg, self.path))
        self.assertIn('Attached instrument captures', bare)


if __name__ == '__main__':
    unittest.main()
