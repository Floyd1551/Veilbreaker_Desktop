import struct
import unittest

from veilbreaker.radar_protocols import MODELS, make_decoder

# HLK-LD2450 manual, section 6, example frame (one target, two empty slots).
LD2450_EXAMPLE = bytes.fromhex('AAFF0300' '0E03B186' '10004001' + '00' * 16 + '55CC')
LD2450_EMPTY = bytes.fromhex('AAFF0300' + '00' * 24 + '55CC')


def _cksum(data):
    value = 0
    for byte in data:
        value ^= byte
    return (~value) & 0xFF


def tf(frame_type, payload, frame_id=0):
    """Synthetic LD6004 TinyFrame per the community-documented layout (not captured from hardware)."""
    head = struct.pack('>BHHH', 1, frame_id, len(payload), frame_type)
    return head + bytes([_cksum(head)]) + payload + bytes([_cksum(payload)])


def kinds(events, kind):
    return [e for e in events if e['kind'] == kind]


class LD2450Tests(unittest.TestCase):
    def test_ld2450_manual_example(self):
        decoder = make_decoder('hlk_ld2450')
        events = decoder.feed(LD2450_EXAMPLE)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]['kind'], 'targets')
        target, = events[0]['targets']
        self.assertEqual(target['slot'], 1)
        self.assertAlmostEqual(target['x_m'], -0.782)
        self.assertAlmostEqual(target['y_m'], 1.713)
        self.assertEqual(target['speed'], -16)
        self.assertEqual(target['speed_unit'], 'cm/s (sign: direction not defined by manual)')
        # The manual prints 360 mm for this example, but 0x0140 is 320.
        self.assertAlmostEqual(target['resolution_m'], 0.32)
        self.assertIsNone(target['z_m'])
        self.assertEqual(decoder.default_baud, 256000)
        self.assertEqual(decoder.stats['frames'], 1)

    def test_ld2450_empty_frame_has_no_targets(self):
        events = make_decoder('hlk_ld2450').feed(LD2450_EMPTY)
        self.assertEqual(events, [{'kind': 'targets', 'targets': []}])

    def test_ld2450_resyncs_after_garbage_and_split_reads(self):
        decoder = make_decoder('hlk_ld2450')
        first = decoder.feed(b'\x13\x37' + LD2450_EXAMPLE[:7])
        second = decoder.feed(LD2450_EXAMPLE[7:] + LD2450_EXAMPLE)
        self.assertEqual(first, [])
        self.assertEqual(len(kinds(second, 'targets')), 2)
        self.assertEqual(decoder.stats['discarded_bytes'], 2)
        self.assertEqual(decoder.stats['rejected'], 0)

    def test_ld2450_bad_tail_rejected(self):
        decoder = make_decoder('hlk_ld2450')
        bad = LD2450_EXAMPLE[:-1] + b'\xCD'
        events = decoder.feed(bad + LD2450_EXAMPLE)
        self.assertEqual(len(kinds(events, 'rejected')), 1)
        self.assertEqual(len(kinds(events, 'targets')), 1)
        self.assertEqual(decoder.stats['rejected'], 1)

    def test_ld2450_bounded_buffer(self):
        decoder = make_decoder('hlk_ld2450')
        decoder.feed(b'\x00' * 100000)
        self.assertLessEqual(len(decoder._buffer), 4096)


class LD6004Tests(unittest.TestCase):
    def test_ld6004_target_frame(self):
        payload = struct.pack('<I', 2) + struct.pack('<fffii', 0.5, 2.0, 1.1, -3, 7) + struct.pack('<fffii', -1.0, 3.0, 0.9, 0, 8)
        decoder = make_decoder('hlk_ld6004')
        events = decoder.feed(tf(0x0A04, payload))
        self.assertEqual(len(events), 1)
        first, second = events[0]['targets']
        self.assertAlmostEqual(first['x_m'], 0.5, places=5)
        self.assertAlmostEqual(first['y_m'], 2.0, places=5)
        self.assertAlmostEqual(first['z_m'], 1.1, places=5)
        self.assertEqual(first['speed'], -3)
        self.assertEqual(first['speed_unit'], 'doppler index (raw)')
        self.assertEqual(first['id'], 7)
        self.assertIsNone(first['resolution_m'])
        self.assertEqual((first['slot'], second['slot']), (1, 2))
        self.assertEqual(tf(0x0A0A, b'\0' * 16)[:8], bytes.fromhex('0100000010 0A0AEE'.replace(' ', '')))
        self.assertEqual(decoder.default_baud, 115200)
        self.assertIn('community', decoder.format_source)

    def test_ld6004_presence_and_zero_length_and_other(self):
        decoder = make_decoder('hlk_ld6004')
        zero = struct.pack('>BHHH', 1, 0, 0, 0x0A04)
        zero = zero + bytes([_cksum(zero)]) + b'\xFF'
        events = decoder.feed(tf(0x0A0A, struct.pack('<4I', 0, 1, 0, 2)) + zero + tf(0x0100, b'boot'))
        self.assertEqual(events[0], {'kind': 'presence', 'zones': [False, True, False, True]})
        self.assertEqual(events[1], {'kind': 'other', 'type': '0x0A04'})
        self.assertEqual(events[2], {'kind': 'other', 'type': '0x0100'})
        self.assertEqual(decoder.stats['other_types'], {'0x0A04': 1, '0x0100': 1})

    def test_ld6004_bad_checksums_rejected(self):
        decoder = make_decoder('hlk_ld6004')
        good = tf(0x0A0A, struct.pack('<4I', 1, 0, 0, 0))
        bad_head = bytearray(good)
        bad_head[7] ^= 0x55
        bad_data = bytearray(good)
        bad_data[-1] ^= 0x55
        too_long = struct.pack('>BHHH', 1, 0, 2000, 0x0A04)
        too_long += bytes([_cksum(too_long)])
        wrong_count = tf(0x0A04, struct.pack('<I', 3) + struct.pack('<fffii', 0, 1, 0, 0, 0))
        events = decoder.feed(bytes(bad_head) + good + bytes(bad_data) + too_long + wrong_count + good)
        self.assertEqual(len(kinds(events, 'presence')), 2)
        self.assertEqual(len(kinds(events, 'rejected')), 3)
        self.assertGreater(decoder.stats['discarded_bytes'], 0)


class JsonLinesTests(unittest.TestCase):
    def test_json_lines(self):
        decoder = make_decoder('json_lines')
        events = decoder.feed(b'{"a": 1}\n{"b"') + decoder.feed(b': 2}\nnot json\n[1]\n')
        self.assertEqual(kinds(events, 'object'), [{'kind': 'object', 'object': {'a': 1}}, {'kind': 'object', 'object': {'b': 2}}])
        self.assertEqual(len(kinds(events, 'rejected')), 2)
        long_events = decoder.feed(b'x' * 70000) + decoder.feed(b'\n{"c": 3}\n')
        self.assertEqual(len(kinds(long_events, 'rejected')), 1)
        self.assertEqual(kinds(long_events, 'object'), [{'kind': 'object', 'object': {'c': 3}}])
        self.assertLessEqual(len(decoder._buffer), 65536)

    def test_unknown_model(self):
        with self.assertRaises(ValueError):
            make_decoder('x')
        self.assertEqual(set(MODELS), {'hlk_ld2450', 'hlk_ld6004', 'json_lines'})



class NonFiniteTests(unittest.TestCase):
    def test_ld6004_non_finite_coordinate_rejected(self):
        payload = struct.pack('<I', 1) + struct.pack('<fffii', float('nan'), 2.0, 1.0, 0, 1)
        decoder = make_decoder('hlk_ld6004')
        events = decoder.feed(tf(0x0A04, payload))
        self.assertEqual([e['kind'] for e in events], ['rejected'])
        self.assertIn('non-finite', events[0]['reason'])
        self.assertEqual((decoder.stats['frames'], decoder.stats['rejected']), (0, 1))

    def test_json_lines_non_finite_number_rejected(self):
        decoder = make_decoder('json_lines')
        events = decoder.feed(b'{"a": NaN}\n{"b": 1e400}\n{"c": -Infinity}\n{"d": 1.5}\n')
        self.assertEqual([e['kind'] for e in events], ['rejected', 'rejected', 'rejected', 'object'])
        self.assertTrue(all('non-finite' in e['reason'] for e in events[:3]))

if __name__ == '__main__':
    unittest.main()
