"""Top-down radar view of sensor-reported target positions (wall or ceiling mounting)."""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

TRAIL_S = 3.0
MARGIN = 24
TARGET_COLOURS = ('#36dce4', '#f3d06e', '#e98fd0')


def derived(target, mounting):
    """Values calculated from sensor-reported coordinates."""
    x, y, z = target['x_m'], target['y_m'], target.get('z_m') or 0.0
    result = {'distance_m': math.sqrt(x * x + y * y + z * z)}
    if mounting == 'ceiling':
        result['horizontal_m'] = math.hypot(x, y)
    else:
        result['angle_deg'] = math.degrees(math.atan2(x, y))
    return result


class RadarView(QWidget):
    def __init__(self, mounting='wall', max_range_m=6.0, fov_deg=60.0):
        super().__init__()
        self.mounting = mounting if mounting in ('wall', 'ceiling') else 'wall'
        self.max_range_m = max_range_m
        self.fov_deg = fov_deg
        self.targets = []
        self.trails = {}
        self.setMinimumSize(260, 280)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAccessibleName(f'Radar view, {self.mounting} mounting: no targets')

    def _geometry(self):
        width, height = max(1, self.width() - 2 * MARGIN), max(1, self.height() - 2 * MARGIN)
        if self.mounting == 'ceiling':
            scale = min(width, height) / (2 * self.max_range_m)
            return QPointF(self.width() / 2, self.height() / 2), scale
        scale = min(width / (2 * self.max_range_m), height / self.max_range_m)
        return QPointF(self.width() / 2, self.height() - MARGIN), scale

    def to_widget_point(self, x_m, y_m):
        origin, scale = self._geometry()
        return QPointF(origin.x() + x_m * scale, origin.y() - y_m * scale)

    def set_targets(self, t, targets):
        self.targets = list(targets)
        for target in self.targets:
            self.trails.setdefault(target['slot'], []).append((t, target['x_m'], target['y_m']))
        for slot in list(self.trails):
            self.trails[slot] = [point for point in self.trails[slot] if t - point[0] < TRAIL_S - 1e-9 or point[0] == t]
            if not self.trails[slot]:
                del self.trails[slot]
        described = '; '.join(f"target {target['slot']} at x {target['x_m']:.2f} m, y {target['y_m']:.2f} m"
                              for target in self.targets) or 'no targets'
        self.setAccessibleName(f'Radar view, {self.mounting} mounting: {described}')
        self.update()

    def clear(self):
        self.targets, self.trails = [], {}
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor('#07131a'))
        origin, scale = self._geometry()
        painter.setClipRect(QRectF(0, 0, self.width(), self.height()))
        ring_pen = QPen(QColor('#243945'), 1)
        label_pen = QColor('#a9bdc8')
        # Label every ring only when rings are far enough apart for the text; otherwise every other one.
        label_step = 1 if scale >= 24 else 2 if scale >= 12 else 3
        for metres in range(1, int(self.max_range_m) + 1):
            radius = metres * scale
            painter.setPen(ring_pen)
            if self.mounting == 'ceiling':
                painter.drawEllipse(origin, radius, radius)
            else:
                painter.drawArc(QRectF(origin.x() - radius, origin.y() - radius, 2 * radius, 2 * radius), 0, 180 * 16)
            if metres % label_step and metres != int(self.max_range_m):
                continue
            painter.setPen(label_pen)
            if self.mounting == 'ceiling':
                painter.drawText(QPointF(origin.x() + 3, origin.y() + radius - 3), f'{metres} m')
            else:
                painter.drawText(QPointF(origin.x() + 3, origin.y() - radius + 12), f'{metres} m')
        if self.mounting == 'wall' and self.fov_deg:
            painter.setPen(QPen(QColor('#38515d'), 1, Qt.PenStyle.DashLine))
            reach = self.max_range_m * scale
            for sign in (-1, 1):
                angle = math.radians(self.fov_deg) * sign
                painter.drawLine(origin, QPointF(origin.x() + reach * math.sin(angle), origin.y() - reach * math.cos(angle)))
        painter.setPen(QPen(QColor('#dce8ed'), 2))
        painter.setBrush(QColor('#dce8ed'))
        painter.drawRect(QRectF(origin.x() - 6, origin.y() - 3, 12, 6))
        painter.setPen(label_pen)
        axis = 'x right, y forward' if self.mounting == 'wall' else 'top-down'
        painter.drawText(QRectF(6, 4, self.width() - 12, 18), Qt.AlignmentFlag.AlignLeft,
                         f'Sensor-reported positions, metres ({axis})')
        for slot, trail in self.trails.items():
            colour = QColor(TARGET_COLOURS[(slot - 1) % len(TARGET_COLOURS)])
            colour.setAlpha(110)
            painter.setPen(QPen(colour, 2))
            points = [self.to_widget_point(x, y) for _t, x, y in trail]
            for a, b in zip(points, points[1:]):
                painter.drawLine(a, b)
        for target in self.targets:
            colour = QColor(TARGET_COLOURS[(target['slot'] - 1) % len(TARGET_COLOURS)])
            point = self.to_widget_point(target['x_m'], target['y_m'])
            painter.setPen(QPen(colour.darker(150), 1))
            painter.setBrush(colour)
            painter.drawEllipse(point, 7, 7)
            painter.setPen(QColor('#07131a'))
            painter.drawText(QRectF(point.x() - 7, point.y() - 7, 14, 14), Qt.AlignmentFlag.AlignCenter, str(target['slot']))
            if self.mounting == 'ceiling' and target.get('z_m') is not None:
                painter.setPen(label_pen)
                painter.drawText(QPointF(point.x() + 10, point.y() + 4), f"z {target['z_m']:.2f} m")
