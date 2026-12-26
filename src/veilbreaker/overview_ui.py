"""Evidence-first command center backed by saved diagnostic data."""
import json
import math
import shutil
import sqlite3

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame, QHeaderView, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from . import core
from .display_labels import readable_text, status_label
from .survey_metrics import clean_metrics
from .ui_icons import brand_icon, set_button_icon, ui_icon
from .widgets import FlowLayout


def _label(value, name=None):
    item = QLabel(value)
    item.setWordWrap(True)
    if name:
        item.setObjectName(name)
    return item


def _action(title, callback, icon=None, primary=False):
    item = QPushButton(title)
    item.clicked.connect(callback)
    if primary:
        item.setObjectName('primary')
    if icon:
        set_button_icon(item, icon)
    return item


def _latest_metrics(row):
    """Only show finite, recognized values explicitly recorded on this run."""
    try:
        raw = row.get('metrics_json')
        if not isinstance(raw, str) or len(raw) > 2 * 1024 * 1024:
            return {}
        return clean_metrics(json.loads(raw))
    except (TypeError, ValueError, OverflowError):
        return {}


def _recorded_numbers(row):
    """Finite numbers recorded on the run, any key; never inferred."""
    try:
        raw = row.get('metrics_json')
        if not isinstance(raw, str) or len(raw) > 2 * 1024 * 1024:
            return {}
        values = json.loads(raw)
    except (TypeError, ValueError, OverflowError):
        return {}
    if not isinstance(values, dict):
        return {}
    return {key: value for key, value in values.items()
            if isinstance(key, str) and type(value) in (int, float) and math.isfinite(value)}


def _spectrum_lines(numbers):
    ranges = [key for key in numbers if key.startswith('sdr_') and key.endswith('_median_db')]
    excess = [value for key, value in numbers.items() if key.startswith('sdr_') and key.endswith('_peak_excess_db')]
    if not ranges:
        return []
    lines = [f'Ranges swept  {len(ranges)}']
    if excess:
        lines.append(f'Strongest peak  {max(excess):g} dB above median (relative)')
    return lines


class OverviewWorkspace(QWidget):
    """Compact overview; it does not initiate collectors or infer health."""

    def __init__(self, window):
        super().__init__()
        self.window = window
        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 22)
        outer.setSpacing(12)

        header = QHBoxLayout()
        window.overview_mark = QLabel()
        window.overview_mark.setAccessibleName('Veilbreaker emblem')
        window.overview_mark.setPixmap(brand_icon().pixmap(40, 40))
        header.addWidget(window.overview_mark)
        heading = QVBoxLayout()
        heading.setSpacing(2)
        heading.addWidget(_label('Overview', 'title'))
        heading.addWidget(_label('Operational overview · Evidence first', 'muted'))
        header.addLayout(heading, 1)
        outer.addLayout(header)

        actions = FlowLayout()
        actions.addWidget(_action('New investigation', lambda: window.show_workspace("Investigate"), 'investigate', True))
        actions.addWidget(_action('Import metrics…', window.import_metrics))
        actions.addWidget(_action('View evidence', lambda: window.show_workspace("Evidence"), 'evidence'))
        actions.addWidget(_action('Site surveys', lambda: window.show_workspace("Surveys"), 'surveys'))
        actions.addWidget(_action('Explore demo', window.show_demo))
        outer.addLayout(actions)

        status = QFrame()
        status.setObjectName('card')
        status_layout = QHBoxLayout(status)
        status_layout.setContentsMargins(14, 10, 14, 10)
        status_layout.addWidget(_label('WORKSPACE', 'eyebrow'))
        self.task_state = _label('Idle · no collection running', 'muted')
        status_layout.addWidget(self.task_state, 1)
        self.storage_state = _label('Storage unavailable', 'muted')
        self.storage_state.setWordWrap(False)
        status_layout.addWidget(self.storage_state)
        outer.addWidget(status)

        heading_row = QHBoxLayout()
        latest_heading = _label('Latest saved diagnostic', 'section')
        latest_heading.setWordWrap(False)
        heading_row.addWidget(latest_heading)
        self.latest_time = _label('No diagnostic saved yet', 'muted')
        self.latest_time.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        heading_row.addWidget(self.latest_time, 1)
        outer.addLayout(heading_row)
        outer.addWidget(_label('These are recorded values from one saved run, not current device status.', 'muted'))

        cards = FlowLayout(spacing=8)
        self.card_values = {}
        for key, title, icon in [
            ('network', 'Network / WAN', 'network'),
            ('wifi', 'Wi-Fi', 'wifi'),
            ('cellular', 'Cellular', 'cellular'),
            ('satellite', 'Satellite', 'starlink'),
            ('spectrum', 'RF spectrum', 'sdr'),
        ]:
            card = QFrame()
            card.setObjectName('card')
            card.setFixedWidth(190)
            card.setMinimumHeight(90)
            column = QVBoxLayout(card)
            column.setContentsMargins(12, 12, 12, 12)
            column.setSpacing(5)
            title_row = QHBoxLayout()
            mark = QLabel()
            mark.setPixmap(ui_icon(icon).pixmap(20, 20))
            mark.setAccessibleName(title + ' icon')
            title_row.addWidget(mark)
            title_row.addWidget(_label(title, 'section'), 1)
            column.addLayout(title_row)
            value = _label('No saved measurement', 'muted')
            column.addWidget(value, 1)
            self.card_values[key] = value
            cards.addWidget(card)
        outer.addLayout(cards)

        recent = QFrame()
        recent.setObjectName('card')
        recent_box = QVBoxLayout(recent)
        recent_box.setContentsMargins(14, 12, 14, 12)
        title_row = QHBoxLayout()
        title_row.addWidget(_label('Recent evidence', 'section'), 1)
        self.open_recent_button = _action('Open selected', self._open_recent, 'investigate')
        self.open_recent_button.setEnabled(False)
        title_row.addWidget(self.open_recent_button)
        title_row.addWidget(_action('View history', lambda: window.show_workspace("Evidence"), 'evidence'))
        recent_box.addLayout(title_row)
        self.recent_notice = _label('No saved diagnostics yet. Start an investigation or import metrics.', 'muted')
        recent_box.addWidget(self.recent_notice)
        self.recent = QTableWidget(0, 4)
        self.recent.setAccessibleName('Recent saved diagnostic evidence')
        self.recent.setHorizontalHeaderLabels(['Saved (UTC)', 'Site', 'Scenario', 'Assessment'])
        self.recent.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.recent.verticalHeader().hide()
        self.recent.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.recent.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.recent.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.recent.itemSelectionChanged.connect(self._update_recent_action)
        self.recent.itemActivated.connect(lambda *_: self._open_recent())
        self.recent.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.recent.setMinimumHeight(120)
        self.recent.setMaximumHeight(180)
        self.recent.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        recent_box.addWidget(self.recent)
        outer.addWidget(recent)

        quick = QFrame()
        quick.setObjectName('card')
        quick_box = QVBoxLayout(quick)
        quick_box.setContentsMargins(14, 12, 14, 12)
        quick_box.setSpacing(8)
        quick_box.addWidget(_label('Quick access', 'section'))
        quick_row = FlowLayout(spacing=8)
        self.quick_links = {}
        for title, icon, callback, tip in (
            ('Field calculators', 'tools', lambda: self._open_tool('calculators'),
             'Open the RF and link calculators in Tools.'),
            ('Spectrum inspector', 'sdr', self._open_spectrum,
             'View spectrum from the diagnostic currently loaded in Investigate.'),
            ('Cellular channels', 'cellular', lambda: self._open_tool('cell_channel'),
             'Convert ARFCN, EARFCN and NR-ARFCN channels in Tools.'),
            ('Readiness check', 'settings', lambda: window.show_configuration('Readiness'),
             'Open readiness checks in Configuration. Nothing runs until you choose a check.'),
            ('Offline data packs', 'settings', lambda: window.show_configuration('Offline data'),
             'Manage offline map and reference data in Configuration.'),
            ('Evidence history', 'evidence', lambda: window.show_workspace('Evidence'),
             'Search and open saved diagnostics.'),
        ):
            button = _action(title, callback, icon)
            button.setToolTip(tip)
            self.quick_links[title] = button
            quick_row.addWidget(button)
        quick_box.addLayout(quick_row)
        outer.addWidget(quick)

        from .gui import path_field
        location = QHBoxLayout()
        location.addWidget(_label('Saved evidence', 'muted'))
        window.overview_status = path_field('', 'Saved evidence folder')
        location.addWidget(window.overview_status, 1)
        outer.addLayout(location)
        outer.addWidget(_label('Hardware readiness and current connection state require an explicit check. Hypothesis rankings are not calibrated probabilities.', 'muted'))
        outer.addStretch(1)
        self.update_task(False)
        self.refresh()

    def _open_spectrum(self):
        self.window.show_workspace("Investigate")
        self.window.tabs.setCurrentWidget(self.window.spectrum_panel)

    def _open_tool(self, attribute):
        self.window.show_workspace("Tools")
        page = self.window.toolbox_page
        page.workspace_tabs.setCurrentWidget(getattr(page, attribute))

    def _update_recent_action(self):
        self.open_recent_button.setEnabled(bool(self.recent.selectedItems()))

    def _open_recent(self):
        item = self.recent.item(self.recent.currentRow(), 0)
        run_id = item.data(Qt.ItemDataRole.UserRole) if item and self.recent.selectedItems() else None
        if run_id:
            # Resolve the ID again: the run may have been moved to Trash since refresh.
            self.window.open_map_run(run_id)

    def update_task(self, busy):
        self.task_state.setText('Task in progress · see progress banner' if busy else 'Idle · no collection running')

    def refresh(self):
        try:
            storage_path = self.window.config.root
            while not storage_path.exists() and storage_path.parent != storage_path:
                storage_path = storage_path.parent
            space = shutil.disk_usage(storage_path)
            self.storage_state.setText(f'Storage free  {space.free / (1024 ** 3):.1f} GiB')
            self.storage_state.setToolTip('Available space on the filesystem containing the workspace.')
        except (OSError, ValueError, OverflowError):
            self.storage_state.setText('Storage unavailable')
        rows = []
        total = 0
        error = False
        try:
            if self.window.config.db_path.exists():
                store = core.VeilbreakerStore(self.window.config.db_path)
                try:
                    records, total = store.search_runs('', limit=4)
                    rows = [dict(record) for record in records]
                finally:
                    store.close()
        except (OSError, ValueError, TypeError, KeyError, sqlite3.Error):
            error = True
        latest = rows[0] if rows else None
        metrics = _latest_metrics(latest) if latest else {}

        def show(key, items):
            values = [f'{title}  {metrics[name]:g} {unit}' for name, title, unit in items if name in metrics]
            self.card_values[key].setText('\n'.join(values) if values else 'No saved measurement')

        show('network', [('latency_ms', 'Latency', 'ms'), ('packet_loss_pct', 'Loss', '%')])
        show('wifi', [('wifi_rssi_dbm', 'RSSI', 'dBm'), ('wifi_channel_util_pct', 'Channel use', '%')])
        cellular = [('rsrp', 'RSRP', 'dBm'), ('rsrq', 'RSRQ', 'dB'), ('sinr', 'SINR', 'dB')]
        if not any(name in metrics for name, _, _ in cellular):
            cellular = [('phone_lte_rsrp', 'Phone LTE RSRP', 'dBm'), ('phone_lte_rsrq', 'Phone LTE RSRQ', 'dB'),
                        ('phone_nr_rsrp', 'Phone NR SS-RSRP', 'dBm'), ('phone_nr_rsrq', 'Phone NR SS-RSRQ', 'dB'),
                        ('phone_nr_sinr', 'Phone NR SS-SINR', 'dB'),
                        ('live_phone_lte_rsrp', 'USB LTE RSRP', 'dBm'), ('live_phone_lte_rsrq', 'USB LTE RSRQ', 'dB'),
                        ('live_phone_nr_rsrp', 'USB NR SS-RSRP', 'dBm'), ('live_phone_nr_rsrq', 'USB NR SS-RSRQ', 'dB'),
                        ('live_phone_nr_sinr', 'USB NR SS-SINR', 'dB')]
        show('cellular', cellular)
        numbers = _recorded_numbers(latest) if latest else {}
        satellite = [f'{title}  {numbers[name]:g} {unit}' for name, title, unit in (
            ('satellite_latency_ms', 'Latency', 'ms'), ('satellite_packet_loss_pct', 'Loss', '%'),
            ('satellite_obstructed_pct', 'Obstructed', '%')) if name in numbers]
        self.card_values['satellite'].setText('\n'.join(satellite) or 'No saved measurement')
        self.card_values['spectrum'].setText('\n'.join(_spectrum_lines(numbers)) or 'No saved measurement')
        self.latest_time.setText(('Saved ' + str(latest.get('ts_utc', 'time unavailable'))) if latest else
                                 ('History unavailable' if error else 'No diagnostic saved yet'))
        self.recent.setRowCount(len(rows))
        self.recent.clearSelection()
        self.open_recent_button.setEnabled(False)
        for index, row in enumerate(rows):
            try:
                report = json.loads(row.get('report_json') or '{}')
                assessment = status_label(report.get('status', 'Not assessed')) if isinstance(report, dict) else 'Unavailable'
            except (ValueError, TypeError):
                assessment = 'Unavailable'
            for column, value in enumerate((row.get('ts_utc', 'Not recorded'), row.get('site_id', 'Not recorded'),
                                            readable_text(row.get('scenario', 'Not recorded')), assessment)):
                cell = QTableWidgetItem(str(value))
                cell.setToolTip(str(value))
                cell.setData(Qt.ItemDataRole.UserRole, row.get('run_id'))
                self.recent.setItem(index, column, cell)
        self.recent.setVisible(bool(rows))
        self.recent_notice.setText('Could not read saved evidence. Open Evidence to retry.' if error else
                                   f'{total} saved diagnostics · latest {len(rows)} shown' if rows else
                                   'No saved diagnostics yet. Start an investigation or import metrics.')
