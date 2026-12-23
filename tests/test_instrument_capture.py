import json
import struct
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from veilbreaker import instrument_capture
from veilbreaker.instrument_capture import (CAPTURE_FORMAT, CaptureRecorder, compare, finalize_partial,
                                            list_captures, load_capture, summarize, symptoms)
from test_radar_protocols import tf


def _enc(value):
    return 0x8000 | value if value >= 0 else -value


def ld2450(*targets):
    """LD2450 frame for targets given as (x_mm, y_mm) in slot order; None leaves a slot empty."""
    body = b''
    for index in range(3):
        target = targets[index] if index < len(targets) else None
        body += b'\0' * 8 if target is None else struct.pack('<HHHH', _enc(target[0]), _enc(target[1]), _enc(0), 320)
    return b'\xAA\xFF\x03\x00' + body + b'\x55\xCC'


def device(name='Device 1', model='hlk_ld2450', mounting='wall'):
    return {'name': name, 'model': model, 'port': 'COM7', 'baudrate': 0, 'mounting': mounting}


class CaptureTestBase(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def record(self, devices, chunks):
        recorder = CaptureRecorder(self.folder, devices, t0=0.0)
        for index, t, raw in chunks:
            recorder.add(index, t, raw)
        return recorder, recorder.stop()


class CaptureTests(CaptureTestBase):
    def test_record_stop_and_load_round_trip(self):
        chunks = [(0, i / 10, ld2450((0, 2000))) for i in range(20)]
        recorder, path = self.record([device()], chunks)
        self.assertFalse((self.folder / (recorder.capture_id + '.partial.jsonl')).exists())
        raw = json.loads(path.read_text(encoding='utf-8'))
        self.assertEqual((raw['format'], raw['version'], raw['status']), (CAPTURE_FORMAT, 1, 'complete'))
        instrument = raw['devices'][0]['instrument']
        self.assertEqual(instrument['mounting_source'], 'operator-stated')
        self.assertEqual(instrument['decoder'], 'hlk-ld2450')
        self.assertIn('LD2450', instrument['format_source'])
        loaded = load_capture(path)
        frames = loaded['devices'][0]['frames']
        self.assertEqual(len(frames), 20)
        self.assertEqual(frames[3]['t'], 0.3)
        self.assertAlmostEqual(frames[3]['targets'][0]['y_m'], 2.0)
        self.assertNotIn('comparison', raw)

    def test_load_rejects_edited_frames(self):
        _, path = self.record([device()], [(0, i / 10, ld2450((0, 2000))) for i in range(5)])
        raw = json.loads(path.read_text(encoding='utf-8'))
        raw['devices'][0]['frames'][2]['targets'][0]['x_m'] = 0.5
        path.write_text(json.dumps(raw), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'failed integrity validation'):
            load_capture(path)
        for key, value in (('format', 'other'), ('version', 2)):
            edited = dict(raw, **{key: value})
            path.write_text(json.dumps(edited), encoding='utf-8')
            with self.assertRaises(ValueError):
                load_capture(path)
        with mock.patch.object(instrument_capture, 'MAX_CAPTURE_BYTES', 100):
            with self.assertRaisesRegex(ValueError, '32 MiB'):
                load_capture(path)

    def test_limits_stop_recording(self):
        recorder = CaptureRecorder(self.folder, [device()], t0=0.0)
        with mock.patch.object(instrument_capture, 'MAX_CAPTURE_SECONDS', 1):
            self.assertTrue(recorder.add(0, 0.0, ld2450((0, 2000))))
            self.assertFalse(recorder.add(0, 1.2, ld2450((0, 2000))))
        path = recorder.stop()
        raw = json.loads(path.read_text(encoding='utf-8'))
        self.assertTrue(any('time limit' in note for note in raw['notes']))
        self.assertEqual(len(raw['devices'][0]['chunks']), 1)
        recorder = CaptureRecorder(self.folder, [device()], t0=0.0)
        with mock.patch.object(instrument_capture, 'MAX_CAPTURE_BYTES', 400):
            results = [recorder.add(0, i / 10, ld2450((0, 2000))) for i in range(10)]
        self.assertIn(False, results)
        self.assertTrue(any('size limit' in note for note in json.loads(recorder.stop().read_text())['notes']))

    def test_finalize_partial_marks_interrupted(self):
        recorder = CaptureRecorder(self.folder, [device()], t0=0.0)
        for i in range(4):
            recorder.add(0, i / 10, ld2450((0, 2000)))
        recorder._journal.close()  # the process ended without Stop
        partial = self.folder / (recorder.capture_id + '.partial.jsonl')
        with partial.open('a', encoding='utf-8') as handle:
            handle.write('{"d": 0, "t": 0.4, "b64": "qv8')  # truncated by a crash
        listed = list_captures(self.folder)
        self.assertEqual([(item['capture_id'], item['status']) for item in listed], [(recorder.capture_id, 'partial')])
        path = finalize_partial(partial)
        self.assertFalse(partial.exists())
        loaded = load_capture(path)
        self.assertEqual(loaded['status'], 'interrupted')
        self.assertEqual(len(loaded['devices'][0]['frames']), 4)
        self.assertTrue(any('incomplete' in note for note in loaded['notes']))
        self.assertEqual(list_captures(self.folder)[0]['status'], 'interrupted')

    def test_summary_values(self):
        chunks = [(0, i / 10, ld2450((0, 2000), (1000, 1000))) for i in range(11)]
        _, path = self.record([device()], chunks)
        summary = load_capture(path)['devices'][0]['summary']
        self.assertAlmostEqual(summary['nearest_m'], 1.414, places=3)
        self.assertEqual(summary['farthest_m'], 2.0)
        self.assertEqual(summary['max_targets'], 2)
        self.assertEqual((summary['angle_min_deg'], summary['angle_max_deg']), (0.0, 45.0))
        self.assertAlmostEqual(summary['frames_per_s'], 10.0)
        self.assertEqual(summary['dropouts'], {'count': 0, 'longest_s': 0.0})
        _, path = self.record([device(mounting='ceiling')], [(0, 0.0, ld2450((0, 2000))), (0, 0.1, ld2450((0, 2000))),
                                                             (0, 0.9, ld2450((0, 2000)))])
        summary = load_capture(path)['devices'][0]['summary']
        self.assertNotIn('angle_min_deg', summary)
        self.assertEqual(summary['dropouts'], {'count': 1, 'longest_s': 0.8})
        presence = [(0, i / 10, tf(0x0A0A, struct.pack('<4I', 1, 0, 0, 0))) for i in range(6)]
        _, path = self.record([device(model='hlk_ld6004')], presence)
        self.assertEqual(load_capture(path)['devices'][0]['summary']['zone_presence_s'], [0.5, 0.0, 0.0, 0.0])
        lines = [(0, 0.0, b'{"b": 1, "a": 2}\n'), (0, 0.1, b'{"c": 3}\nbad\n')]
        _, path = self.record([device(model='json_lines')], lines)
        summary = load_capture(path)['devices'][0]['summary']
        self.assertEqual((summary['objects'], summary['fields'], summary['rejected']), (2, ['a', 'b', 'c'], 1))

    def test_symptoms_and_compare(self):
        a_chunks = []
        for i in range(100):
            t = i / 10
            a_chunks.append((0, t, ld2450((0, 2000), (1000, 1000)) if 50 <= i <= 52 else ld2450((0, 2000))))
            if i == 32:
                a_chunks.append((0, 3.25, ld2450((0, 2000))[:-1] + b'\xCD'))
        b_chunks = [(1, i / 10, ld2450((500, 3000))) for i in range(100) if not 30 < i < 38]
        chunks = sorted(a_chunks + b_chunks, key=lambda item: item[1])
        _, path = self.record([device('Device 1'), device('Device 2')], chunks)
        loaded = load_capture(path)
        a, b = loaded['devices']
        self.assertEqual(symptoms(a), {3: ['rejected'], 5: ['transient target']})
        self.assertEqual(symptoms(b), {3: ['dropout']})
        result = compare(loaded['devices'])
        self.assertEqual(result['coincident_count'], 1)
        self.assertEqual(result['coincident_seconds'], [3])
        self.assertEqual(result['pairs'], {'Device 1 + Device 2': 1})
        self.assertTrue(result['note'].startswith('Coincidence, not cause'))
        self.assertEqual(loaded['comparison'], result)
        long_run = [(0, i / 10, ld2450((0, 2000), (1000, 1000)) if 50 <= i <= 53 else ld2450((0, 2000))) for i in range(100)]
        _, path = self.record([device()], long_run)
        self.assertEqual(symptoms(load_capture(path)['devices'][0]), {})



class ReviewFixTests(CaptureTestBase):
    def test_size_limit_counts_utf8_bytes(self):
        line = ('{"temperature": "21.5 \u00b0C", "label": "\u540d\u524d \u00b5s ' + 'x' * 40 + '"}\n').encode('utf-8')
        line = line.decode('unicode_escape').encode('utf-8')
        limit = 200_000
        with mock.patch.object(instrument_capture, 'MAX_CAPTURE_BYTES', limit):
            recorder = CaptureRecorder(self.folder, [device(model='json_lines')], t0=0.0)
            i = 0
            while recorder.add(0, i / 100, line * 5):
                i += 1
            path = recorder.stop()
            self.assertLessEqual(path.stat().st_size, limit)
            self.assertTrue(load_capture(path)['devices'][0]['summary']['objects'] > 0)

    def test_load_rejects_edited_metadata(self):
        _, path = self.record([device(), device('B')], [(0, i / 10, ld2450((0, 2000))) for i in range(5)]
                              + [(1, i / 10, ld2450((100, 1500))) for i in range(5)])
        original = json.loads(path.read_text(encoding='utf-8'))
        load_capture(path)

        def edited(change):
            raw = json.loads(json.dumps(original))
            change(raw)
            return raw

        edits = {
            'status': lambda r: r.update(status='interrupted'),
            'notes': lambda r: r.update(notes=['Checked by an engineer.']),
            'started_utc': lambda r: r.update(started_utc='2020-01-01T00:00:00.000000Z'),
            'ended_utc': lambda r: r.update(ended_utc='2099-01-01T00:00:00.000000Z'),
            'duration_s': lambda r: r.update(duration_s=999.0),
            'provenance': lambda r: r.update(provenance='Measured values'),
            'capture_id': lambda r: r.update(capture_id=['x']),
            'model_label': lambda r: r['devices'][0]['instrument'].update(model_label='Keysight N9020B'),
            'mounting_source': lambda r: r['devices'][0]['instrument'].update(mounting_source='measured'),
            'format_source': lambda r: r['devices'][0]['instrument'].update(format_source='Hi-Link official'),
            'name type': lambda r: r['devices'][0]['instrument'].update(name=['North']),
            'extra key': lambda r: r.update(verified=True),
            'pair name': lambda r: r['comparison']['pairs'].update({'Device 1 + B': 99}),
        }
        for label, change in edits.items():
            with self.subTest(label):
                path.write_text(json.dumps(edited(change)), encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'failed integrity validation'):
                    load_capture(path)

    def test_load_rejects_non_finite_tokens(self):
        _, path = self.record([device()], [(0, i / 10, ld2450((0, 2000))) for i in range(3)])
        raw = json.loads(path.read_text(encoding='utf-8'))
        raw['duration_s'] = float('nan')
        path.write_text(json.dumps(raw), encoding='utf-8')
        with self.assertRaises(ValueError):
            load_capture(path)

    def test_listing_reads_only_the_header(self):
        _, path = self.record([device('North')], [(0, i / 10, ld2450((0, 2000))) for i in range(6)])
        listed = list_captures(self.folder)
        self.assertEqual((listed[0]['status'], listed[0]['frames'], listed[0]['models']), ('complete', 6, ['HLK-LD2450 (24 GHz radar)']))
        data = path.read_bytes()
        cut = data.index(b'"chunks"')
        path.write_bytes(data[:cut] + b'damaged beyond the header')
        listed = list_captures(self.folder)
        self.assertEqual((listed[0]['status'], listed[0]['frames']), ('complete', 6))
        with self.assertRaises(ValueError):
            load_capture(path)

if __name__ == '__main__':
    unittest.main()
