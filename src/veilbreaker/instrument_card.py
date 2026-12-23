"""One instrument's live card: connection controls, health, radar view and value table."""
import json

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QHeaderView, QLabel, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout)

from .radar_protocols import LD2450_SPEED_UNIT, LD6004_SPEED_UNIT, MODELS
from .radar_view import RadarView, derived

NOTICE = 'Sensor-reported values. Veilbreaker only listens; it never sends anything to the device.'
LD6004_NOTICE = 'Data format is community-documented, not published by Hi-Link.'
NO_FRAMES = 'No valid frames: check wiring, power and baud rate'
DERIVED = 'Distance, angle and horizontal distance are calculated from sensor-reported coordinates.'
STATES = {'disconnected': 'Disconnected', 'connecting': 'Connecting…', 'connected': 'Connected', 'error': 'Error'}


def _label(text, name='muted'):
    widget = QLabel(text)
    widget.setWordWrap(True)
    widget.setObjectName(name)
    return widget


class DeviceCard(QFrame):
    connect_requested = Signal(int)
    disconnect_requested = Signal(int)

    def __init__(self, index, device):
        super().__init__()
        self.index = index
        self.device = device
        self.state = 'disconnected'
        self.setObjectName('card')
        self.setMinimumWidth(360)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)
        name = device.name or f'Device {index + 1}'
        source = 'command' if device.model == 'json_lines' and device.json_command else (device.port or 'no port')
        baud = device.effective_baud() if hasattr(device, 'effective_baud') else device.baudrate
        mounting = '' if device.model == 'json_lines' else f' · {device.mounting.capitalize()} mounting (operator-stated)'
        layout.addWidget(_label(name, 'section'))
        layout.addWidget(_label(f'{MODELS.get(device.model, device.model)} · {source} · {baud} baud{mounting}'))
        self.notice = _label(NOTICE + (' ' + LD6004_NOTICE if device.model == 'hlk_ld6004' else ''))
        layout.addWidget(self.notice)
        controls = QHBoxLayout()
        self.connect_button = QPushButton('Connect')
        self.connect_button.setObjectName('primary')
        self.connect_button.clicked.connect(lambda: self.connect_requested.emit(self.index))
        self.disconnect_button = QPushButton('Disconnect')
        self.disconnect_button.clicked.connect(lambda: self.disconnect_requested.emit(self.index))
        self.state_label = _label('Disconnected', 'collectorState')
        controls.addWidget(self.connect_button)
        controls.addWidget(self.disconnect_button)
        controls.addWidget(self.state_label, 1)
        layout.addLayout(controls)
        self.health_label = _label('Not connected.')
        self.health_label.setAccessibleName(f'{name} link health')
        layout.addWidget(self.health_label)
        if device.model == 'json_lines':
            self.view = None
            headers = ['Field', 'Value']
            tips = headers
        else:
            self.view = RadarView(device.mounting)
            layout.addWidget(self.view, 3)
            ceiling = device.mounting == 'ceiling'
            z = device.model == 'hlk_ld6004'
            headers = ['x', 'y'] + (['z'] if z else []) + ['Dist.', 'Horiz.' if ceiling else 'Angle', 'Speed']
            tips = (['x (m), sensor-reported', 'y (m), sensor-reported'] + (['z (m), sensor-reported'] if z else [])
                    + ['Distance (m), calculated', 'Horizontal distance (m), calculated' if ceiling else 'Angle (°), calculated',
                       'Speed, sensor-reported'])
        self.table = QTableWidget(0, len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        for column, tip in enumerate(tips):
            self.table.horizontalHeaderItem(column).setToolTip(tip)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setStyleSheet('QHeaderView::section { padding: 8px 4px; }')
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header.setTextElideMode(Qt.TextElideMode.ElideRight)
        # Radar rows are labelled with the target slot in the row header; JSON fields need none.
        self.table.verticalHeader().setVisible(device.model != 'json_lines')
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setMinimumHeight(156)  # styled header (~46 px) plus three 30 px rows: an LD2450 reports up to three targets
        self.table.setAccessibleName(f'{name} values')
        layout.addWidget(self.table, 1)
        self.zones_label = _label('')
        self.zones_label.setVisible(device.model == 'hlk_ld6004')
        layout.addWidget(self.zones_label)
        unit = {'hlk_ld2450': LD2450_SPEED_UNIT, 'hlk_ld6004': LD6004_SPEED_UNIT}.get(device.model)
        self.units_label = _label(f'Positions and distances in metres, angle in degrees. Speed: {unit}. {DERIVED}' if unit else 'Latest sensor-reported object, field by field.')
        layout.addWidget(self.units_label)
        self.set_state('disconnected')

    def set_state(self, state, message=''):
        self.state = state
        self.state_label.setText(STATES.get(state, state) + (f': {message}' if message else ''))
        self.connect_button.setEnabled(state in ('disconnected', 'error'))
        self.disconnect_button.setEnabled(state in ('connecting', 'connected'))

    def reset(self):
        self.table.setRowCount(0)
        self.zones_label.setText('')
        if self.view is not None:
            self.view.clear()
        self.health_label.setText('Not connected.')

    def set_health(self, fps, frames, rejected, discarded, since_last_s):
        parts = [f'{fps:.1f} frames/s', f'{frames:,} frames', f'{rejected:,} rejected', f'{discarded:,} bytes discarded']
        if since_last_s is not None and since_last_s >= 1.0:
            parts.append(f'no valid frame for {since_last_s:.1f} s')
        text = ' · '.join(parts)
        if self.state == 'connected' and since_last_s is not None and since_last_s > 3.0:
            text = NO_FRAMES + '. ' + text
        self.health_label.setText(text)

    def apply(self, t, events):
        for event in events:
            if event['kind'] == 'targets':
                self._show_targets(t, event['targets'])
            elif event['kind'] == 'presence':
                states = ' · '.join(f'Zone {i + 1} {"occupied" if occupied else "empty"}' for i, occupied in enumerate(event['zones']))
                self.zones_label.setText('Zones (sensor-reported): ' + states)
            elif event['kind'] == 'object':
                self._show_object(event['object'])

    def _show_targets(self, t, targets):
        if self.view is not None:
            self.view.set_targets(t, targets)
        self.table.setRowCount(len(targets))
        for row, target in enumerate(targets):
            extra = derived(target, self.device.mounting)
            self.table.setVerticalHeaderItem(row, QTableWidgetItem(str(target['slot'])))
            values = [f"{target['x_m']:.2f}", f"{target['y_m']:.2f}"]
            if self.device.model == 'hlk_ld6004':
                values.append('' if target.get('z_m') is None else f"{target['z_m']:.2f}")
            values.append(f"{extra['distance_m']:.2f}")
            values.append(f"{extra['horizontal_m']:.2f}" if 'horizontal_m' in extra else f"{extra['angle_deg']:.1f}")
            values.append(str(target['speed']))
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
                self.table.setItem(row, column, item)

    def _show_object(self, value):
        self.table.setRowCount(len(value))
        for row, (key, item) in enumerate(value.items()):
            text = item if isinstance(item, str) else json.dumps(item, ensure_ascii=False)
            self.table.setItem(row, 0, QTableWidgetItem(str(key)))
            self.table.setItem(row, 1, QTableWidgetItem(text[:120]))
