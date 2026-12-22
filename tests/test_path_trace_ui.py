import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import tempfile
import unittest

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from veilbreaker import core, path_trace
from veilbreaker.gui import MainWindow
from veilbreaker.jobs import demo_payload
from veilbreaker.path_trace_ui import PathTracePanel
from veilbreaker.references import by_slug


def trace(losses, reached=True):
    rows = []
    for hop, loss in enumerate(losses, 1):
        hidden = loss == 'hidden'
        rows.append({'hop': hop, 'address': None if hidden else f'10.0.0.{hop}', 'trace_rtts_ms': [1.0],
                     'sent': None if hidden else 10, 'replies': None if hidden else int(10 - loss / 10),
                     'loss_pct': None if hidden else float(loss), 'best_ms': None if hidden else 1.0,
                     'avg_ms': None if hidden else 2.5, 'worst_ms': None if hidden else 4.0,
                     'jitter_ms': None if hidden else 0.5})
    onset = path_trace.loss_onset(rows, reached)
    return {'target': '8.8.8.8', 'destination': '8.8.8.8', 'destination_reached': reached, 'tool': 'tracert',
            'rows': rows, 'onset': onset, 'summary': path_trace.trace_summary(rows, onset, '8.8.8.8', reached)}


class PathTraceUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_empty_state(self):
        panel = PathTracePanel()
        panel.show_trace(None)
        self.assertEqual(panel.headline.text(), 'Not run. Select Path trace under Run diagnostic, then run.')
        self.assertEqual(panel.table.rowCount(), 0)

    def test_columns(self):
        panel = PathTracePanel()
        headers = [panel.table.horizontalHeaderItem(i).text() for i in range(panel.table.columnCount())]
        self.assertEqual(headers, ['Hop', 'Address', 'Loss %', 'Best ms', 'Avg ms', 'Worst ms', 'Jitter ms', 'Replies'])

    def test_hidden_hop_text_not_zero(self):
        panel = PathTracePanel()
        panel.show_trace(trace([0, 'hidden', 0]))
        self.assertEqual(panel.table.item(1, 1).text(), 'No reply (hidden hop)')
        for column in range(2, panel.table.columnCount()):
            self.assertNotIn(panel.table.item(1, column).text(), ('0', '0.0'))
        self.assertEqual(panel.table.item(0, 2).text(), '0.0')

    def test_onset_rows_marked(self):
        panel = PathTracePanel()
        panel.show_trace(trace([0, 0, 40, 50]))
        self.assertIn('hop 3', panel.headline.text())

        def tinted(row):
            return panel.table.item(row, 0).background().style() != Qt.BrushStyle.NoBrush
        self.assertEqual([tinted(r) for r in range(4)], [False, False, True, True])

    def test_deprioritised_hop_tooltip(self):
        panel = PathTracePanel()
        panel.show_trace(trace([0, 60, 0, 0]))
        self.assertIn('probe replies limited', panel.table.item(1, 2).toolTip())
        self.assertEqual(panel.table.item(2, 2).toolTip(), '')
        self.assertEqual(panel.table.item(1, 0).background().style(), Qt.BrushStyle.NoBrush)

    def test_result_section_and_card(self):
        with tempfile.TemporaryDirectory() as folder:
            window = MainWindow(core.AppConfig(data_dir=folder))
            self.assertIn('path_trace', window.flags)
            names = [window.tabs.tabText(i) for i in range(window.tabs.count())]
            self.assertEqual(names.index('Path trace'), names.index('Nearby Wi-Fi') + 1)
            payload = demo_payload()
            payload['metrics'] = dict(payload['metrics'], path_trace=trace([0, 0, 40, 50]))
            window.display_payload(payload)
            self.assertEqual(window.path_trace_panel.table.rowCount(), 4)
            window.flags['path_trace'].setChecked(True)
            self.assertIn('path trace to', window.run_plan.text())
            window.show_readiness_badges({'selected': ['path_trace'], 'rows': [
                {'item': 'traceroute', 'state': 'Missing'}, {'item': 'Trace target', 'state': 'Configured'}]})
            self.assertEqual(window.collector_badges['path_trace'].text(), 'Prerequisite missing')
            window.close()

    def test_article_registered(self):
        article = by_slug('path-trace-finding-where-loss-begins')
        self.assertIn('Reviewed 2026-12-22', article.body)
        for word in ('traceroute', 'tracert', 'MTR', 'hop', 'packet loss'):
            self.assertIn(word, article.keywords)


if __name__ == '__main__':
    unittest.main()
