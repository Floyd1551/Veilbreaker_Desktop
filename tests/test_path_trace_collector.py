import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from veilbreaker import core, path_trace, readiness, survey, survey_metrics
from veilbreaker.core import PingResult

FIXTURES = Path(__file__).parent / 'fixtures' / 'path_trace'
PINGS = {'192.168.1.1': PingResult(True, 10, 10, 0.0, 0.4, 0.6, 1.0, 0.1),
         '10.20.0.1': PingResult(True, 10, 6, 40.0, 8.0, 9.0, 14.0, 1.5),
         '8.8.8.8': PingResult(True, 10, 5, 50.0, 11.0, 12.0, 15.0, 1.0)}


def result(stdout):
    return core.CommandResult(argv=[], returncode=0, stdout=stdout, stderr='', elapsed_s=4.0)


class PathTraceCollectorTests(unittest.TestCase):
    def collect(self, target='8.8.8.8', system='Windows', pings=PINGS, fixture='tracert-en.txt'):
        text = (FIXTURES / fixture).read_text(encoding='utf-8')
        calls = []

        def fake_ping(address, count=5, timeout_s=8.0, **_kw):
            calls.append((address, count, timeout_s))
            return pings.get(address, PingResult(False, 10, 0, 100.0))

        with patch('platform.system', return_value=system), \
             patch.object(core, 'command_exists', return_value=True), \
             patch.object(core, 'run_command', return_value=result(text)) as run, \
             patch.object(core, 'ping_host', side_effect=fake_ping):
            metrics, notes = path_trace.PathTraceCollector(target).collect()
        return metrics, notes, run, calls

    def test_collect_rows_and_flat_metrics(self):
        metrics, _notes, run, calls = self.collect()
        self.assertEqual(run.call_args[0][0], ['tracert', '-d', '-h', '20', '-w', '1000', '8.8.8.8'])
        self.assertEqual(run.call_args[0][1], 90)
        self.assertEqual(sorted(c[0] for c in calls), ['10.20.0.1', '192.168.1.1', '8.8.8.8'])
        self.assertTrue(all(c[1:] == (10, 15) for c in calls))
        trace = metrics['path_trace']
        self.assertEqual((trace['target'], trace['destination'], trace['tool']), ('8.8.8.8', '8.8.8.8', 'tracert'))
        self.assertTrue(trace['destination_reached'])
        self.assertEqual(len(trace['rows']), 4)
        self.assertIsNone(trace['rows'][2]['loss_pct'])
        self.assertEqual(trace['onset']['kind'], 'path')
        self.assertIn('hop 2', trace['summary']['headline'])
        self.assertEqual(metrics['path_trace_hops'], 4)
        self.assertEqual(metrics['path_trace_loss_onset_hop'], 2)
        self.assertEqual(metrics['path_trace_destination_loss_pct'], 50.0)

    def test_clean_path_has_no_onset_metric(self):
        clean = {address: PingResult(True, 10, 10, 0.0, 1.0, 1.0, 1.0, 0.0) for address in PINGS}
        metrics, _notes, _run, _calls = self.collect(pings=clean)
        self.assertNotIn('path_trace_loss_onset_hop', metrics)
        self.assertEqual(metrics['path_trace_destination_loss_pct'], 0.0)

    def test_linux_uses_traceroute(self):
        metrics, _notes, run, _calls = self.collect(system='Linux', fixture='traceroute-linux.txt')
        self.assertEqual(run.call_args[0][0][0], 'traceroute')
        self.assertEqual(metrics['path_trace']['tool'], 'traceroute')

    def test_missing_target_note(self):
        metrics, notes, run, _calls = self.collect(target='')
        self.assertEqual(metrics, {})
        self.assertIn('Set a public ping target in Configuration › Network to trace a path.', notes)
        run.assert_not_called()

    def test_invalid_target_never_runs_command(self):
        metrics, notes, run, calls = self.collect(target='-w 1')
        self.assertEqual(metrics, {})
        run.assert_not_called()
        self.assertEqual(calls, [])
        self.assertTrue(any('host name or IP address' in note for note in notes))

    def test_missing_tool_note(self):
        with patch('platform.system', return_value='Linux'), \
             patch.object(core, 'command_exists', return_value=False), \
             patch.object(core, 'run_command') as run:
            metrics, notes = path_trace.PathTraceCollector('8.8.8.8').collect()
        self.assertEqual(metrics, {})
        self.assertIn('tracert/traceroute not installed; path trace not run.', notes)
        run.assert_not_called()

    def test_other_platform_note(self):
        with patch('platform.system', return_value='Darwin'):
            metrics, notes = path_trace.PathTraceCollector('8.8.8.8').collect()
        self.assertEqual(metrics, {})
        self.assertEqual(notes, ['Path trace is not implemented for Darwin.'])

    def test_engine_path_loss_finding(self):
        report = core.ProfessionalVeilbreakerEngine().analyze(
            {'path_trace_loss_onset_hop': 3, 'path_trace_destination_loss_pct': 45.0})
        finding = next(f for f in report.findings if f.finding_id == 'PATH-TRACE-001')
        self.assertEqual(finding.severity, core.Severity.WARNING)
        self.assertIn('starts at hop 3', finding.observation)
        self.assertIn('owner of hop 3', finding.recommendation)

    def test_engine_silent_for_deprioritised(self):
        report = core.ProfessionalVeilbreakerEngine().analyze({'path_trace_hops': 6,
                                                               'path_trace_destination_loss_pct': 0.0})
        self.assertNotIn('PATH-TRACE-001', [f.finding_id for f in report.findings])

    def test_run_option_collects(self):
        with tempfile.TemporaryDirectory() as folder:
            app = core.VeilbreakerApplication(core.AppConfig(data_dir=folder, public_ping_target='9.9.9.9'))
            seen = {}

            def fake_init(collector, target):
                seen['target'] = target

            try:
                with patch.object(app, 'collect_passive', return_value=({}, [])), \
                     patch.object(path_trace.PathTraceCollector, '__init__', fake_init), \
                     patch.object(path_trace.PathTraceCollector, 'collect',
                                  return_value=({'path_trace_hops': 5, 'path_trace': {'rows': []}}, [])):
                    out = app.run(path_trace=True)
            finally:
                app.close()
        self.assertEqual(out.metrics['path_trace_hops'], 5)
        self.assertEqual(seen['target'], '9.9.9.9')

    def test_survey_flag_and_metric(self):
        steps = survey.validate_steps([{'label': 'A', 'options': {'active': True}}])
        self.assertFalse(steps[0]['options']['path_trace'])
        self.assertEqual(survey_metrics.METRICS['path_trace_destination_loss_pct'], ('Loss at last hop', '%'))

    def test_readiness_lists_trace_tool(self):
        with tempfile.TemporaryDirectory() as folder, patch('platform.system', return_value='Linux'):
            rows = readiness.check_selected(core.AppConfig(data_dir=folder), {'path_trace': True})['rows']
            missing = readiness.check_selected(core.AppConfig(data_dir=folder, public_ping_target=''),
                                               {'path_trace': True})['rows']
        items = {row['item']: row['state'] for row in rows}
        self.assertIn('traceroute', items)
        self.assertIn('ping', items)
        self.assertEqual(items['Trace target'], 'Configured')
        self.assertEqual({r['item']: r['state'] for r in missing}['Trace target'], 'Missing')


if __name__ == '__main__':
    unittest.main()
