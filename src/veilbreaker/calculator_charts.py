"""Charts for calculator results.

Every plotted value comes from ``field_tools.calculate`` (curves re-run the
calculator over a sweep) or from the snapshot's own inputs and outputs
(budgets, layouts and scales). Charts describe calculated estimates only;
nothing here is a measurement.
"""
import math

from . import field_tools

NOTICE = 'Calculated from entered values · not a measurement'
SWEEP_POINTS = 41


def _fmt(value):
    return format(value, '.4g')


def _label(value):
    """Readable number for on-chart labels (thousands separators for large values)."""
    if 1e4 <= abs(value) < 1e15:
        return f'{value:,.0f}'
    return _fmt(value)


def _unit(axis_label):
    unit = axis_label[axis_label.rfind('(') + 1:-1] if axis_label.endswith(')') else ''
    return {'degrees': '°', 'ratio to 1': ':1'}.get(unit, unit)


def _with_unit(value, unit):
    return f'{_label(value)}{unit}' if unit in ('%', '°', ':1') else f'{_label(value)} {unit}'.strip()


# tool id -> (swept input, x source, y output, title, x label, y label, log x, log y)
# x source is ('input', key) or ('output', key).
_CURVES = {
    'fspl': ('distance', ('input', 'distance'), 'Free-space path loss (dB)', 'Free-space path loss over distance',
             'Distance (km)', 'Path loss (dB)', True, False),
    'noise': ('bandwidth', ('input', 'bandwidth'), 'Thermal noise (dBm)', 'Thermal noise over bandwidth',
              'Noise bandwidth (MHz)', 'Thermal noise (dBm)', True, False),
    'cable_loss': ('length', ('input', 'length'), 'Total feed loss (dB)', 'Feed loss over cable length',
                   'Cable length (m)', 'Total feed loss (dB)', False, False),
    'return_loss': ('return_loss', ('output', 'VSWR'), 'Reflected power (%)', 'Reflected power over VSWR',
                    'VSWR (ratio to 1)', 'Reflected power (%)', True, False),
    'vswr': ('vswr', ('input', 'vswr'), 'Reflected power (%)', 'Reflected power over VSWR',
             'VSWR (ratio to 1)', 'Reflected power (%)', True, False),
    'polarization': ('angle', ('input', 'angle'), 'Relative received power (%)', 'Received power over polarization angle',
                     'Polarization angle difference (degrees)', 'Relative received power (%)', False, False),
    'tcp_bdp': ('rtt', ('input', 'rtt'), 'Bandwidth-delay product (bytes)', 'Bandwidth-delay product over round-trip time',
                'Round-trip time (ms)', 'Bandwidth-delay product (bytes)', True, True),
    'tcp_window_rate': ('rtt', ('input', 'rtt'), 'Window-limited rate (Mbit/s)', 'Window-limited rate over round-trip time',
                        'Round-trip time (ms)', 'Window-limited rate (Mbit/s)', True, True),
}


def _sweep_values(field, value, log):
    if log:
        if value <= 0:
            return [value]
        low, high = math.log10(value * .1), math.log10(value * 10)
        raw = [10 ** (low + (high - low) * i / (SWEEP_POINTS - 1)) for i in range(SWEEP_POINTS)]
    else:
        low = 0.0 if field.key == 'angle' else field.minimum
        high = 90.0 if field.key == 'angle' else (2 * value if value > low else 2 * field.default)
        raw = [low + (high - low) * i / (SWEEP_POINTS - 1) for i in range(SWEEP_POINTS)]
    clamped = {min(field.maximum, max(field.minimum, point)) for point in raw}
    clamped.add(value)
    return sorted(clamped)


def _pick(result, source):
    kind, key = source
    return result['inputs'][key] if kind == 'input' else result['outputs'].get(key)


def _curve(snapshot):
    tool_id = snapshot['tool_id']
    sweep_key, x_source, y_key, title, x_label, y_label, log_x, log_y = _CURVES[tool_id]
    field = next(item for item in field_tools.REGISTRY[tool_id].fields if item.key == sweep_key)
    entered = snapshot['inputs'][sweep_key]
    points = []
    for value in _sweep_values(field, entered, log_x):
        try:
            result = field_tools.calculate(tool_id, {**snapshot['inputs'], sweep_key: value})
        except ValueError:
            continue
        x, y = _pick(result, x_source), result['outputs'].get(y_key)
        if x is None or y is None or not (math.isfinite(x) and math.isfinite(y)):
            continue
        if (log_x and x <= 0) or (log_y and y <= 0):
            continue
        points.append((x, y))
    if not points:
        return None
    points.sort()
    marker = (_pick(snapshot, x_source), snapshot['outputs'][y_key])
    if not all(math.isfinite(value) for value in marker):
        return None
    chart = {'kind': 'curve', 'title': title, 'x_label': x_label, 'y_label': y_label,
             'log_x': log_x, 'log_y': log_y, 'x': [p[0] for p in points], 'y': [p[1] for p in points],
             'marker': marker,
             'marker_label': f'{_with_unit(marker[0], _unit(x_label))} → {_with_unit(marker[1], _unit(y_label))}', 'cap': None, 'cap_label': None,
             'annotations': [], 'notice': NOTICE}
    if tool_id == 'fspl':
        chart['annotations'].append('+6 dB per doubling of distance')
    elif tool_id == 'noise':
        receiver = snapshot['outputs']['Input-referred receiver noise (dBm)']
        chart['annotations'].append(
            f'Input-referred receiver noise at {_fmt(entered)} MHz: {_fmt(receiver)} dBm '
            f'({_fmt(receiver - marker[1])} dB above thermal, from the noise figure)')
    elif tool_id == 'tcp_window_rate':
        chart['cap'] = snapshot['inputs']['path_rate']
        chart['cap_label'] = 'Path rate ceiling'
    chart['summary'] = (f'{title}. At {x_label.lower()} {_fmt(marker[0])}, '
                        f'{y_label.lower()} is {_fmt(marker[1])}. {NOTICE}.')
    return chart


def _steps(snapshot):
    v, outputs = snapshot['inputs'], snapshot['outputs']
    changes = [('TX power', v['tx_power']), ('TX antenna gain', v['tx_gain']), ('TX feed loss', -v['tx_loss'])]
    if snapshot['tool_id'] == 'link_budget':
        changes += [('Path loss', -v['path_loss']), ('RX antenna gain', v['rx_gain']),
                    ('RX feed loss', -v['rx_loss']), ('Additional loss', -v['other_loss'])]
        title, final_label = 'Link budget', 'Received (est.)'
        final = outputs['Estimated received power (dBm)']
        reference, reference_label = v['sensitivity'], 'Receiver sensitivity'
        shortfall = outputs['Margin above sensitivity (dB)'] < 0
    else:
        title, final_label = 'EIRP build-up', 'EIRP'
        final = outputs['EIRP (dBm)']
        reference = reference_label = None
        shortfall = False
    steps, running = [], None
    for label, value in changes:
        # Same order of operations as the calculator, so the last step equals its output.
        running = value if running is None else running + value
        steps.append((label, value, running))
    summary = f'{title}: {"estimated received power" if reference is not None else "EIRP"} {_fmt(final)} dBm.'
    if reference is not None:
        margin = outputs['Margin above sensitivity (dB)']
        summary += f' Margin above sensitivity {_fmt(margin)} dB' + (' (shortfall).' if shortfall else '.')
    return {'kind': 'steps', 'title': title, 'unit': 'dBm', 'steps': steps, 'final': final,
            'final_label': final_label, 'reference': reference, 'reference_label': reference_label,
            'shortfall': shortfall, 'notice': NOTICE, 'summary': f'{summary} {NOTICE}.'}


def _stack(snapshot):
    v = snapshot['inputs']
    labels = (('propagation', 'Propagation'), ('serialization', 'Serialization'), ('switching', 'Switching / routing'),
              ('queueing', 'Queueing'), ('processing', 'Other processing'))
    total = snapshot['outputs']['One-way budget (ms)']
    return {'kind': 'stack', 'title': 'One-way latency budget', 'unit': 'ms',
            'segments': [(label, v[key]) for key, label in labels], 'total': total, 'notice': NOTICE,
            'summary': f'One-way latency budget: {_fmt(total)} ms in five parts. {NOTICE}.'}


def _layout(snapshot):
    v, outputs = snapshot['inputs'], snapshot['outputs']
    segments = [('Encapsulation', v['encapsulation']), ('IP header', v['ip_header']),
                ('TCP header', v['tcp_header']), ('TCP payload (MSS)', outputs['TCP MSS (bytes)'])]
    return {'kind': 'layout', 'title': 'Packet layout within the link MTU', 'unit': 'bytes',
            'segments': segments, 'total': v['mtu'], 'notice': NOTICE,
            'summary': (f'Link MTU {_fmt(v["mtu"])} bytes leaves a TCP MSS of '
                        f'{_fmt(outputs["TCP MSS (bytes)"])} bytes. {NOTICE}.')}


SHORT_STEP_LABELS = {'TX power': 'TX', 'TX antenna gain': 'TX gain', 'TX feed loss': 'TX loss',
                     'Path loss': 'Path', 'RX antenna gain': 'RX gain', 'RX feed loss': 'RX loss',
                     'Additional loss': 'Other', 'Received (est.)': 'RX (est.)'}
POWER_MARKS = [('1 pW', -90), ('1 nW', -60), ('1 µW', -30), ('1 mW', 0), ('1 W', 30), ('1 kW', 60)]
# ITU-R V.431 band names; each band runs from above its lower edge up to and including its upper edge (MHz).
BANDS = [('VLF', .003, .03), ('LF', .03, .3), ('MF', .3, 3), ('HF', 3, 30), ('VHF', 30, 300),
         ('UHF', 300, 3000), ('SHF', 3000, 30000), ('EHF', 30000, 300000)]
BAND_MARKS = [('3 kHz', .003), ('30 kHz', .03), ('300 kHz', .3), ('3 MHz', 3), ('30 MHz', 30),
              ('300 MHz', 300), ('3 GHz', 3000), ('30 GHz', 30000), ('300 GHz', 300000)]


def band_name(frequency_mhz):
    for name, low, high in BANDS:
        if low < frequency_mhz <= high:
            return name
    return 'below VLF' if frequency_mhz <= BANDS[0][1] else 'above EHF'


def _metres(value):
    return f'{format(value, ".3g")} m'


def _scale(snapshot):
    outputs = snapshot['outputs']
    if snapshot['tool_id'] == 'wavelength':
        frequency = snapshot['inputs']['frequency']
        wavelength, quarter = outputs['Wavelength (m)'], outputs['Quarter wavelength (m)']
        band = band_name(frequency)
        return {'kind': 'scale', 'title': 'Frequency and ITU band', 'unit': 'MHz', 'log': True,
                'unit_marks': BAND_MARKS, 'bands': BANDS, 'marker': frequency,
                'marker_label': f'{_fmt(frequency)} MHz · {band}',
                'annotations': [f'Full wave {_metres(wavelength)}', f'Half wave {_metres(wavelength / 2)}',
                                f'Quarter wave {_metres(quarter)}'],
                'notice': NOTICE,
                'summary': f'{_fmt(frequency)} MHz is in the {band} band; quarter wave {_metres(quarter)}. {NOTICE}.'}
    dbm = outputs['Power (dBm)']
    return {'kind': 'scale', 'title': 'Power on a decibel scale', 'unit': 'dBm', 'log': False,
            'unit_marks': POWER_MARKS, 'bands': [], 'marker': dbm, 'marker_label': f'{_fmt(dbm)} dBm',
            'annotations': [f"{_fmt(dbm)} dBm = {_fmt(outputs['Power (mW)'])} mW = {_fmt(outputs['Power (W)'])} W",
                            'Each 10 dB step is a factor of 10 in power; each 3 dB is about a factor of 2.'],
            'notice': NOTICE,
            'summary': f'{_fmt(dbm)} dBm, shown against reference powers from 1 pW to 1 kW. {NOTICE}.'}


_BUILDERS = {'eirp': _steps, 'link_budget': _steps, 'latency_budget': _stack, 'mtu_mss': _layout,
             'power_dbm': _scale, 'power_mw': _scale, 'power_w': _scale, 'wavelength': _scale}


def chart_data(snapshot):
    """Return a chart description for a calculator snapshot, or ``None`` if there is none."""
    if not snapshot:
        return None
    tool_id = snapshot.get('tool_id')
    if tool_id in _CURVES:
        return _curve(snapshot)
    if tool_id in _BUILDERS:
        return _BUILDERS[tool_id](snapshot)
    return None


# ---------------------------------------------------------------- painting
from PySide6.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF  # noqa: E402
from PySide6.QtWidgets import QWidget  # noqa: E402

BACKGROUND = QColor('#121e27')
PLOT = QColor('#0d151c')
GRID = QColor('#1a2d38')
AXIS = QColor('#304653')
LINE = QColor('#65dbe7')
MARK = QColor('#72e2ed')
TEXT = QColor('#dce8ed')
MUTED = QColor('#adbec8')
AMBER = QColor('#e9b75c')
SHADES = (QColor('#65dbe7'), QColor('#3f8f99'), QColor('#72e2ed'), QColor('#2b6670'), QColor('#adbec8'))
LEFT_ALIGN = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
CENTER = Qt.AlignmentFlag.AlignCenter


def _tick_text(value):
    if value == 0:
        return '0'
    if abs(value) >= 1e5 or abs(value) < 1e-3:
        return format(value, '.0e').replace('e+0', 'e').replace('e-0', 'e-').replace('e+', 'e')
    return format(value, '.3g')


def _ticks(low, high, log):
    """Tick positions in data units."""
    if log:
        first, last = math.floor(math.log10(low)), math.ceil(math.log10(high))
        ticks = [10.0 ** power for power in range(first, last + 1) if low <= 10.0 ** power <= high]
        if len(ticks) < 2:
            ticks = sorted({low, high, *ticks})
        while len(ticks) > 7:
            ticks = ticks[::2]
        return ticks
    span = high - low
    if span <= 0:
        return [low]
    raw = span / 4
    magnitude = 10 ** math.floor(math.log10(raw))
    step = next(m * magnitude for m in (1, 2, 2.5, 5, 10) if m * magnitude >= raw)
    start = math.ceil(low / step) * step
    ticks, value = [], start
    while value <= high + step * 1e-9:
        ticks.append(round(value, 12))
        value += step
    return ticks


class _Axis:
    def __init__(self, low, high, log, start, end):
        if log:
            low, high = math.log10(low), math.log10(high)
        if high <= low:
            pad = abs(low) * .1 or 1
            low, high = low - pad, high + pad
        self.low, self.high, self.log, self.start, self.end = low, high, log, start, end

    def __call__(self, value):
        value = math.log10(value) if self.log else value
        return self.start + (value - self.low) / (self.high - self.low) * (self.end - self.start)


class CalculatorChart(QWidget):
    """Paints ``chart_data`` for the current calculator result."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.data = None
        self.setMinimumHeight(220)
        self.setAccessibleName('Calculated chart')
        self.hide()

    def set_snapshot(self, snapshot):
        self.data = chart_data(snapshot)
        self.setVisible(self.data is not None)
        self.setAccessibleDescription(self.data['summary'] if self.data else '')
        self.update()

    # -- frame
    def paintEvent(self, event):
        if not self.data:
            return
        painter = QPainter(self)
        try:
            self._paint(painter)
        finally:
            painter.end()

    def _paint(self, painter):
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), BACKGROUND)
        width, height = self.width(), self.height()
        font = QFont(self.font())
        font.setBold(True)
        painter.setFont(font)
        self._text(painter, QRectF(12, 4, width - 24, 20), self.data['title'], TEXT)
        small = QFont(self.font())
        small.setPointSizeF(max(7.0, small.pointSizeF() * .85))
        painter.setFont(small)
        self._text(painter, QRectF(12, 22, width - 24, 16), self.data['notice'])
        area = QRectF(12, 42, max(10, width - 24), max(10, height - 50))
        getattr(self, '_paint_' + self.data['kind'])(painter, area, small)

    def _text(self, painter, rect, text, colour=MUTED, flags=LEFT_ALIGN):
        painter.setPen(colour)
        if '\n' not in text and not flags & Qt.TextFlag.TextWordWrap:
            text = painter.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, int(rect.width()))
        painter.drawText(rect, flags, text)

    # -- curve
    def _paint_curve(self, painter, area, small):
        data = self.data
        plot = QRectF(area.left() + 46, area.top() + 4, area.width() - 54, area.height() - 40)
        if plot.width() < 20 or plot.height() < 20:
            return
        xs, ys = data['x'], list(data['y'])
        y_values = ys + ([data['cap']] if data['cap'] is not None else [])
        x_axis = _Axis(min(xs), max(xs), data['log_x'], plot.left(), plot.right())
        y_low, y_high = min(y_values), max(y_values)
        if not data['log_y']:
            pad = (y_high - y_low) * .08 or abs(y_high) * .1 or 1
            y_low, y_high = y_low - pad, y_high + pad
        y_axis = _Axis(y_low, y_high, data['log_y'], plot.bottom(), plot.top())
        painter.fillRect(plot, PLOT)
        for tick in _ticks(min(xs), max(xs), data['log_x']):
            x = x_axis(tick)
            painter.setPen(QPen(GRID, 1))
            painter.drawLine(QPointF(x, plot.top()), QPointF(x, plot.bottom()))
            self._text(painter, QRectF(x - 30, plot.bottom() + 2, 60, 14), _tick_text(tick), flags=CENTER)
        for tick in _ticks(y_low, y_high, data['log_y']):
            y = y_axis(tick)
            painter.setPen(QPen(GRID, 1))
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            self._text(painter, QRectF(plot.left() - 46, y - 7, 42, 14), _tick_text(tick),
                       flags=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        painter.setPen(QPen(AXIS, 1))
        painter.drawRect(plot)
        self._text(painter, QRectF(plot.left(), plot.bottom() + 16, plot.width(), 14),
                   f"{data['x_label']}{' (log)' if data['log_x'] else ''}", flags=CENTER)
        self._text(painter, QRectF(area.left(), area.bottom() - 4, area.width(), 12), data['y_label'] +
                   (' (log)' if data['log_y'] else '') + ' ↑', flags=LEFT_ALIGN)
        if data['cap'] is not None:
            y = y_axis(data['cap'])
            painter.setPen(QPen(AMBER, 1, Qt.PenStyle.DashLine))
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            self._text(painter, QRectF(plot.left() + 4, y - 15, plot.width() - 8, 14),
                       f"{data['cap_label']} {_fmt(data['cap'])}", AMBER,
                       Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        path = QPainterPath()
        for index, (x, y) in enumerate(zip(xs, ys)):
            point = QPointF(x_axis(x), y_axis(y))
            path.moveTo(point) if index == 0 else path.lineTo(point)
        painter.setPen(QPen(LINE, 2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)
        mx, my = x_axis(data['marker'][0]), y_axis(data['marker'][1])
        painter.setPen(QPen(BACKGROUND, 2))
        painter.setBrush(MARK)
        painter.drawEllipse(QPointF(mx, my), 5, 5)
        label_width = painter.fontMetrics().horizontalAdvance(data['marker_label']) + 8
        left = mx + 8 if mx + 8 + label_width < plot.right() else mx - 8 - label_width
        top = my - 18 if my - 18 > plot.top() else my + 4
        text_width = painter.fontMetrics().horizontalAdvance(data['marker_label']) + 8
        box = QRectF(left if left > mx else left + label_width - text_width, top - 1, text_width, 16)
        painter.fillRect(box, BACKGROUND)
        painter.setPen(QPen(AXIS, 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(box)
        self._text(painter, box, data['marker_label'], MARK, CENTER)
        for index, note in enumerate(data['annotations']):
            self._text(painter, QRectF(plot.left() + 6, plot.top() + 4 + index * 15, plot.width() - 12, 14),
                       note, MUTED, LEFT_ALIGN)

    # -- steps
    def _paint_steps(self, painter, area, small):
        data = self.data
        plot = QRectF(area.left() + 46, area.top() + 4, area.width() - 54, area.height() - 60)
        if plot.width() < 20 or plot.height() < 20:
            return
        levels = [0.0] + [step[2] for step in data['steps']]
        if data['reference'] is not None:
            levels.append(data['reference'])
        low, high = min(levels), max(levels)
        pad = (high - low) * .1 or 1
        axis = _Axis(low - pad, high + pad, False, plot.bottom(), plot.top())
        painter.fillRect(plot, PLOT)
        for tick in _ticks(low - pad, high + pad, False):
            y = axis(tick)
            painter.setPen(QPen(AXIS if tick == 0 else GRID, 1))
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            self._text(painter, QRectF(plot.left() - 46, y - 7, 42, 14), _tick_text(tick),
                       flags=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        painter.setPen(QPen(AXIS, 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(plot)
        columns = [(label, value, running) for label, value, running in data['steps']]
        columns.append((data['final_label'], data['final'], None))
        width = plot.width() / len(columns)
        narrow = width < 80
        wrap = Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap
        previous = None
        for index, (label, value, running) in enumerate(columns):
            left = plot.left() + index * width + width * .15
            if narrow:
                label = SHORT_STEP_LABELS.get(label, label)
            if running is None:  # the result column, drawn from zero
                start, end = 0.0, value
                colour, edge = (AMBER, AMBER) if data['shortfall'] else (MARK, MARK)
                caption = f'{label}\n{_fmt(value)} {data["unit"]}'
            else:
                start = 0.0 if previous is None else previous
                end = running
                colour, edge = (LINE, LINE) if value >= 0 or index == 0 else (AXIS, MUTED)
                caption = f'{label}\n' + (_fmt(value) if index == 0 else ('+' if value >= 0 else '−') + _fmt(abs(value)))
                previous = running
            top, bottom = sorted((axis(start), axis(end)))
            painter.setPen(QPen(edge, 1))
            painter.setBrush(colour)
            painter.drawRect(QRectF(left, top, width * .7, max(1.5, bottom - top)))
            if index and running is not None:
                painter.setPen(QPen(MUTED, 1, Qt.PenStyle.DotLine))
                painter.drawLine(QPointF(left - width * .3, axis(start)), QPointF(left, axis(start)))
            self._text(painter, QRectF(left - width * .15, plot.bottom() + 2, width, 42), caption,
                       TEXT if running is None else MUTED, wrap)
        if data['reference'] is not None:
            y = axis(data['reference'])
            colour = AMBER if data['shortfall'] else MUTED
            painter.setPen(QPen(colour, 1, Qt.PenStyle.DashLine))
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            margin = data['final'] - data['reference']
            name = 'Sensitivity' if narrow else data['reference_label']
            note = f"{name} {_fmt(data['reference'])} {data['unit']} · margin {_fmt(margin)} dB"
            if data['shortfall'] and not narrow:
                note += ' (shortfall)'
            box_width = painter.fontMetrics().horizontalAdvance(note) + 8
            box = QRectF(plot.left() + 4, y - 17 if y - 17 > plot.top() else y + 2, min(box_width, plot.width() - 8), 15)
            painter.fillRect(box, PLOT)
            self._text(painter, box, note, colour, CENTER)
        self._text(painter, QRectF(area.left(), area.bottom() - 12, area.width(), 12), f"Level ({data['unit']}) ↑")

    # -- stacked bar and packet layout
    def _paint_bar(self, painter, area, segments, total, unit, total_label):
        bar = QRectF(area.left(), area.top() + 8, area.width(), 34)
        painter.fillRect(bar, PLOT)
        positive = [max(0.0, value) for _label, value in segments]
        scale = bar.width() / (sum(positive) or 1)
        x = bar.left()
        for index, ((label, value), width) in enumerate(zip(segments, positive)):
            if width <= 0:
                continue
            span = max(3.0, width * scale)
            span = min(span, bar.right() - x)
            painter.fillRect(QRectF(x, bar.top(), span, bar.height()), SHADES[index % len(SHADES)])
            x += span
        painter.setPen(QPen(AXIS, 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(bar)
        self._text(painter, QRectF(bar.left(), bar.bottom() + 4, bar.width(), 16),
                   f'{total_label}: {_fmt(total)} {unit}', TEXT)
        columns = 2 if area.width() < 420 else 3
        cell = area.width() / columns
        for index, (label, value) in enumerate(segments):
            row, col = divmod(index, columns)
            left, top = area.left() + col * cell, bar.bottom() + 24 + row * 18
            painter.fillRect(QRectF(left, top + 3, 10, 10), SHADES[index % len(SHADES)])
            self._text(painter, QRectF(left + 14, top, cell - 16, 16), f'{label} {_fmt(value)} {unit}')

    def _paint_stack(self, painter, area, small):
        self._paint_bar(painter, area, self.data['segments'], self.data['total'], self.data['unit'], 'One-way total')

    def _paint_layout(self, painter, area, small):
        self._paint_bar(painter, area, self.data['segments'], self.data['total'], self.data['unit'], 'Link MTU')

    # -- scale
    def _paint_scale(self, painter, area, small):
        data = self.data
        marks = [value for _label, value in data['unit_marks']]
        low, high = min(marks + [data['marker']]), max(marks + [data['marker']])
        if data['log']:
            low, high = low / 3, high * 3
        else:
            low, high = low - 10, high + 10
        line_y = area.top() + 64
        axis = _Axis(low, high, data['log'], area.left() + 8, area.right() - 8)
        for index, (name, band_low, band_high) in enumerate(data['bands']):
            left, right = axis(max(band_low, low)), axis(min(band_high, high))
            painter.fillRect(QRectF(left, line_y - 22, right - left, 22), GRID if index % 2 else PLOT)
            self._text(painter, QRectF(left, line_y - 22, right - left, 22), name, MUTED, CENTER)
        painter.setPen(QPen(AXIS, 2))
        painter.drawLine(QPointF(axis.start, line_y), QPointF(axis.end, line_y))
        step = 1 if area.width() >= 520 else 2
        for index, (label, value) in enumerate(data['unit_marks']):
            x = axis(value)
            painter.setPen(QPen(MUTED, 1))
            painter.drawLine(QPointF(x, line_y), QPointF(x, line_y + 5))
            if index % step == 0:
                self._text(painter, QRectF(x - 32, line_y + 6, 64, 14), label, flags=CENTER)
        x = axis(data['marker'])
        painter.setPen(QPen(MARK, 2))
        painter.drawLine(QPointF(x, line_y - 30), QPointF(x, line_y))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(MARK)
        painter.drawPolygon(QPolygonF([QPointF(x, line_y - 24), QPointF(x - 6, line_y - 36), QPointF(x + 6, line_y - 36)]))
        label_width = painter.fontMetrics().horizontalAdvance(data['marker_label']) + 12
        left = min(max(area.left(), x - label_width / 2), area.right() - label_width)
        self._text(painter, QRectF(left, line_y - 54, label_width, 16), data['marker_label'], MARK, CENTER)
        for index, note in enumerate(data['annotations']):
            self._text(painter, QRectF(area.left(), line_y + 28 + index * 16, area.width(), 16), note, TEXT)
