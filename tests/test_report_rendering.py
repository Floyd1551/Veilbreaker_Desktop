"""Exported diagnostic reports must not present heuristic scores as probabilities or proof."""
import unittest

from veilbreaker.core import (DiagnosticReport, Direction, Domain, Evidence, Finding, Hypothesis, NextTest,
                              Quality, SCORE_NOTICE, Severity, render_professional_console, report_to_html)


def sample_report(hypotheses=True):
    h = Hypothesis('weak_coverage', 'Weak / obstructed cellular coverage', Domain.CELLULAR_RF, 0.18)
    h.add(Evidence('weak_coverage', Direction.SUPPORT, 1.2, 'RSRP -118 dBm is below the coverage threshold', ['rsrp']))
    h.add(Evidence('weak_coverage', Direction.CONTRADICT, 0.4, 'SINR 14 dB is acceptable <b>', ['sinr'], Quality.MEDIUM))
    h.confidence, h.status = 0.81, 'strong'
    finding = Finding('F1', Severity.WARNING, Domain.CELLULAR_RF, 'Low RSRP', 'RSRP -118 dBm',
                      'Coverage is marginal', 'Test an elevated antenna position', 0.7, ['rsrp'])
    test = NextTest('T1', 'Antenna height test', 'Separate coverage from placement', 'Raise the antenna',
                    'RSRP improves by 6 dB or more', 1, 0.6)
    return DiagnosticReport('WARNING', 62, 80, [finding], [h] if hypotheses else [], [test],
                            ['Leading hypothesis: weak coverage.'], {}, 'test')


class ReportRenderingTests(unittest.TestCase):
    metadata = {'run_id': 'run-1', 'site_id': 'site', 'scenario': 'field', 'timestamp': '2026-12-21T00:00:00Z'}

    def test_notice_states_scores_are_heuristic(self):
        self.assertIn('not calibrated probabilities', SCORE_NOTICE)
        self.assertIn('proof', SCORE_NOTICE)

    def test_text_report_qualifies_scores(self):
        text = render_professional_console(sample_report(), self.metadata)
        self.assertIn(SCORE_NOTICE, text)
        self.assertIn('RANKED HYPOTHESES', text)
        self.assertNotIn('LIKELY CAUSES', text)
        self.assertIn('Heuristic score: 70%', text)
        self.assertNotIn('  Confidence:', text)
        self.assertIn('+ RSRP -118 dBm is below the coverage threshold', text)
        self.assertIn('- SINR 14 dB is acceptable <b>', text)

    def test_html_report_qualifies_scores_and_lists_evidence(self):
        page = report_to_html(sample_report(), self.metadata)
        self.assertIn(SCORE_NOTICE, page)
        self.assertIn('<h2>Ranked hypotheses</h2>', page)
        self.assertNotIn('Likely causes', page)
        self.assertIn('<th>Heuristic score</th>', page)
        self.assertIn('<b>Heuristic score:</b> 70%', page)
        self.assertNotIn('<b>Confidence:</b>', page)
        self.assertIn('Supports: RSRP -118 dBm is below the coverage threshold', page)
        self.assertIn('Contradicts: SINR 14 dB is acceptable &lt;b&gt;', page)
        self.assertNotIn('acceptable <b>', page)

    def test_reports_without_hypotheses_still_carry_notice(self):
        report = sample_report(hypotheses=False)
        self.assertIn(SCORE_NOTICE, render_professional_console(report, self.metadata))
        self.assertIn(SCORE_NOTICE, report_to_html(report, self.metadata))

    def test_json_report_shape_is_unchanged(self):
        data = sample_report().to_dict()
        self.assertEqual(set(data), {'status', 'health_score', 'data_quality_score', 'findings', 'hypotheses',
                                     'next_tests', 'summary', 'normalized_metrics', 'engine_version'})
        self.assertEqual(data['hypotheses'][0]['confidence'], 0.81)


if __name__ == '__main__':
    unittest.main()
