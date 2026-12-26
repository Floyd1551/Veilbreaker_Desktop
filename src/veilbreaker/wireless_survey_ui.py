"""Wireless survey: Investigate › Band activity, Investigate › Nearby Bluetooth, Configuration › Wireless survey.

Band activity shows energy only (calculated busy % and level above the noise
floor, relative dB from an uncalibrated receiver). Land-mobile bands are shown as
band-level numbers only. Nearby Bluetooth shows what devices publicly advertised
in a passive scan; exports leave device names out unless the operator asks.
"""
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout, QGridLayout, QHBoxLayout,
                               QHeaderView, QLabel, QMessageBox, QPushButton, QSizePolicy, QSpinBox, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from .wireless_profiles import DURATIONS, PROFILES

BAND_EMPTY = 'No band survey in this run. Select Band survey in the run options; it needs a spectrum receiver.'
LAND_MOBILE = ('Band-level numbers only. Activity on individual channels in these bands is not shown: they carry '
               'police, fire and other public-safety radio.')
NO_REFERENCE = 'Import a NOAA transmitter list in Configuration › Offline data to list candidate transmitters.'
NO_POSITION = 'This run has no position, so no candidate transmitters are listed.'
CANDIDATE = 'candidate transmitter, not confirmed: Veilbreaker does not decode the station identification'
AXIS = 'relative dB (uncalibrated)'
BLE_EMPTY = 'No Bluetooth scan in this run. Select Nearby Bluetooth in the run options.'
NAMES_TIP = "Names such as 'Jesse's iPhone' identify people. Leave this off for reports you share."
CHANNEL_COLUMNS = ['Channel', 'Grid', 'Centre (MHz)', 'Busy % of sweeps (calculated)', f'Peak above floor, {AXIS}', 'State']
BLE_COLUMNS = ['Address (shortened)', 'Name (advertised)', 'Category (inferred)', 'Category basis', 'Company IDs', 'Service IDs',
               'RSSI median (dBm, adapter-reported, uncalibrated)', 'RSSI range (dBm)', 'Advertisements', 'Address type']


def _fmt(value, digits=1):
    if value is None:
        return 'Not covered'
    return f'{value:.{digits}f}' if isinstance(value, float) else str(value)


def _table(columns, name):
    table = QTableWidget(0, len(columns))
    table.setHorizontalHeaderLabels(columns)
    table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
    table.horizontalHeader().setStretchLastSection(True)
    table.setAccessibleName(name)
    table.setMinimumHeight(180)
    return table


def _fill(table, rows):
    table.setSortingEnabled(False)
    table.horizontalHeader().setSortIndicator(-1, Qt.SortOrder.AscendingOrder)  # keep frequency order until sorted
    table.setRowCount(len(rows))
    for r, values in enumerate(rows):
        for c, value in enumerate(values):
            item = QTableWidgetItem()
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                item.setData(Qt.ItemDataRole.DisplayRole, value)
            else:
                item.setText('' if value is None else str(value))
            table.setItem(r, c, item)
    table.setSortingEnabled(True)
    table.resizeColumnsToContents()


def _label(text='', muted=False):
    widget = QLabel(text)
    widget.setWordWrap(True)
    if muted:
        widget.setObjectName('muted')
    return widget


class BandChart(QWidget):
    """Median and maximum level per frequency, with channel spans shaded by busy %."""

    def __init__(self):
        super().__init__()
        self.frequencies, self.median, self.maximum, self.spans = [], [], [], []
        self.axis_label = f'Level, {AXIS}  •  Line: median  •  Faint line: maximum  •  Shading: channel busy %'
        self.message = 'No sweep loaded'
        self.setMinimumHeight(220)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setAccessibleName('Band activity chart: no sweep loaded')

    def set_data(self, frequencies, median, maximum, spans, message=''):
        self.frequencies, self.median, self.maximum = list(frequencies), list(median), list(maximum)
        self.spans = list(spans)
        self.message = message or 'No sweep loaded'
        if self.frequencies:
            busiest = sorted((s for s in self.spans if s[3] is not None), key=lambda s: -s[3])[:3]
            described = ', '.join(f'{s[2]} busy {s[3]:.0f}%' for s in busiest) or 'no channels'
            self.setAccessibleName(f'Band activity chart, {self.frequencies[0]:.3f} to {self.frequencies[-1]:.3f} MHz, '
                                   f'levels in {AXIS}. Busiest: {described}.')
        else:
            self.setAccessibleName(f'Band activity chart: {self.message}')
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor('#0d1822'))
        plot = QRectF(52, 14, max(1, self.width() - 66), max(1, self.height() - 58))
        painter.fillRect(plot, QColor('#07131a'))
        painter.setPen(QPen(QColor('#38515d'), 1))
        painter.drawRect(plot)
        if not self.frequencies:
            painter.setPen(QColor('#a9bdc8'))
            painter.drawText(plot, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self.message)
            return
        low, high = self.frequencies[0], self.frequencies[-1]
        span = (high - low) or 1.0
        levels = self.median + self.maximum
        bottom, top = min(levels), max(levels)
        top = top if top > bottom else bottom + 1

        def x(freq):
            return plot.left() + (freq - low) / span * plot.width()

        def y(level):
            return plot.bottom() - (level - bottom) / (top - bottom) * plot.height()

        for start, end, _name, busy in self.spans:
            if not busy or end < low or start > high:
                continue
            alpha = int(30 + min(100.0, busy) / 100 * 135)
            painter.fillRect(QRectF(x(max(start, low)), plot.top(), max(1.0, x(min(end, high)) - x(max(start, low))),
                                    plot.height()), QColor(42, 143, 136, alpha))
        for step in range(5):
            level = bottom + (top - bottom) * step / 4
            painter.setPen(QPen(QColor('#243945'), 1))
            painter.drawLine(plot.left(), y(level), plot.right(), y(level))
            painter.setPen(QColor('#a9bdc8'))
            painter.drawText(QRectF(0, y(level) - 9, 48, 18), Qt.AlignmentFlag.AlignRight, f'{level:.0f}')
        for series, colour, width in ((self.maximum, QColor(54, 220, 228, 110), 1), (self.median, QColor('#36dce4'), 2)):
            path = QPainterPath()
            for index, (freq, level) in enumerate(zip(self.frequencies, series)):
                point = (x(freq), y(level))
                path.moveTo(*point) if index == 0 else path.lineTo(*point)
            painter.setPen(QPen(colour, width))
            painter.drawPath(path)
        painter.setPen(QColor('#a9bdc8'))
        painter.drawText(QRectF(plot.left(), plot.bottom() + 2, 120, 18), Qt.AlignmentFlag.AlignLeft, f'{low:.3f} MHz')
        painter.drawText(QRectF(plot.right() - 120, plot.bottom() + 2, 120, 18), Qt.AlignmentFlag.AlignRight, f'{high:.3f} MHz')
        painter.drawText(QRectF(0, self.height() - 20, self.width(), 18), Qt.AlignmentFlag.AlignCenter, self.axis_label)


class BandActivityPanel(QWidget):
    def __init__(self):
        super().__init__()
        self.result, self.artifact_dir = None, None
        layout = QVBoxLayout(self)
        self.headline = _label(BAND_EMPTY)
        layout.addWidget(self.headline)
        self.notes = _label('', True)
        layout.addWidget(self.notes)
        row = QHBoxLayout()
        self.profile_label = profile_label = QLabel('Profile')
        self.profile = QComboBox()
        self.profile.setAccessibleName('Band profile shown')
        profile_label.setBuddy(self.profile)
        self.range_label = QLabel('Range')
        self.range = QComboBox()
        self.range.setAccessibleName('Frequency range shown in the chart')
        self.range_label.setBuddy(self.range)
        for widget in (profile_label, self.profile, self.range_label, self.range):
            row.addWidget(widget)
        row.addStretch()
        layout.addLayout(row)
        self.status = _label('', True)
        layout.addWidget(self.status)
        self.band_level_card = _label()
        self.band_level_card.setObjectName('surfaceContainer')
        layout.addWidget(self.band_level_card)
        self.noaa_card = _label()
        self.noaa_card.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.noaa_card)
        self.chart = BandChart()
        layout.addWidget(self.chart)
        self.table = _table(CHANNEL_COLUMNS, 'Channel activity')
        layout.addWidget(self.table, 1)
        # Takes the spare height when the chart and table are hidden (band-level profiles).
        self.filler = QWidget()
        self.filler.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
        layout.addWidget(self.filler, 1)
        self.profile.currentIndexChanged.connect(lambda _i: self._show_profile())
        self.range.currentIndexChanged.connect(lambda _i: self._show_range())
        self._show_profile()

    def show_survey(self, result, artifact_dir):
        self.result = result if isinstance(result, dict) else None
        self.artifact_dir = Path(artifact_dir) if artifact_dir else None
        self.profile.blockSignals(True)
        self.profile.clear()
        profiles = (self.result or {}).get('profiles') or []
        for record in profiles:
            suffix = '' if record.get('status') == 'complete' else ' (failed)'
            self.profile.addItem(f"{record.get('title', record.get('key'))}{suffix}", record.get('key'))
        self.profile.blockSignals(False)
        for widget in (self.profile_label, self.profile):
            widget.setVisible(self.profile.count() > 0)
        if not self.result:
            self.headline.setText(BAND_EMPTY)
            self.notes.setText('')
        else:
            failed = sum(1 for p in profiles if p.get('status') != 'complete')
            self.headline.setText(f"{len(profiles)} band profile{'s' if len(profiles) != 1 else ''} surveyed"
                                  + (f'; {failed} failed' if failed else '') +
                                  f". Busy % is calculated: the share of sweeps more than {self.result.get('threshold_db', 10):g} dB "
                                  f"above the noise floor (the {self.result.get('floor_percentile', 20)}th percentile of each sweep).")
            self.notes.setText('\n'.join(self.result.get('notes') or []))
        self._show_profile()

    def select_profile(self, key):
        index = self.profile.findData(key)
        if index >= 0:
            self.profile.setCurrentIndex(index)
            self._show_profile()

    def _record(self):
        key = self.profile.currentData()
        return next((p for p in (self.result or {}).get('profiles') or [] if p.get('key') == key), None)

    def _show_profile(self):
        record = self._record()
        band_level = bool(record and record.get('band_level_only'))
        self.band_level_card.setVisible(band_level)
        self.chart.setVisible(bool(record) and not band_level)
        self.table.setVisible(bool(record) and not band_level)
        self.range.setVisible(bool(record) and not band_level)
        self.range_label.setVisible(bool(record) and not band_level)
        self.noaa_card.setVisible(bool(record and record.get('key') == 'noaa'))
        self.filler.setVisible(not record or band_level)
        self.status.setText('')
        self.status.hide()
        if not record:
            _fill(self.table, [])
            self.chart.set_data([], [], [], [], 'No band survey loaded')
            return
        if record.get('status') != 'complete':
            self.status.setText(f"This profile did not complete: {record.get('error') or 'reason not recorded'}")
            self.status.show()
        if band_level:
            level = record.get('band_level') or {}
            busy, peak = level.get('busy_pct'), level.get('peak_excess_db')
            self.band_level_card.setText(
                f"{LAND_MOBILE}\n\nBusy: {_fmt(busy)}% of the band (calculated: bins above the threshold, averaged over sweeps)  •  Strongest: {_fmt(peak)} {AXIS} above the floor"
                f"  •  Sweeps analysed: {level.get('sweeps', 0)}" if busy is not None
                else f'{LAND_MOBILE}\n\nNot covered: no readable sweep for these bands.')
            return
        rows = record.get('channels') or []
        _fill(self.table, [[r['name'], r['grid'], r['centre_mhz'], r['busy_pct'] if r['busy_pct'] is not None else 'Not covered',
                            r['peak_excess_db'] if r['peak_excess_db'] is not None else 'Not covered', r['state']] for r in rows])
        if record.get('key') == 'noaa':
            self.noaa_card.setText(self._noaa_text(record))
        self.range.blockSignals(True)
        self.range.clear()
        for item in record.get('ranges') or []:
            text = f"{item['min_mhz']:g}–{item['max_mhz']:g} MHz"
            if self.range.findText(text) < 0:
                self.range.addItem(text, (item['min_mhz'], item['max_mhz']))
        self.range.blockSignals(False)
        self._show_range()

    def _noaa_text(self, record):
        lines = []
        for entry in record.get('noaa') or []:
            busy = '' if entry.get('busy_pct') is None else f" (busy {entry['busy_pct']:g}% of sweeps)"
            lines.append(f"{entry['channel']} {entry['centre_mhz']:.3f} MHz: {entry['state']}{busy}")
            for c in entry.get('candidates') or []:
                bearing = '' if c.get('bearing_deg') is None else f" at {c['bearing_deg']}°"
                lines.append(f"    {c['call_sign']} {c.get('site', '')}, {c['distance_km']:g} km{bearing}: {CANDIDATE}")
        heard = any(e.get('state') in ('Heard', 'Weak or intermittent') for e in record.get('noaa') or [])
        if heard and not self.result.get('noaa_reference'):
            lines.append(NO_REFERENCE)
        elif heard and not self.result.get('position_known'):
            lines.append(NO_POSITION)
        return '\n'.join(lines)

    def _csv_path(self, stored):
        path = Path(stored)
        if path.is_file():
            return path
        if self.artifact_dir is not None and (self.artifact_dir / path.name).is_file():
            return self.artifact_dir / path.name
        return None

    def _show_range(self):
        record = self._record()
        bounds = self.range.currentData()
        if not record or record.get('band_level_only') or not bounds:
            self.chart.set_data([], [], [], [], 'No sweep for this profile')
            return
        from .spectrum_traces import load_samples, traces
        low, high = bounds
        merged, missing = {}, 0
        for item in record.get('ranges') or []:
            if (item['min_mhz'], item['max_mhz']) != (low, high):
                continue
            path = self._csv_path(item.get('csv') or '')
            if path is None:
                missing += 1
                continue
            try:
                for freq, values in load_samples(path, low, high).items():
                    merged.setdefault(freq, []).extend(values)
            except (OSError, ValueError):
                missing += 1
        spans = [(r['low_mhz'], r['high_mhz'], r['name'], r['busy_pct']) for r in record.get('channels') or []]
        if not merged:
            self.chart.set_data([], [], [], spans, 'The sweep file for this range is not in this run\'s evidence.'
                                if missing else 'No readable sweep for this range.')
            return
        try:
            result = traces(merged)
        except ValueError as exc:
            self.chart.set_data([], [], [], spans, str(exc))
            return
        self.chart.set_data(result['frequencies_mhz'], result['median'], result['max'], spans)


class BluetoothPanel(QWidget):
    def __init__(self):
        super().__init__()
        self.result = None
        layout = QVBoxLayout(self)
        self.headline = _label(BLE_EMPTY)
        layout.addWidget(self.headline)
        self.notes = _label('', True)
        layout.addWidget(self.notes)
        self.table = _table(BLE_COLUMNS, 'Nearby Bluetooth devices')
        layout.addWidget(self.table, 1)
        actions = QHBoxLayout()
        self.include_names = QCheckBox('Include device names')
        self.include_names.setToolTip(NAMES_TIP)
        self.include_names.setAccessibleDescription(NAMES_TIP)
        self.export_button = QPushButton('Export Bluetooth CSV…')
        self.export_button.setAccessibleName('Export the Bluetooth device list as CSV')
        self.export_button.clicked.connect(self.choose_export)
        actions.addWidget(self.include_names)
        actions.addWidget(self.export_button)
        actions.addStretch()
        layout.addLayout(actions)
        self.show_scan(None)

    def show_scan(self, result):
        self.result = result if isinstance(result, dict) else None
        self.export_button.setEnabled(bool(self.result))
        if not self.result:
            self.headline.setText(BLE_EMPTY)
            self.notes.setText('')
            _fill(self.table, [])
            return
        counts = ', '.join(f'{n} {k}' for k, n in sorted((self.result.get('category_counts') or {}).items(), key=lambda i: -i[1]))
        strongest = self.result.get('strongest_rssi_dbm')
        self.headline.setText(
            f"About {self.result.get('device_count', 0)} devices advertised during a {self.result.get('scan_seconds')} s passive scan"
            + (f'; strongest {strongest} dBm (adapter-reported, uncalibrated)' if strongest is not None else '')
            + (f'. Categories (inferred): {counts}.' if counts else '.'))
        self.notes.setText('\n'.join(self.result.get('notes') or []))
        rows = []
        for d in self.result.get('devices') or []:
            kind = {True: 'random', False: 'public'}.get(d.get('random_address'), 'not reported')
            rows.append([d.get('short_address'), d.get('name') or '', d.get('category'), d.get('category_rule'),
                         ', '.join(d.get('company_ids') or []), ', '.join(d.get('services') or []), d.get('rssi_median'),
                         f"{d.get('rssi_min')} to {d.get('rssi_max')}", d.get('adverts'), kind])
        _fill(self.table, rows)

    def export_to(self, path):
        from .ble_scan import ble_csv
        Path(path).write_text(ble_csv(self.result, include_names=self.include_names.isChecked()), encoding='utf-8')

    def choose_export(self):
        if not self.result:
            return
        path, _ = QFileDialog.getSaveFileName(self, 'Export Bluetooth CSV', 'nearby-bluetooth.csv', 'CSV files (*.csv)')
        if path:
            try:
                self.export_to(path)
            except OSError as exc:
                QMessageBox.warning(self, 'Export failed', str(exc))


class WirelessSurveySettings(QWidget):
    """Configuration › Wireless survey. Values use the WirelessSurveyConfig keys."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.addWidget(_label('Band survey: receive-only spectrum receiver sweeps of the profiles ticked below. Nearby Bluetooth: '
                                'passive listening only. Both run when selected under Run diagnostic or in a survey step.', True))
        grid = QGridLayout()
        self.checks = {}
        for index, (key, profile) in enumerate(PROFILES.items()):
            title = profile.title + (' (band-level only)' if profile.band_level_only else '')
            check = QCheckBox(title)
            check.setAccessibleName(f'Survey profile: {title}')
            self.checks[key] = check
            grid.addWidget(check, index // 2, index % 2)
        layout.addLayout(grid)
        form = QFormLayout()
        self.duration = QComboBox()
        for key, seconds in DURATIONS.items():
            self.duration.addItem(f'{key.capitalize()} (about {seconds} s with every profile)', key)
        self.threshold = QDoubleSpinBox()
        self.threshold.setRange(3.0, 30.0)
        self.threshold.setDecimals(1)
        self.threshold.setSuffix(' dB above floor')
        self.ble_seconds = QSpinBox()
        self.ble_seconds.setRange(10, 60)
        self.ble_seconds.setSuffix(' s')
        for title, control in (('Survey length', self.duration), ('Busy threshold', self.threshold),
                               ('Bluetooth listening time', self.ble_seconds)):
            control.setAccessibleName(title)
            form.addRow(title, control)
        layout.addLayout(form)
        layout.addWidget(_label('Levels are relative dB from an uncalibrated receiver. Survey length is shared between the '
                                'ticked profiles; fewer profiles get more sweeps each.', True))
        self.save_button = QPushButton('Save wireless survey settings')
        self.save_button.setObjectName('primary')
        layout.addWidget(self.save_button, 0, Qt.AlignmentFlag.AlignLeft)
        self.feedback = _label('', True)
        layout.addWidget(self.feedback)
        layout.addStretch(1)

    def load(self, config):
        wireless = config.wireless
        for key, check in self.checks.items():
            check.setChecked(key in wireless.profiles)
        self.duration.setCurrentIndex(max(0, self.duration.findData(wireless.duration)))
        self.threshold.setValue(float(wireless.threshold_db))
        self.ble_seconds.setValue(int(wireless.ble_seconds))

    def signals(self):
        """Change signals, so the window can mark wireless edits as unsaved."""
        return ([check.toggled for check in self.checks.values()]
                + [self.duration.currentIndexChanged, self.threshold.valueChanged, self.ble_seconds.valueChanged])

    def values(self):
        return {'profiles': [key for key, check in self.checks.items() if check.isChecked()],
                'duration': self.duration.currentData(), 'threshold_db': float(self.threshold.value()),
                'ble_seconds': int(self.ble_seconds.value())}
