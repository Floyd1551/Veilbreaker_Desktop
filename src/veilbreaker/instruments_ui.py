"""Investigate → Radar and instruments: live read-only devices, recording and interference symptoms."""
import collections
import dataclasses
import itertools
import math
import queue
import time
from pathlib import Path

from PySide6.QtCore import QRectF, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QPainter
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QHBoxLayout, QHeaderView, QLabel, QPlainTextEdit,
                               QPushButton, QSizePolicy, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from .instrument_capture import CaptureRecorder, captures_folder, finalize_partial, list_captures, load_capture
from .instrument_card import DeviceCard
from .instrument_session import DeviceReader, open_transport
from .radar_protocols import make_decoder
from .widgets import FlowLayout

CAPTION = ("Symptoms in the sensors' own output. Veilbreaker cannot see 24 or 60 GHz radio, "
           "so it cannot identify a cause.")
LIMIT_MESSAGE = 'Recording stopped at the 30-minute / 32 MiB limit.'
WINDOW_S = 60
DROPOUT_S = 0.5
TRANSIENT_FRAMES = 3
NO_FRAMES_S = 3.0
VALID = ('targets', 'presence', 'object')
LABEL_COLOURS = {'rejected': '#e9b75c', 'dropout': '#e2747e', 'transient target': '#9f8cf0'}
RATE_COLOUR = '#2a8f88'
DRAIN_LIMIT = 500


def _label(text, name='muted'):
    widget = QLabel(text)
    widget.setWordWrap(True)
    if name:
        widget.setObjectName(name)
    return widget


class _StripCanvas(QWidget):
    def __init__(self, strip):
        super().__init__()
        self.strip = strip
        self.setMinimumHeight(96)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def sizeHint(self):
        size = super().sizeHint()
        size.setHeight(30 + 22 * (len(self.strip.names) + 1))
        return size

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor('#07131a'))
        strip = self.strip
        names = strip.names + ['Coincident']
        left, top, row = 120, 8, 22
        width = max(1.0, self.width() - left - 8)
        latest = strip.latest_second()
        cell = width / WINDOW_S
        symptom = strip.symptom_seconds()
        coincident = set(strip.coincident_seconds())
        rates = strip.frames_per_second()
        peak = max((count for per_device in rates.values() for count in per_device.values()), default=0)
        for r, name in enumerate(names):
            y = top + r * row
            painter.setPen(QColor('#a9bdc8'))
            painter.drawText(QRectF(4, y, left - 8, row), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, name)
            painter.fillRect(QRectF(left, y + 3, width, row - 6), QColor('#0d1822'))
            if latest is None:
                continue
            for second in range(latest - WINDOW_S + 1, latest + 1):
                x = left + (second - (latest - WINDOW_S + 1)) * cell
                if r == len(strip.names):
                    if second in coincident:
                        painter.fillRect(QRectF(x, y + 3, max(2.0, cell - 1), row - 6), QColor('#f3d06e'))
                    continue
                count = rates.get(r, {}).get(second, 0)
                if count and peak:
                    height = (row - 11) * count / peak
                    painter.fillRect(QRectF(x, y + row - 3 - height, max(2.0, cell - 1), height), QColor(RATE_COLOUR))
                if r in symptom.get(second, ()):
                    labels = strip.labels.get(r, {}).get(second, [])
                    painter.fillRect(QRectF(x, y + 3, max(2.0, cell - 1), 5),
                                     QColor(LABEL_COLOURS.get(labels[0] if labels else 'rejected')))
        painter.setPen(QColor('#a9bdc8'))
        y = top + len(names) * row + 2
        painter.drawText(QRectF(left, y, width, 16), Qt.AlignmentFlag.AlignLeft, '60 s ago')
        painter.drawText(QRectF(left, y, width, 16), Qt.AlignmentFlag.AlignRight, 'now')


class InterferenceStrip(QWidget):
    """Last 60 s of interference-like symptoms per device, and the seconds where two or more coincide."""

    def __init__(self):
        super().__init__()
        self.names = []
        self.labels = {}
        self.rates = {}
        self._state = {}
        self._latest = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.addWidget(_label('Interference symptoms (last 60 s)', 'section'))
        self.caption = _label(CAPTION)
        layout.addWidget(self.caption)
        self.legend = _label('Teal bars: valid frames per second, scaled to the busiest second shown. Marks above them: '
                             'amber rejected frames · red dropout over 0.5 s · violet target lasting 3 frames or fewer. '
                             'Yellow: two or more devices with marks in the same second. Calculated from sensor-reported values.')
        layout.addWidget(self.legend)
        self.canvas = _StripCanvas(self)
        layout.addWidget(self.canvas)
        self.setAccessibleName('Interference symptoms')

    def set_devices(self, names):
        self.names = list(names)
        self.reset()

    def reset(self):
        self.labels, self.rates, self._state, self._latest = {}, {}, {}, None
        self.canvas.updateGeometry()
        self.canvas.update()

    def latest_second(self):
        return None if self._latest is None else int(math.floor(self._latest))

    def _mark(self, index, t, label):
        labels = self.labels.setdefault(index, {}).setdefault(int(math.floor(t)), [])
        if label not in labels:
            labels.append(label)

    def add(self, index, t, events):
        state = self._state.setdefault(index, {'last_valid': None, 'runs': {}, 'seen_targets': False})
        for event in events:
            kind = event.get('kind')
            if kind == 'rejected':
                self._mark(index, t, 'rejected')
                continue
            if kind not in VALID:
                continue
            second = int(math.floor(t))
            per_device = self.rates.setdefault(index, {})
            per_device[second] = per_device.get(second, 0) + 1
            if state['last_valid'] is not None and t - state['last_valid'] > DROPOUT_S:
                self._mark(index, state['last_valid'], 'dropout')
            state['last_valid'] = t
            if kind == 'targets':
                present = {target['slot'] for target in event['targets']}
                runs = state['runs']
                for slot in list(runs):
                    if slot not in present:
                        start, length, bounded = runs.pop(slot)
                        if bounded and length <= TRANSIENT_FRAMES:
                            self._mark(index, start, 'transient target')
                for slot in present:
                    if slot in runs:
                        start, length, bounded = runs[slot]
                        runs[slot] = (start, length + 1, bounded)
                    else:
                        runs[slot] = (t, 1, state['seen_targets'])
                state['seen_targets'] = True
        self._latest = t if self._latest is None else max(self._latest, t)
        floor = int(math.floor(self._latest)) - WINDOW_S + 1
        for per_device in itertools.chain(self.labels.values(), self.rates.values()):
            for second in [s for s in per_device if s < floor]:
                del per_device[second]
        self.canvas.update()

    def frames_per_second(self):
        """Valid frames counted in each whole second, per device (calculated)."""
        return {index: dict(sorted(per_device.items())) for index, per_device in self.rates.items() if per_device}

    def symptom_seconds(self):
        result = {}
        for index, per_device in self.labels.items():
            for second, labels in per_device.items():
                if labels:
                    result.setdefault(second, set()).add(index)
        return dict(sorted(result.items()))

    def coincident_seconds(self):
        return [second for second, devices in self.symptom_seconds().items() if len(devices) >= 2]


class InstrumentsPanel(QWidget):
    configure_requested = Signal()

    def __init__(self, config, opener=open_transport, clock=time.monotonic):
        super().__init__()
        self.config = config
        self.opener = opener
        self.clock = clock
        self.events = queue.Queue()
        self.cards = []
        self.devices = []
        self.readers = {}
        self.health = {}
        self.recorder = None
        self.last_capture = None
        self._record_map = {}
        self._record_t0 = None
        self._generation = itertools.count()
        self.timer = QTimer(self)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self.drain)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        layout.addWidget(_label('Radar modules and serial instruments, read only. Connect devices to see live '
                                'sensor-reported targets; record all connected devices into one capture on a shared '
                                'clock. Mounting is operator-stated in Configuration → Instruments.'))
        controls = QHBoxLayout()
        self.connect_all_button = QPushButton('Connect all')
        self.connect_all_button.clicked.connect(self.connect_all)
        self.disconnect_all_button = QPushButton('Disconnect all')
        self.disconnect_all_button.clicked.connect(self.disconnect_all)
        self.record_button = QPushButton('Record')
        self.record_button.setObjectName('primary')
        self.record_button.clicked.connect(self.start_recording)
        self.stop_button = QPushButton('Stop recording')
        self.stop_button.clicked.connect(self.stop_recording)
        for widget in (self.connect_all_button, self.disconnect_all_button, self.record_button, self.stop_button):
            controls.addWidget(widget)
        controls.addStretch()
        layout.addLayout(controls)
        self.status_label = _label('Not recording.')
        self.status_label.setAccessibleName('Recording status')
        layout.addWidget(self.status_label)

        self.empty_state = QWidget()
        empty_layout = QVBoxLayout(self.empty_state)
        empty_layout.setContentsMargins(0, 0, 0, 0)
        self.empty_label = _label('No instruments configured. Add up to four radar modules or JSON-lines instruments '
                                  'in Configuration → Instruments.')
        self.configure_button = QPushButton('Open Configuration → Instruments')
        self.configure_button.clicked.connect(self.configure_requested.emit)
        empty_layout.addWidget(self.empty_label)
        empty_layout.addWidget(self.configure_button, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self.empty_state)

        self.cards_host = QWidget()
        self.cards_layout = FlowLayout(self.cards_host, spacing=12)
        layout.addWidget(self.cards_host)

        self.strip = InterferenceStrip()
        layout.addWidget(self.strip)

        captures_header = QHBoxLayout()
        captures_header.addWidget(_label('Recorded captures', 'section'), 1)
        self.open_folder_button = QPushButton('Open folder')
        self.open_folder_button.setToolTip('Open the folder that holds recorded captures.')
        self.open_folder_button.clicked.connect(self.open_folder)
        captures_header.addWidget(self.open_folder_button)
        layout.addLayout(captures_header)
        self.summary_dialog = None
        self.captures_table = QTableWidget(0, 6)
        self.captures_table.setHorizontalHeaderLabels(['Started (UTC)', 'Devices', 'Duration (s)', 'Frames', 'Status', ''])
        header = self.captures_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        self.captures_table.verticalHeader().setVisible(False)
        self.captures_table.verticalHeader().setDefaultSectionSize(40)
        self.captures_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.captures_table.setMinimumHeight(150)
        self.captures_table.setAccessibleName('Recorded instrument captures')
        layout.addWidget(self.captures_table)
        self._build_cards()

    # -- configuration -------------------------------------------------------------------------------
    def _build_cards(self):
        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        self.devices = list(self.config.instruments)
        self.cards = []
        for index, device in enumerate(self.devices):
            card = DeviceCard(index, device)
            card.setFixedWidth(420)
            card.connect_requested.connect(self.connect_device)
            card.disconnect_requested.connect(self.disconnect_device)
            self.cards_layout.addWidget(card)
            self.cards.append(card)
        self.empty_state.setVisible(not self.cards)
        self.cards_host.setVisible(bool(self.cards))
        self.strip.set_devices([device.name or f'Device {i + 1}' for i, device in enumerate(self.devices)])
        self.refresh_captures()
        self._update_controls()

    def reload(self, config):
        same = [dataclasses.asdict(d) for d in config.instruments] == [dataclasses.asdict(d) for d in self.devices]
        if same and Path(config.root) == Path(self.config.root):
            self.config = config
            return
        self.shutdown()
        self.config = config
        self._build_cards()

    # -- connections ---------------------------------------------------------------------------------
    def connect_device(self, index):
        if index in self.readers or not 0 <= index < len(self.devices):
            return
        card = self.cards[index]
        card.reset()
        card.set_state('connecting')
        device = self.devices[index]
        try:
            transport = self.opener(device)
        except (OSError, ValueError, RuntimeError) as exc:
            card.set_state('error', str(exc))
            self._update_controls()
            return
        reader = DeviceReader((index, next(self._generation)), transport, make_decoder(device.model), self.clock, self.events)
        self.readers[index] = reader
        self.health[index] = {'connected_at': self.clock(), 'last_valid': None, 'times': collections.deque()}
        reader.start()
        card.set_state('connected')
        self.timer.start()
        self._update_controls()

    def disconnect_device(self, index):
        reader = self.readers.pop(index, None)
        if reader is not None:
            reader.stop()
        if 0 <= index < len(self.cards):
            self.cards[index].set_state('disconnected')
        self._update_controls()

    def connect_all(self):
        for index in range(len(self.devices)):
            self.connect_device(index)

    def disconnect_all(self):
        for index in list(self.readers):
            self.disconnect_device(index)

    def shutdown(self):
        if self.recorder is not None:
            self.stop_recording()
        self.disconnect_all()
        self.timer.stop()

    @property
    def recording(self):
        return self.recorder is not None

    def _update_controls(self):
        connected = bool(self.readers)
        self.record_button.setEnabled(connected and not self.recording)
        self.stop_button.setEnabled(self.recording)
        self.connect_all_button.setEnabled(len(self.readers) < len(self.devices))
        self.disconnect_all_button.setEnabled(connected)
        self.strip.setVisible(len(self.readers) >= 2)
        if not connected and not self.recording:
            self.timer.stop()

    # -- recording -----------------------------------------------------------------------------------
    def start_recording(self):
        if self.recording or not self.readers:
            return
        indices = sorted(self.readers)
        entries = [{'name': self.devices[i].name or f'Device {i + 1}', 'model': self.devices[i].model,
                    'port': self.devices[i].port if not self.devices[i].json_command else 'command',
                    'baudrate': self.devices[i].effective_baud(), 'mounting': self.devices[i].mounting}
                   for i in indices]
        self.drain()
        self._record_t0 = self.clock()
        try:
            self.recorder = CaptureRecorder(captures_folder(self.config), entries, t0=self._record_t0)
        except (OSError, ValueError) as exc:
            self.status_label.setText(f'Could not start recording: {exc}')
            return
        self._record_map = {panel_index: n for n, panel_index in enumerate(indices)}
        self.status_label.setText(f'Recording {len(indices)} device(s)…')
        self._update_controls()
        self.refresh_captures()

    def stop_recording(self, limit=False):
        recorder, self.recorder = self.recorder, None
        if recorder is None:
            return None
        reason = ''
        if recorder.journal_error is not None:
            reason = f'Recording stopped: the recording journal could not be written ({recorder.journal_error}). '
        elif limit or recorder.limit_reached:
            reason = LIMIT_MESSAGE + ' '
        try:
            path = recorder.stop()
        except OSError as exc:
            self.status_label.setText(f'{reason}Could not save the capture: {exc}. The journal is kept; use Finalize.')
            self._update_controls()
            self.refresh_captures()
            return None
        self.last_capture = path
        self.status_label.setText(f'{reason}Saved capture {path.name}.')
        self._update_controls()
        self.refresh_captures()
        return path

    # -- live data -----------------------------------------------------------------------------------
    def drain(self):
        for _ in range(DRAIN_LIMIT):
            try:
                message = self.events.get_nowait()
            except queue.Empty:
                break
            kind, (index, generation), t = message[0], message[1], message[2]
            reader = self.readers.get(index)
            if reader is None or reader.index != (index, generation):
                continue
            if kind == 'data':
                raw, events = message[3], message[4]
                self._apply(index, t, raw, events)
            elif kind == 'error':
                self.readers.pop(index, None)
                reader.stop()
                self.cards[index].set_state('error', message[3])
                self._update_controls()
        now = self.clock()
        for index in self.readers:
            self._show_health(index, now)

    def _apply(self, index, t, raw, events):
        self.cards[index].apply(t, events)
        self.strip.add(index, t, events)
        health = self.health[index]
        for event in events:
            if event['kind'] in VALID:
                health['last_valid'] = t
                health['times'].append(t)
        if self.recorder is not None and index in self._record_map and t >= self._record_t0:
            recorder = self.recorder
            if not recorder.add(self._record_map[index], t, raw) and recorder.halted:
                self.stop_recording(limit=recorder.limit_reached)

    def _show_health(self, index, now):
        health = self.health[index]
        times = health['times']
        while times and times[0] < now - 5.0:
            times.popleft()
        window = max(1.0, min(5.0, now - health['connected_at']))
        stats = self.readers[index].decoder.stats
        since = now - (health['last_valid'] if health['last_valid'] is not None else health['connected_at'])
        self.cards[index].set_health(len(times) / window, stats['frames'], stats['rejected'],
                                     stats['discarded_bytes'], since)

    # -- captures ------------------------------------------------------------------------------------
    def refresh_captures(self):
        try:
            items = list_captures(captures_folder(self.config))
        except OSError:
            items = []
        active = self.recorder.partial_path if self.recorder is not None else None
        items = [item for item in items if Path(item['path']) != active]
        table = self.captures_table
        table.setRowCount(len(items))
        for row, item in enumerate(items):
            duration = item.get('duration_s')
            values = [item['started_utc'][:19].replace('T', ' '), ', '.join(item['models']),
                      '' if duration is None else f'{duration:.1f}', '' if item['frames'] is None else str(item['frames']),
                      item['status']]
            for column, value in enumerate(values):
                cell = QTableWidgetItem(value)
                if column == 0:
                    cell.setData(Qt.ItemDataRole.UserRole, str(item['path']))
                    cell.setToolTip(str(item['path']))
                table.setItem(row, column, cell)
            if item['status'] in ('complete', 'interrupted'):
                summary = QPushButton('Summary')
                summary.setToolTip('Validate this capture and show its calculated summary.')
                summary.clicked.connect(lambda _=False, path=item['path']: self.show_summary(path))
                table.setCellWidget(row, 5, summary)
            elif item['status'] == 'partial':
                finalize = QPushButton('Finalize')
                finalize.setToolTip('Turn this interrupted recording into a capture marked interrupted.')
                # Deferred: finalize rebuilds this table, which deletes the button; never do that inside its own signal.
                finalize.clicked.connect(lambda _=False, path=item['path']: QTimer.singleShot(0, lambda: self.finalize(path)))
                table.setCellWidget(row, 5, finalize)
            else:
                table.removeCellWidget(row, 5)
                table.setItem(row, 5, QTableWidgetItem(''))

    def open_folder(self):
        try:
            folder = captures_folder(self.config)
        except OSError as exc:
            self.status_label.setText(f'Could not open the captures folder: {exc}')
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def show_summary(self, path):
        """Validate a capture and show its calculated summary. Returns the text, or None if it cannot be opened."""
        try:
            capture = load_capture(path)
        except (OSError, ValueError) as exc:
            self.status_label.setText(f'Could not open {Path(path).name}: {exc}')
            return None
        text = capture_summary_text(capture)
        if self.summary_dialog is not None:
            self.summary_dialog.close()
        dialog = QDialog(self)
        dialog.setWindowTitle(f'Capture {capture["capture_id"]}')
        dialog.resize(640, 480)
        box = QVBoxLayout(dialog)
        view = QPlainTextEdit(text)
        view.setReadOnly(True)
        view.setAccessibleName('Capture summary')
        box.addWidget(view)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(dialog.close)
        box.addWidget(buttons)
        self.summary_dialog = dialog
        dialog.show()
        return text

    def finalize(self, path):
        try:
            final = finalize_partial(path)
            self.status_label.setText(f'Finalized interrupted capture {Path(final).name}.')
        except (OSError, ValueError, KeyError) as exc:
            self.status_label.setText(f'Could not finalize {Path(path).name}: {exc}')
        self.refresh_captures()


def _value(value, unit=''):
    return 'unknown' if value is None else f'{value}{unit}'


def capture_summary_text(capture):
    """Plain-text summary of a validated capture. Every number is calculated from sensor-reported frames."""
    lines = [f'Capture {capture["capture_id"]} ({capture["status"]})',
             f'Started {capture["started_utc"][:19].replace("T", " ")} UTC · duration {capture["duration_s"]} s',
             'Calculated from sensor-reported values. Names, ports and mounting are operator-stated.']
    lines += [f'Note: {note}' for note in capture['notes']]
    for index, entry in enumerate(capture['devices']):
        instrument, summary = entry['instrument'], entry['summary']
        name = instrument['name'] or f'Device {index + 1}'
        lines += ['', f'{name}: {instrument["model_label"]}, {instrument["port"]}, {instrument["mounting"]} '
                      f'(operator-stated)',
                  f'  Frames: {summary["frames"]} · Rejected: {summary["rejected"]} · '
                  f'Frames/s: {summary["frames_per_s"]} · Dropouts over 0.5 s: {summary["dropouts"]["count"]} '
                  f'(longest {summary["dropouts"]["longest_s"]} s)']
        if instrument['model'] == 'json_lines':
            lines.append(f'  Objects: {summary["objects"]} · Fields: {", ".join(summary["fields"]) or "none"}')
            continue
        lines.append(f'  Targets at once: up to {summary["max_targets"]} · Nearest: {_value(summary["nearest_m"], " m")} · '
                     f'Farthest: {_value(summary["farthest_m"], " m")}')
        if 'angle_min_deg' in summary:
            lines.append(f'  Angle range: {summary["angle_min_deg"]}° to {summary["angle_max_deg"]}°')
        if 'zone_presence_s' in summary:
            lines.append('  Zone presence (s): ' + ', '.join(str(value) for value in summary['zone_presence_s']))
        lines.append(f'  Format: {instrument["format_source"]}')
    comparison = capture.get('comparison')
    if comparison:
        lines += ['', f'Seconds with symptoms on two or more devices: {comparison["coincident_count"]}']
        lines += [f'  {pair}: {count}' for pair, count in comparison['pairs'].items()]
        lines.append(comparison['note'])
    return '\n'.join(lines)
