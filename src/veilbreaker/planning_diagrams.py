"""Native schematics presenting saved planning calculations, without recalculation.

The display model keeps numeric snapshot facts separate from painter geometry.
Relative density markers are an explicitly labelled inverse-square comparison;
they are not additional measurement samples or a propagation prediction.
"""
import math
from collections.abc import Mapping

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QWidget


STATUS_LABEL = 'Schematic · calculated estimate'

# Snapshot contracts only: deliberately independent of the calculator dispatcher.
_CONTRACTS = {
    'rf_loss_stack': (
        'Passive loss chain',
        ('cable', 'connectors', 'splitters', 'attenuators', 'other'),
        ('Total passive loss (dB)', 'Power delivered (%)', 'Linear loss ratio')),
    'sinr_margin': (
        'Signal, interference and noise',
        ('signal', 'noise', 'interference', 'required_sinr'),
        ('Combined interference and noise (dBm)', 'SNR (dB)', 'SINR (dB)',
         'Margin above required SINR (dB)')),
    'doppler_shift': (
        'One-way radial Doppler', ('frequency', 'radial_speed'),
        ('One-way Doppler shift (Hz)', 'Fractional shift (ppm)', 'Received frequency (MHz)')),
    'power_density': (
        'Far-field inverse-square model', ('eirp', 'distance'),
        ('Power density (W/m²)', 'Power density (mW/cm²)', 'Plane-wave electric field (V/m)')),
    'propagation_delay': (
        'Cable transit · propagation only', ('length', 'velocity_factor'),
        ('Propagation speed (m/s)', 'One-way propagation delay (µs)',
         'Propagation-only two-way delay (µs)', 'Delay per metre (ns/m)')),
    'optical_attenuator': (
        'Optical receiver window',
        ('tx_min', 'tx_max', 'rx_sensitivity', 'rx_max', 'loss_min', 'loss_max', 'reserve'),
        ('Weakest receive power (dBm)', 'Strongest receive power (dBm)',
         'Minimum attenuation to avoid overload (dB)',
         'Maximum attenuation preserving reserve (dB)', 'Attenuator window headroom (dB)')),
}

_INPUT_LABELS = {
    'cable': 'Cable loss (dB)', 'connectors': 'Connector loss (dB)',
    'splitters': 'Splitter loss (dB)', 'attenuators': 'Attenuator loss (dB)',
    'other': 'Other passive loss (dB)', 'signal': 'Signal power (dBm)',
    'noise': 'Noise power (dBm)', 'interference': 'Interference power (dBm)',
    'required_sinr': 'Required SINR (dB)', 'frequency': 'Transmit frequency (MHz)',
    'radial_speed': 'Radial speed, positive closing (m/s)', 'eirp': 'EIRP (dBm)',
    'distance': 'Selected distance (m)', 'length': 'Cable length (m)',
    'velocity_factor': 'Velocity factor (fraction of c)', 'tx_min': 'Minimum TX (dBm)',
    'tx_max': 'Maximum TX (dBm)', 'rx_sensitivity': 'RX sensitivity (dBm)',
    'rx_max': 'Maximum RX (dBm)', 'loss_min': 'Minimum path loss (dB)',
    'loss_max': 'Maximum path loss (dB)', 'reserve': 'Reserve (dB)',
}


def _n(value):
    """Compact visual value; the accessible description retains full precision."""
    return format(value, '.5g')


def _numbers(values, keys):
    if not isinstance(values, Mapping):
        return None
    selected = {}
    for key in keys:
        value = values.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        try:
            if not math.isfinite(value):
                return None
        except OverflowError:
            return None
        selected[key] = value
    return selected


def diagram_data(snapshot):
    """Return detached presentation facts, or None for an unsupported snapshot.

    No missing numeric result is inferred or replaced by zero. The host can also
    pass None on input edits to clear the previous calculation immediately.
    """
    if not isinstance(snapshot, Mapping) or snapshot.get('kind') != 'calculated estimate':
        return None
    tool_id = snapshot.get('tool_id')
    if not isinstance(tool_id, str) or tool_id not in _CONTRACTS:
        return None
    title, input_keys, output_keys = _CONTRACTS[tool_id]
    values = _numbers(snapshot.get('inputs'), input_keys)
    outputs = _numbers(snapshot.get('outputs'), output_keys)
    if values is None or outputs is None:
        return None
    data = dict(kind=tool_id, title=title, status_label=STATUS_LABEL,
                inputs=values, outputs=outputs, shortfall=False)
    result = lambda index: outputs[output_keys[index]]
    notes = ''
    if tool_id == 'rf_loss_stack':
        data.update(losses=list(zip(('Cable', 'Connectors', 'Splitters', 'Attenuators', 'Other'),
                                    (values[key] for key in input_keys))),
                    total_loss=result(0), delivered_percent=result(1))
        summary = [f'Total passive loss: {_n(result(0))} dB',
                   f'Delivered: {_n(result(1))}% · loss ratio {_n(result(2))}']
    elif tool_id == 'sinr_margin':
        margin = result(3)
        data.update(powers=[('Signal', values['signal']), ('Noise', values['noise']),
                            ('Interference', values['interference']), ('I + N', result(0))],
                    required_sinr=values['required_sinr'], sinr=result(2), margin=margin,
                    shortfall=margin < 0)
        summary = [f'SINR {_n(result(2))} dB · required {_n(values["required_sinr"])} dB',
                   f'{"SINR shortfall" if margin < 0 else "SINR margin"}: {_n(margin)} dB']
        notes = 'Powers on a common dBm scale. Combined interference and noise uses the saved result.'
    elif tool_id == 'doppler_shift':
        speed = values['radial_speed']
        motion = 'closing' if speed > 0 else 'receding' if speed < 0 else 'stationary'
        data.update(motion=motion, shift_hz=result(0))
        summary = [f'{motion.capitalize()}: {_n(speed)} m/s · Δf {_n(result(0))} Hz',
                   f'Received: {_n(result(2))} MHz · one way']
        notes = 'Positive radial speed is closing. One-way shift; no radar doubling.'
    elif tool_id == 'power_density':
        data.update(distance_m=values['distance'], density_w_m2=result(0),
                    relative_density=[(0.5, 4), (1, 1), (2, 0.25)])
        summary = [f'At r = {_n(values["distance"])} m: {_n(result(0))} W/m²',
                   f'RMS electric field: {_n(result(2))} V/m']
        notes = 'Far-field directional EIRP model. Relative bars: r/2 = 4×, r = 1×, 2r = 0.25×. No exposure or LOS guarantee.'
    elif tool_id == 'propagation_delay':
        data.update(length_m=values['length'], one_way_us=result(1), two_way_us=result(2))
        summary = [f'One way: {_n(result(1))} µs · two way: {_n(result(2))} µs',
                   f'Speed: {_n(result(0))} m/s · {_n(result(3))} ns/m']
        notes = 'Propagation-only two-way delay; serialization, processing and queueing are separate.'
    else:
        lower = values['rx_sensitivity'] + values['reserve']
        if not math.isfinite(lower):
            return None
        minimum, maximum = result(2), result(3)
        # Canonical headroom may retain a shortfall below the precision of the
        # separately rounded interval endpoints. Present that saved conclusion.
        feasible = 0 <= minimum <= maximum and result(4) >= 0
        data.update(receive_interval=(result(0), result(1)),
                    allowable_rx=(lower, values['rx_max']),
                    attenuation_interval=(minimum, maximum), headroom=result(4),
                    feasible=feasible, shortfall=not feasible)
        summary = ([f'Attenuator window: {_n(minimum)} to {_n(maximum)} dB'] if feasible else
                   ['No feasible attenuator', f'Bounds: {_n(minimum)} to {_n(maximum)} dB'])
        summary.append(f'Headroom: {_n(result(4))} dB · reserve {_n(values["reserve"])} dB')
        notes = 'Unattenuated receive interval versus sensitivity plus reserve and overload limit. No component is selected.'
    labels = snapshot.get('input_labels')
    labels = labels if isinstance(labels, Mapping) else {}
    facts = [f'{labels.get(key) or _INPUT_LABELS[key]}: {value}' for key, value in values.items()]
    facts.extend(f'{label}: {value}' for label, value in outputs.items())
    method = snapshot.get('method')
    limitations = snapshot.get('limitations')
    data.update(summary=summary,
                description='; '.join([STATUS_LABEL, title, notes, *facts,
                                       f'Model: {method}' if isinstance(method, str) else 'Model: saved calculation',
                                       f'Limitations: {limitations}' if isinstance(limitations, str) else '',
                                       *summary]))
    return data


def diagram_rects(width, height):
    """Logical text/plot bounds used by the native painter at every width."""
    return {
        'status': QRectF(12, 6, max(0, width - 24), 17),
        'title': QRectF(12, 27, max(0, width - 24), 20),
        'plot': QRectF(16, 54, max(0, width - 32), max(0, height - 117)),
        'summary': QRectF(12, max(54, height - 55), max(0, width - 24), 45),
    }


_BG = '#111c29'
_PANEL = '#1a3041'
_LINE = '#355066'
_TEXT = '#e8f0f8'
_MUTED = '#a8bbcd'
_CYAN = '#55d7d0'
_AMBER = '#efba6a'


def _text(painter, rect, text, color=_TEXT, size=8, bold=False,
          alignment=Qt.AlignmentFlag.AlignLeft):
    font = QFont(painter.font())
    font.setPointSizeF(size)
    font.setBold(bold)
    painter.setFont(font)
    painter.setPen(QColor(color))
    fitted = QFontMetrics(font).elidedText(str(text), Qt.TextElideMode.ElideRight,
                                         max(0, int(rect.width())))
    painter.drawText(rect, alignment | Qt.AlignmentFlag.AlignVCenter, fitted)


def _arrow(painter, start, end, color=_CYAN, dashed=False):
    painter.setPen(QPen(QColor(color), 1.6,
                        Qt.PenStyle.DashLine if dashed else Qt.PenStyle.SolidLine))
    painter.drawLine(start, end)
    dx, dy = end.x() - start.x(), end.y() - start.y()
    magnitude = math.hypot(dx, dy)
    if magnitude < 1:
        return
    ux, uy = dx / magnitude, dy / magnitude
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(color))
    painter.drawPolygon(QPolygonF([end,
        QPointF(end.x() - 5 * ux + 3 * uy, end.y() - 5 * uy - 3 * ux),
        QPointF(end.x() - 5 * ux - 3 * uy, end.y() - 5 * uy + 3 * ux)]))


class PlanningDiagram(QWidget):
    """Compact, responsive schematic for one of the six planning snapshots."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.data = None
        self.setMinimumHeight(220)
        self.setMaximumHeight(240)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setAccessibleName('Planning diagram. Schematic · calculated estimate')
        self.hide()

    def sizeHint(self):
        return QSize(600, 230)

    def set_snapshot(self, snapshot):
        self.data = diagram_data(snapshot)
        self.setAccessibleDescription(self.data['description'] if self.data else '')
        self.setToolTip(self.data['description'] if self.data else '')
        self.setVisible(self.data is not None)
        self.update()

    def paintEvent(self, event):
        if self.data is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(_LINE), 1))
        painter.setBrush(QColor(_BG))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), 8, 8)
        regions = diagram_rects(self.width(), self.height())
        _text(painter, regions['status'], STATUS_LABEL, _CYAN, 8)
        _text(painter, regions['title'], self.data['title'], size=9, bold=True)
        drawers = {
            'rf_loss_stack': self._losses,
            'sinr_margin': self._powers,
            'doppler_shift': self._motion,
            'power_density': self._density,
            'propagation_delay': self._transit,
            'optical_attenuator': self._optical,
        }
        drawers[self.data['kind']](painter, regions['plot'])
        summary = regions['summary']
        for index, line in enumerate(self.data['summary']):
            color = _AMBER if self.data['shortfall'] else _CYAN
            _text(painter, QRectF(summary.left(), summary.top() + 14 * index,
                                summary.width(), 14), line, color, 7.7)
        painter.end()

    def _losses(self, painter, plot):
        narrow = plot.width() < 450
        gap = 3 if narrow else 12
        for index, (label, value) in enumerate(self.data['losses']):
            if narrow:
                height = (plot.height() - gap * 4) / 5
                rect = QRectF(plot.left(), plot.top() + index * (height + gap), plot.width(), height)
            else:
                width = (plot.width() - gap * 4) / 5
                rect = QRectF(plot.left() + index * (width + gap), plot.center().y() - 29, width, 58)
            painter.setBrush(QColor(_PANEL))
            painter.setPen(QPen(QColor(_LINE), 1))
            painter.drawRoundedRect(rect, 4, 4)
            if narrow:
                _text(painter, rect.adjusted(7, 0, -75, 0), label, _MUTED, 7.7)
                _text(painter, QRectF(rect.right() - 70, rect.top(), 63, rect.height()),
                      f'{_n(value)} dB', _CYAN, 7.7, alignment=Qt.AlignmentFlag.AlignRight)
            else:
                _text(painter, rect.adjusted(4, 2, -4, -29), label, _MUTED, 8,
                      alignment=Qt.AlignmentFlag.AlignCenter)
                _text(painter, rect.adjusted(4, 26, -4, -3), f'{_n(value)} dB', _CYAN, 9,
                      alignment=Qt.AlignmentFlag.AlignCenter)
                if index < 4:
                    _arrow(painter, QPointF(rect.right() + 2, rect.center().y()),
                           QPointF(rect.right() + gap - 2, rect.center().y()))

    def _powers(self, painter, plot):
        powers = self.data['powers']
        low, high = min(value for _, value in powers), max(value for _, value in powers)
        span = high - low or 1
        chart_left, chart_right = plot.left() + 70, plot.right() - 70
        for index, (label, value) in enumerate(powers):
            row = QRectF(plot.left(), plot.top() + index * plot.height() / 4,
                         plot.width(), plot.height() / 4)
            y = row.center().y()
            _text(painter, QRectF(row.left(), row.top(), 66, row.height()), label, _MUTED, 7.7)
            painter.setPen(QPen(QColor(_LINE), 2))
            painter.drawLine(QPointF(chart_left, y), QPointF(chart_right, y))
            x = chart_left + (chart_right - chart_left) * (value - low) / span
            color = _CYAN if index == 0 else _AMBER if index == 3 else '#7799b6'
            painter.setPen(QPen(QColor(color), 3))
            painter.drawLine(QPointF(chart_left, y), QPointF(x, y))
            painter.setBrush(QColor(color))
            painter.drawEllipse(QPointF(x, y), 2.5, 2.5)
            _text(painter, QRectF(plot.right() - 67, row.top(), 67, row.height()),
                  f'{_n(value)} dBm', color, 7.5, alignment=Qt.AlignmentFlag.AlignRight)

    def _motion(self, painter, plot):
        left, right = plot.left() + 18, plot.right() - 18
        y = plot.top() + 41
        _text(painter, QRectF(plot.left(), plot.top(), plot.width() / 2, 20), 'Transmitter', _MUTED)
        _text(painter, QRectF(plot.center().x(), plot.top(), plot.width() / 2, 20),
              'Receiver', _MUTED, alignment=Qt.AlignmentFlag.AlignRight)
        for x in (left, right):
            painter.setBrush(QColor(_PANEL))
            painter.setPen(QPen(QColor(_CYAN), 1.5))
            painter.drawEllipse(QPointF(x, y), 8, 8)
        _arrow(painter, QPointF(left + 13, y), QPointF(right - 13, y), dashed=True)
        motion = self.data['motion']
        y = plot.top() + 80
        if motion != 'stationary':
            start, end = plot.center().x() - 25, plot.center().x() + 25
            if motion == 'closing':
                start, end = end, start
            _arrow(painter, QPointF(start, y), QPointF(end, y), _AMBER)
        _text(painter, QRectF(plot.left(), plot.bottom() - 19, plot.width(), 19),
              f'Relative motion: {motion}', _AMBER, 7.7, alignment=Qt.AlignmentFlag.AlignCenter)

    def _density(self, painter, plot):
        baseline = plot.bottom() - 20
        labels = ('r/2', 'r · selected', '2r')
        for index, ((_, relative), label) in enumerate(zip(self.data['relative_density'], labels)):
            column = QRectF(plot.left() + index * plot.width() / 3, plot.top(), plot.width() / 3, plot.height())
            x = column.center().x()
            height = (plot.height() - 41) * relative / 4
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(_CYAN if index == 1 else '#355e72'))
            painter.drawRoundedRect(QRectF(x - 13, baseline - height, 26, height), 3, 3)
            _text(painter, QRectF(column.left(), baseline - height - 19, column.width(), 18),
                  f'{_n(relative)}×', _CYAN if index == 1 else _MUTED, 8,
                  alignment=Qt.AlignmentFlag.AlignCenter)
            _text(painter, QRectF(column.left(), baseline + 1, column.width(), 19), label,
                  _CYAN if index == 1 else _MUTED, 7.5, alignment=Qt.AlignmentFlag.AlignCenter)

    def _transit(self, painter, plot):
        left, right = plot.left() + 8, plot.right() - 8
        cable = QRectF(left, plot.center().y() - 13, right - left, 26)
        painter.setBrush(QColor(_PANEL))
        painter.setPen(QPen(QColor(_CYAN), 1))
        painter.drawRoundedRect(cable, 5, 5)
        values = self.data['inputs']
        _text(painter, cable.adjusted(6, 0, -6, 0),
              f'{_n(values["length"])} m · VF {_n(values["velocity_factor"])}',
              _TEXT, 8, alignment=Qt.AlignmentFlag.AlignCenter)
        _arrow(painter, QPointF(left, cable.top() - 12), QPointF(right, cable.top() - 12))
        _text(painter, QRectF(left, plot.top(), right - left, 18), 'One-way transit',
              _MUTED, 7.7, alignment=Qt.AlignmentFlag.AlignCenter)
        _arrow(painter, QPointF(right, cable.bottom() + 13), QPointF(left, cable.bottom() + 13), _AMBER)
        _text(painter, QRectF(left, plot.bottom() - 17, right - left, 17), 'Return · propagation only',
              _MUTED, 7.7, alignment=Qt.AlignmentFlag.AlignCenter)

    def _optical(self, painter, plot):
        receive, allowable = self.data['receive_interval'], self.data['allowable_rx']
        low, high = min(*receive, *allowable) - 1, max(*receive, *allowable) + 1
        span = high - low
        for index, (label, interval, color) in enumerate((
                ('Unattenuated RX', receive, _CYAN), ('RX limits with reserve', allowable, _AMBER))):
            row_top = plot.top() + index * plot.height() / 2
            _text(painter, QRectF(plot.left(), row_top, plot.width(), 16), label, _MUTED, 7.6)
            y = row_top + 24
            painter.setPen(QPen(QColor(_LINE), 4))
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            x1 = plot.left() + plot.width() * (interval[0] - low) / span
            x2 = plot.left() + plot.width() * (interval[1] - low) / span
            painter.setPen(QPen(QColor(color), 8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
            painter.drawLine(QPointF(x1, y), QPointF(x2, y))
            for x in (x1, x2):
                painter.setPen(QPen(QColor(color), 1))
                painter.drawLine(QPointF(x, y - 7), QPointF(x, y + 7))
            half = plot.width() / 2
            _text(painter, QRectF(plot.left(), row_top + 33, half, 16),
                  f'{_n(interval[0])} dBm', color, 7.4)
            _text(painter, QRectF(plot.left() + half, row_top + 33, half, 16),
                  f'{_n(interval[1])} dBm', color, 7.4, alignment=Qt.AlignmentFlag.AlignRight)
