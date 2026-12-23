import os
from pathlib import Path
import queue
import tempfile
import time
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QPushButton

from veilbreaker import core
from veilbreaker.core import AppConfig, InstrumentConfig
from veilbreaker.instrument_capture import CaptureRecorder, captures_folder, load_capture
from veilbreaker.instruments_ui import CAPTION, InstrumentsPanel, InterferenceStrip
from test_instrument_capture import ld2450
from test_radar_protocols import LD2450_EXAMPLE


class Clock:
    def __init__(self, value=0.0):
        self.value = value

    def __call__(self):
        return self.value


class FakeTransport:
    def __init__(self, fail=False):
        self.chunks = queue.Queue()
        self.fail = fail
        self.ended = False
        self.closed = False

    def push(self, raw):
        self.chunks.put(raw)

    def read(self, size):
        try:
            raw = self.chunks.get(timeout=0.02)
        except queue.Empty:
            return b''
        if raw is None:
            raise OSError('device unplugged')
        return raw

    def close(self):
        self.closed = True


class PanelTestBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.clock = Clock()
        self.transports = {}

    def config(self, *devices):
        cfg = AppConfig(data_dir=self.temp.name)
        cfg.instruments = list(devices)
        return cfg

    def opener(self, device):
        transport = FakeTransport()
        self.transports[device.port] = transport
        return transport

    def panel(self, *devices):
        panel = InstrumentsPanel(self.config(*devices), opener=self.opener, clock=self.clock)
        self.addCleanup(panel.shutdown)
        return panel

    def drain_events(self):
        from PySide6.QtCore import QCoreApplication, QEvent
        QCoreApplication.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def drain_until(self, panel, condition, timeout=3.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            panel.drain()
            if condition():
                return
            time.sleep(0.01)
        self.fail('condition not met while draining')


def wall(port, name=''):
    return InstrumentConfig(name=name, model='hlk_ld2450', port=port)


class InstrumentsPanelTests(PanelTestBase):
    def test_cards_follow_configuration(self):
        panel = self.panel(wall('COM1'), InstrumentConfig(model='hlk_ld6004', port='COM2', mounting='ceiling'))
        self.assertEqual(len(panel.cards), 2)
        self.assertTrue(panel.empty_state.isHidden())
        empty = self.panel()
        self.assertEqual(empty.cards, [])
        self.assertFalse(empty.empty_state.isHidden())
        self.assertIn('No instruments configured', empty.empty_label.text())
        requested = []
        empty.configure_requested.connect(lambda: requested.append(True))
        empty.configure_button.click()
        self.assertEqual(requested, [True])

    def test_connect_drain_and_display(self):
        panel = self.panel(wall('COM1'))
        panel.connect_device(0)
        self.transports['COM1'].push(LD2450_EXAMPLE)
        self.drain_until(panel, lambda: panel.cards[0].table.rowCount() == 1)
        self.assertEqual(panel.cards[0].state, 'connected')
        self.assertIn('1 frames', panel.cards[0].health_label.text())
        self.assertEqual(panel.cards[0].table.item(0, 0).text(), '-0.78')
        panel.disconnect_device(0)
        self.assertEqual(panel.cards[0].state, 'disconnected')
        self.assertTrue(self.transports['COM1'].closed)

    def test_open_failure_shows_error(self):
        def refuse(_device):
            raise RuntimeError('Serial port COM1 is in use or unavailable: busy')
        panel = InstrumentsPanel(self.config(wall('COM1')), opener=refuse, clock=self.clock)
        self.addCleanup(panel.shutdown)
        panel.connect_device(0)
        self.assertEqual(panel.cards[0].state, 'error')
        self.assertIn('in use or unavailable', panel.cards[0].state_label.text())

    def test_device_error_keeps_others_running(self):
        panel = self.panel(wall('COM1'), wall('COM2'))
        panel.connect_all()
        self.clock.value = 10.0
        panel.start_recording()
        self.clock.value = 11.0
        self.transports['COM1'].push(ld2450((0, 1000)))
        self.transports['COM2'].push(None)
        self.drain_until(panel, lambda: panel.cards[1].state == 'error' and panel.cards[0].table.rowCount() == 1)
        self.assertIn('device unplugged', panel.cards[1].state_label.text())
        self.assertTrue(panel.cards[1].connect_button.isEnabled())
        self.assertTrue(panel.recording)
        self.clock.value = 11.5
        self.transports['COM1'].push(ld2450((0, 1100)))
        self.drain_until(panel, lambda: panel.cards[0].table.item(0, 1).text() == '1.10')
        path = panel.stop_recording()
        capture = load_capture(path)
        self.assertEqual(capture['status'], 'complete')
        self.assertEqual(capture['devices'][0]['summary']['frames'], 2)
        self.assertEqual(capture['devices'][1]['summary']['frames'], 0)

    def test_record_all_devices_one_capture(self):
        panel = self.panel(wall('COM1', 'North'), InstrumentConfig(name='Ceiling', model='hlk_ld2450', port='COM2', mounting='ceiling'))
        self.assertFalse(panel.record_button.isEnabled())
        panel.connect_all()
        self.assertTrue(panel.record_button.isEnabled())
        self.clock.value = 5.0
        panel.start_recording()
        self.assertFalse(panel.record_button.isEnabled())
        self.clock.value = 6.0
        self.transports['COM1'].push(ld2450((0, 1000)))
        self.transports['COM2'].push(ld2450((500, 500)))
        self.drain_until(panel, lambda: all(card.table.rowCount() == 1 for card in panel.cards))
        path = panel.stop_recording()
        capture = load_capture(path)
        self.assertEqual([d['instrument']['name'] for d in capture['devices']], ['North', 'Ceiling'])
        self.assertEqual([d['instrument']['mounting'] for d in capture['devices']], ['wall', 'ceiling'])
        self.assertEqual([d['frames'][0]['t'] for d in capture['devices']], [1.0, 1.0])
        self.assertIn('comparison', capture)
        ids = [panel.captures_table.item(r, 0).data(256) for r in range(panel.captures_table.rowCount())]
        self.assertIn(str(path), ids)

    def test_recording_limit_stops_and_explains(self):
        from unittest.mock import patch
        panel = self.panel(wall('COM1'))
        panel.connect_device(0)
        panel.start_recording()
        with patch('veilbreaker.instrument_capture.MAX_CAPTURE_SECONDS', 1):
            self.clock.value = 2.0
            self.transports['COM1'].push(ld2450((0, 1000)))
            self.drain_until(panel, lambda: not panel.recording)
        self.assertIn('Recording stopped at the 30-minute / 32 MiB limit.', panel.status_label.text())
        self.assertEqual(load_capture(panel.last_capture)['status'], 'complete')

    def test_no_valid_frames_warning(self):
        panel = self.panel(wall('COM1'))
        panel.connect_device(0)
        self.transports['COM1'].push(b'\x00\x01garbage')
        self.clock.value = 3.5
        self.drain_until(panel, lambda: 'No valid frames' in panel.cards[0].health_label.text())

    def test_strip_coincidence(self):
        strip = InterferenceStrip()
        strip.add(0, 3.2, [{'kind': 'rejected', 'reason': 'x'}])
        strip.add(1, 3.7, [{'kind': 'rejected', 'reason': 'y'}])
        strip.add(1, 9.0, [{'kind': 'rejected', 'reason': 'y'}])
        self.assertEqual(strip.coincident_seconds(), [3])
        self.assertEqual(strip.symptom_seconds(), {3: {0, 1}, 9: {1}})
        strip.add(0, 80.0, [{'kind': 'targets', 'targets': []}])
        self.assertEqual(strip.symptom_seconds(), {})
        self.assertEqual(strip.caption.text(), CAPTION)
        self.assertEqual(CAPTION, "Symptoms in the sensors' own output. Veilbreaker cannot see 24 or 60 GHz radio, so it cannot identify a cause.")
        panel = self.panel(wall('COM1'), wall('COM2'))
        panel.connect_device(0)
        self.assertTrue(panel.strip.isHidden())
        panel.connect_device(1)
        self.assertFalse(panel.strip.isHidden())

    def test_strip_dropout_and_transient(self):
        strip = InterferenceStrip()
        def frame(t, slots):
            strip.add(0, t, [{'kind': 'targets', 'targets': [{'slot': s} for s in slots]}])
        frame(1.0, [])
        frame(1.1, [2])
        frame(1.2, [])
        frame(2.0, [])
        self.assertEqual(strip.symptom_seconds(), {1: {0}})
        self.assertEqual(strip.labels[0][1], ['transient target', 'dropout'])

    def test_interrupted_capture_listed_and_finalized(self):
        folder = captures_folder(self.config())
        recorder = CaptureRecorder(folder, [{'name': 'A', 'model': 'hlk_ld2450', 'port': 'COM1', 'mounting': 'wall'}], t0=0.0)
        recorder.add(0, 0.1, ld2450((0, 1000)))
        recorder._journal.close()
        panel = self.panel(wall('COM1'))
        statuses = [panel.captures_table.item(r, 4).text() for r in range(panel.captures_table.rowCount())]
        self.assertEqual(statuses, ['partial'])
        finalize = panel.captures_table.cellWidget(0, 5)
        self.assertIsInstance(finalize, QPushButton)
        self.assertEqual(finalize.text(), 'Finalize')
        finalize.click()
        self.assertEqual(panel.captures_table.item(0, 4).text(), 'partial')  # runs after the click handler returns
        self.drain_events()
        self.assertEqual([panel.captures_table.item(r, 4).text() for r in range(panel.captures_table.rowCount())], ['interrupted'])

    def test_reload_keeps_session_when_instruments_unchanged(self):
        panel = self.panel(wall('COM1'))
        panel.connect_device(0)
        panel.reload(self.config(wall('COM1')))
        self.assertEqual(panel.cards[0].state, 'connected')
        panel.reload(self.config(wall('COM9')))
        self.assertEqual(panel.cards[0].state, 'disconnected')
        self.assertTrue(self.transports['COM1'].closed)


class InvestigateWiringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_section_in_investigate(self):
        from veilbreaker.gui import MainWindow, RESULT_GROUPS
        self.assertIn(('Instruments', ('Radar and instruments',)), RESULT_GROUPS)
        with tempfile.TemporaryDirectory() as temp:
            window = MainWindow(core.AppConfig(data_dir=temp))
            try:
                tabs = window.tabs
                names = [tabs.tabText(i) for i in range(tabs.count())]
                index = names.index('Radar and instruments')
                self.assertTrue(tabs.widget(index).isAncestorOf(window.instruments_panel)
                                or tabs.widget(index) is window.instruments_panel)
                window.instruments_panel.configure_button.click()
                self.assertEqual(window.current_workspace(), 'Configuration')
                self.assertEqual(window.configuration_tabs.tabText(window.configuration_tabs.currentIndex()), 'Instruments')
            finally:
                window.close()



class ReviewFixPanelTests(PanelTestBase):
    def record_one(self, panel):
        panel.connect_device(0)
        self.clock.value = 1.0
        panel.start_recording()
        self.clock.value = 1.5
        self.transports['COM1'].push(ld2450((0, 1000)))
        self.drain_until(panel, lambda: panel.cards[0].table.rowCount() == 1)
        return panel.stop_recording()

    def test_journal_write_failure_stops_recording(self):
        panel = self.panel(wall('COM1'))
        panel.connect_device(0)
        self.clock.value = 1.0
        panel.start_recording()

        def full(_text):
            raise OSError(28, 'No space left on device')
        panel.recorder._journal.write = full
        self.clock.value = 1.5
        self.transports['COM1'].push(ld2450((0, 1000)))
        self.drain_until(panel, lambda: not panel.recording)
        self.assertIn('Recording stopped', panel.status_label.text())
        self.assertIn('No space left on device', panel.status_label.text())
        self.transports['COM1'].push(ld2450((0, 1200)))
        self.drain_until(panel, lambda: panel.cards[0].table.item(0, 1).text() == '1.20')

    def test_show_summary_of_a_capture(self):
        panel = self.panel(wall('COM1', 'North'))
        path = self.record_one(panel)
        button = panel.captures_table.cellWidget(0, 5)
        self.assertIsInstance(button, QPushButton)
        self.assertEqual(button.text(), 'Summary')
        text = panel.show_summary(path)
        self.assertIn('North', text)
        self.assertIn('Calculated from sensor-reported values', text)
        self.assertIn('Frames: 1', text)
        self.assertTrue(panel.summary_dialog.isVisible())
        panel.summary_dialog.close()

    def test_show_summary_refuses_an_edited_capture(self):
        panel = self.panel(wall('COM1'))
        path = self.record_one(panel)
        path.write_text(path.read_text(encoding='utf-8').replace('"complete"', '"interrupted"', 1), encoding='utf-8')
        self.assertIsNone(panel.show_summary(path))
        self.assertIn('integrity', panel.status_label.text())

    def test_open_folder_opens_the_captures_folder(self):
        from unittest.mock import patch
        panel = self.panel(wall('COM1'))
        opened = []
        with patch('veilbreaker.instruments_ui.QDesktopServices.openUrl', side_effect=lambda url: opened.append(url) or True):
            panel.open_folder_button.click()
        self.assertEqual([Path(url.toLocalFile()) for url in opened], [captures_folder(panel.config)])

    def test_strip_counts_valid_frames_per_second(self):
        strip = InterferenceStrip()
        strip.set_devices(['A', 'B'])
        frame = {'kind': 'targets', 'targets': []}
        for i in range(10):
            strip.add(0, 5.0 + i / 10, [frame])
        strip.add(0, 6.0, [{'kind': 'rejected', 'reason': 'x'}])
        strip.add(1, 6.2, [frame])
        self.assertEqual(strip.frames_per_second(), {0: {5: 10}, 1: {6: 1}})
        strip.resize(600, 200)
        strip.grab()

if __name__ == '__main__':
    unittest.main()
