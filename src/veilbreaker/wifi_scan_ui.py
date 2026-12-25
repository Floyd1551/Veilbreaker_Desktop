"""Nearby Wi-Fi result section: plain summary, channel chart and AP table."""
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QHeaderView, QLabel, QSizePolicy, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

EMPTY = 'Not run. Select Nearby Wi-Fi under Run diagnostic, then run.'
COLUMNS = ['Network', 'BSSID', 'Band', 'Band source', 'Channel', 'Signal quality %', 'Radio', 'Security']


class ChannelChart(QWidget):
    """Access points per channel; overlapping 2.4 GHz neighbours stacked in a lighter shade."""

    def __init__(self):
        super().__init__()
        self._bars = []
        self.connected_channel = None
        self.band = None
        self.setMinimumHeight(220)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setAccessibleName('Channel chart: no scan loaded')

    def set_rows(self, rows, band, connected_channel=None):
        self.band = band
        self.connected_channel = connected_channel
        self._bars = [(r['channel'], r['aps'], r['overlapping_aps']) for r in rows if r['band'] == band]
        top = sorted(self._bars, key=lambda bar: (-bar[1], bar[0]))[:3]
        described = ', '.join(f'channel {c}: {n} access points' for c, n, _o in top) or 'no access points'
        self.setAccessibleName(f'Channel chart for {band}. Busiest: {described}.')
        self.update()

    def bars(self):
        return list(self._bars)

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor('#0d1822'))
        plot = QRectF(44, 16, max(1, self.width() - 60), max(1, self.height() - 56))
        painter.fillRect(plot, QColor('#07131a'))
        painter.setPen(QPen(QColor('#38515d'), 1))
        painter.drawRect(plot)
        if not self._bars:
            painter.setPen(QColor('#a9bdc8'))
            painter.drawText(plot, Qt.AlignmentFlag.AlignCenter, 'No access points placed on this band')
            return
        peak = max(aps + overlap for _c, aps, overlap in self._bars) or 1
        if self.band == '2.4 GHz':
            # Place 2.4 GHz bars by channel number so 5 MHz spacing and overlap are visible.
            first, last = 1, max(11, max(c for c, _a, _o in self._bars))
            slot = plot.width() / (last - first + 1)
            positions = [c - first for c, _a, _o in self._bars]
        else:
            slot = plot.width() / len(self._bars)
            positions = list(range(len(self._bars)))
        width = max(4.0, min(36.0, slot * 0.6))
        for step in range(peak + 1):
            if peak > 8 and step % max(1, peak // 4):
                continue
            y = plot.bottom() - step / peak * plot.height()
            painter.setPen(QPen(QColor('#243945'), 1))
            painter.drawLine(plot.left(), y, plot.right(), y)
            painter.setPen(QColor('#a9bdc8'))
            painter.drawText(QRectF(0, y - 9, 38, 18), Qt.AlignmentFlag.AlignRight, str(step))
        for index, (channel, aps, overlap) in zip(positions, self._bars):
            x = plot.left() + slot * index + (slot - width) / 2
            own = aps / peak * plot.height()
            shared = overlap / peak * plot.height()
            painter.fillRect(QRectF(x, plot.bottom() - own, width, own), QColor('#36dce4'))
            painter.fillRect(QRectF(x, plot.bottom() - own - shared, width, shared), QColor(54, 220, 228, 80))
            if channel == self.connected_channel:
                painter.setPen(QPen(QColor('#f3d06e'), 2))
                painter.drawRect(QRectF(x - 2, plot.bottom() - own - shared - 2, width + 4, own + shared + 2))
            painter.setPen(QColor('#a9bdc8'))
            painter.drawText(QRectF(x - 12, plot.bottom() + 4, width + 24, 18), Qt.AlignmentFlag.AlignCenter, str(channel))
        painter.drawText(QRectF(0, self.height() - 20, self.width(), 18), Qt.AlignmentFlag.AlignCenter,
                         'Channel  •  Solid: access points on the channel  •  Light: overlapping neighbours  •  Gold outline: your connection')


class WiFiScanPanel(QWidget):
    def __init__(self):
        super().__init__()
        self.scan = None
        layout = QVBoxLayout(self)
        self.headline = QLabel(EMPTY)
        self.headline.setWordWrap(True)
        self.next_step = QLabel('')
        self.next_step.setObjectName('muted')
        self.next_step.setWordWrap(True)
        layout.addWidget(self.headline)
        layout.addWidget(self.next_step)
        row = QHBoxLayout()
        self.band_label = band_label = QLabel('Band')
        self.band = QComboBox()
        self.band.setAccessibleName('Band shown in the channel chart')
        band_label.setBuddy(self.band)
        self.band.currentTextChanged.connect(self._show_band)
        row.addWidget(band_label)
        row.addWidget(self.band)
        row.addStretch()
        layout.addLayout(row)
        self.chart = ChannelChart()
        layout.addWidget(self.chart)
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setAccessibleName('Nearby access points')
        self.table.setMinimumHeight(180)
        layout.addWidget(self.table, 1)

    def _band_picker_visible(self):
        for widget in (self.band_label, self.band):
            widget.setVisible(self.band.count() > 0)

    def show_scan(self, scan):
        self.scan = scan if isinstance(scan, dict) else None
        self.table.setSortingEnabled(False)
        self.table.setRowCount(0)
        self.band.blockSignals(True)
        self.band.clear()
        self.band.blockSignals(False)
        self._band_picker_visible()
        if not self.scan:
            self.headline.setText(EMPTY)
            self.next_step.setText('')
            self.chart.set_rows([], None)
            return
        summary = self.scan.get('summary') or {}
        self.headline.setText(summary.get('headline', ''))
        self.next_step.setText(summary.get('next_step', ''))
        aps = self.scan.get('aps') or []
        self.table.setRowCount(len(aps))
        for row, ap in enumerate(aps):
            values = [ap.get('ssid') or '(hidden network)', ap.get('bssid') or '', ap.get('band') or 'Not reported',
                      ap.get('band_source') or 'Not reported', ap.get('channel'), ap.get('signal_pct'),
                      ap.get('radio_type') or 'Not reported', ap.get('authentication') or 'Not reported']
            for column, value in enumerate(values):
                item = QTableWidgetItem()
                if isinstance(value, (int, float)):
                    item.setData(Qt.ItemDataRole.DisplayRole, value)
                else:
                    item.setText('Not reported' if value is None else str(value))
                self.table.setItem(row, column, item)
        self.table.setSortingEnabled(True)
        bands = []
        for entry in self.scan.get('congestion') or []:
            if entry['band'] not in bands:
                bands.append(entry['band'])
        self.band.blockSignals(True)
        self.band.addItems(bands)
        self._band_picker_visible()
        connected = self.scan.get('connected')
        if connected and connected[0] in bands:
            self.band.setCurrentText(connected[0])
        self.band.blockSignals(False)
        self._show_band(self.band.currentText())

    def _show_band(self, band):
        if not self.scan:
            return
        connected = self.scan.get('connected')
        channel = connected[1] if connected and connected[0] == band else None
        self.chart.set_rows(self.scan.get('congestion') or [], band, connected_channel=channel)
