import unittest
from pathlib import Path

from veilbreaker import path_trace
from veilbreaker.core import PingResult

FIXTURES = Path(__file__).parent / 'fixtures' / 'path_trace'


def fixture(name):
    return (FIXTURES / name).read_text(encoding='utf-8')


def rows(losses, addresses=None):
    addresses = addresses or [f'10.0.0.{i}' for i in range(1, len(losses) + 1)]
    return [{'hop': i, 'address': address, 'loss_pct': loss}
            for i, (address, loss) in enumerate(zip(addresses, losses), 1)]


class PathTraceParsingTests(unittest.TestCase):
    def test_parse_tracert(self):
        dest, hops = path_trace.parse_tracert(fixture('tracert-en.txt'))
        self.assertEqual(dest, '8.8.8.8')
        self.assertEqual([h['hop'] for h in hops], [1, 2, 3, 4])
        self.assertEqual([h['address'] for h in hops], ['192.168.1.1', '10.20.0.1', None, '8.8.8.8'])
        self.assertEqual(hops[0]['rtts_ms'], [0.5, 0.5, 0.5])
        self.assertEqual(hops[1]['rtts_ms'], [9.0, 8.0, 10.0])
        self.assertEqual(hops[2]['rtts_ms'], [None] * 3)

    def test_localized_tracert_parses_numbers(self):
        self.assertEqual(path_trace.parse_tracert(fixture('tracert-fr.txt')),
                         path_trace.parse_tracert(fixture('tracert-en.txt')))

    def test_tracert_bare_ip_header(self):
        dest, _hops = path_trace.parse_tracert('Tracing route to 1.1.1.1 over a maximum of 20 hops\n')
        self.assertEqual(dest, '1.1.1.1')

    def test_traceroute_multiple_addresses_keeps_first_responder(self):
        dest, hops = path_trace.parse_traceroute(fixture('traceroute-linux.txt'))
        self.assertEqual(dest, '8.8.8.8')
        self.assertEqual(hops[1], {'hop': 2, 'address': None, 'rtts_ms': [None, None, None]})
        self.assertEqual(hops[2]['address'], '10.0.0.1')
        self.assertEqual(hops[2]['rtts_ms'], [9.1, 9.3, None])
        self.assertEqual(hops[3]['rtts_ms'], [12.004, 11.877, 12.31])

    def test_target_rejects_options_and_shell_text(self):
        for bad in ('-w 99999', '8.8.8.8 & calc', '', 'a' * 300, 'host;rm', '-h', None, '8.8.8.8\n-w'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                path_trace.valid_target(bad)
        self.assertEqual(path_trace.valid_target(' dns.google '), 'dns.google')
        self.assertEqual(path_trace.valid_target('2001:4860:4860::8888'), '2001:4860:4860::8888')

    def test_trace_argv(self):
        self.assertEqual(path_trace.trace_argv('8.8.8.8', 'Windows'),
                         ['tracert', '-d', '-h', '20', '-w', '1000', '8.8.8.8'])
        self.assertEqual(path_trace.trace_argv('8.8.8.8', 'Linux'),
                         ['traceroute', '-n', '-m', '20', '-w', '1', '-q', '3', '8.8.8.8'])
        with self.assertRaises(ValueError):
            path_trace.trace_argv('-x', 'Linux')


class PathTraceAnalysisTests(unittest.TestCase):
    def test_aggregate_uses_ping_results_and_keeps_hidden_hops(self):
        _dest, hops = path_trace.parse_tracert(fixture('tracert-en.txt'))
        pings = {'192.168.1.1': PingResult(True, 10, 10, 0.0, 0.4, 0.6, 1.0, 0.1),
                 '10.20.0.1': PingResult(True, 10, 6, 40.0, 8.0, 9.0, 14.0, 1.5)}
        out = path_trace.aggregate(hops, pings)
        self.assertEqual(out[0]['loss_pct'], 0.0)
        self.assertEqual((out[1]['sent'], out[1]['replies'], out[1]['avg_ms']), (10, 6, 9.0))
        self.assertIsNone(out[2]['address'])
        self.assertIsNone(out[2]['loss_pct'])          # hidden hop: unknown, never 0
        self.assertIsNone(out[3]['loss_pct'])          # not pinged: unknown
        self.assertEqual(out[3]['trace_rtts_ms'], [12.0, 11.0, 13.0])

    def test_onset_path_loss(self):
        onset = path_trace.loss_onset(rows([0, 0, 40, 50]), destination_reached=True)
        self.assertEqual((onset['kind'], onset['onset_hop'], onset['onset_address']), ('path', 3, '10.0.0.3'))
        self.assertEqual(onset['deprioritised_hops'], [])

    def test_onset_deprioritised(self):
        onset = path_trace.loss_onset(rows([0, 60, 0, 0]), destination_reached=True)
        self.assertEqual(onset['kind'], 'deprioritised')
        self.assertIsNone(onset['onset_hop'])
        self.assertEqual(onset['deprioritised_hops'], [2])

    def test_onset_none(self):
        onset = path_trace.loss_onset(rows([0, 10, 0]), destination_reached=True)
        self.assertEqual(onset['kind'], 'none')

    def test_hidden_hops_do_not_count_as_loss(self):
        data = rows([0, None, 30, 30], ['10.0.0.1', None, '10.0.0.3', '10.0.0.4'])
        onset = path_trace.loss_onset(data, destination_reached=True)
        self.assertEqual(onset['onset_hop'], 3)

    def test_summary_hop1_points_to_local_link(self):
        data = rows([50, 50, 50])
        s = path_trace.trace_summary(data, path_trace.loss_onset(data, True), '8.8.8.8', True)
        self.assertIn('hop 1', s['headline'])
        self.assertIn('local link', s['next_step'])

    def test_summary_caveat_present_for_path_loss(self):
        data = rows([0, 0, 40, 50])
        s = path_trace.trace_summary(data, path_trace.loss_onset(data, True), '8.8.8.8', True)
        self.assertIn('Packet loss starts at hop 3 (10.0.0.3)', s['headline'])
        self.assertIn('50% at the last hop', s['headline'])
        self.assertIn('deprioritise', s['next_step'])

    def test_summary_deprioritised_and_unreached(self):
        data = rows([0, 60, 0])
        s = path_trace.trace_summary(data, path_trace.loss_onset(data, False), '8.8.8.8', False)
        self.assertIn('drop probe replies', s['headline'])
        self.assertIn('did not reach 8.8.8.8', s['headline'])

    def test_summary_clean(self):
        data = rows([0, 0])
        s = path_trace.trace_summary(data, path_trace.loss_onset(data, True), '8.8.8.8', True)
        self.assertEqual(s['headline'], 'No sustained loss on 2 hops to 8.8.8.8.')


if __name__ == '__main__':
    unittest.main()
