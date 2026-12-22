"""Interactive spectrum inspection from saved evidence, independent of hardware."""
from collections import defaultdict
from pathlib import Path
import statistics
from PySide6.QtCore import Qt, QRectF, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget, QSizePolicy
from .core import HackRFCollector
from .bandplan import default_plan, bands_at, band_description
from . import spectrum_traces

TRACE_MODES = ('median', 'max', 'min', 'mean')
MAX_MARKERS = 4


class SpectrumView(QWidget):
    inspected = Signal(str)

    def __init__(self):
        super().__init__()
        self.points = []
        self.summary = None
        self.reference_points = []
        self.caption = "No spectrum captured. Capture a sweep or reopen a saved SDR run."
        self.bounds = (0, 1)
        self.full_bounds = (0, 1)
        self.cursor = None
        self.drag = None
        self.band_plan = default_plan()
        self.show_bands = True
        self.trace_modes = {'median', 'max'}
        self.traces = None
        self.samples = {}
        self.occupancy_rows = []
        self.threshold = None
        self.trace_summary = None
        self.markers = []
        self.setMinimumSize(360, 320)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName("Spectrum plot. Plus and minus zoom; arrows pan; Home resets.")

    def load_sweep(self, summary):
        self.points = []
        self.summary = summary
        self.reference_points = []
        self.cursor = None
        self.traces = None
        self.samples = {}
        self.occupancy_rows = []
        self.threshold = None
        self.trace_summary = None
        self.markers = []
        if summary:
            try:
                self.samples = spectrum_traces.load_samples(summary['csv_path'], summary['min_mhz'], summary['max_mhz'])
                if self.samples:
                    self.traces = spectrum_traces.traces(self.samples)
                    self.points = list(zip(self.traces['frequencies_mhz'], self.traces['median'], self.traces['max']))
                    self.threshold = spectrum_traces.default_threshold(self.samples)
                    self._update_occupancy()
                self.caption = (f"{summary['label']} • {summary['min_mhz']:g}–{summary['max_mhz']:g} MHz • "
                                f"{summary['bin_width_hz'] / 1000:g} kHz bins • {len(self.points)} frequency bins")
                self.full_bounds = (float(summary['min_mhz']), float(summary['max_mhz']))
                if not self.points:
                    self.caption = "No readable samples in the saved frequency range."
            except (OSError, ValueError, KeyError) as exc:
                self.caption = f"Saved spectrum unavailable: {exc}"
        else:
            self.caption = "No spectrum in this run. Capture a sweep or reopen a saved SDR run."
        self.reset_view()

    def _update_occupancy(self):
        self.occupancy_rows = spectrum_traces.occupancy(self.samples, self.threshold) if self.samples and self.threshold is not None else []
        self.trace_summary = (spectrum_traces.summary(self.traces, self.occupancy_rows, self.threshold)
                              if self.traces and self.threshold is not None else None)

    def set_trace_modes(self, modes):
        modes = set(modes)
        unknown = modes - set(TRACE_MODES)
        if unknown:
            raise ValueError(f"Unknown trace mode: {', '.join(sorted(unknown))}")
        self.trace_modes = modes
        self.update()

    def set_threshold(self, db):
        self.threshold = None if db is None else float(db)
        self._update_occupancy()
        self.update()

    def _median_at(self, mhz):
        point = min(self.points, key=lambda p: abs(p[0] - mhz))
        return point[0], point[1]

    def add_marker(self, mhz=None):
        """Mark a saved bin (the cursor bin when no frequency is given)."""
        if not self.points:
            return
        if mhz is None:
            if self.cursor is None:
                return
            mhz = self.cursor[0]
        bin_mhz = self._median_at(mhz)[0]
        if len(self.markers) >= MAX_MARKERS or bin_mhz in self.markers:
            return
        self.markers.append(bin_mhz)
        self.inspected.emit(self.marker_readout())
        self.update()

    def clear_markers(self):
        self.markers = []
        self.update()

    def next_peak(self):
        """Mark the strongest median peak not already marked; None when none remains."""
        if not self.points or len(self.markers) >= MAX_MARKERS:
            return None
        frequencies = [p[0] for p in self.points]
        values = [p[1] for p in self.points]
        for mhz, _value in spectrum_traces.find_peaks(frequencies, values, count=len(frequencies)):
            if mhz not in self.markers:
                self.add_marker(mhz)
                return mhz
        return None

    def marker_readout(self):
        """Saved median at each marker, relative and uncalibrated."""
        if not self.markers or not self.points:
            return ''
        values = [self._median_at(mhz) for mhz in self.markers]
        lines = [f"M{i} {mhz:.3f} MHz · {db:.1f} dB relative" for i, (mhz, db) in enumerate(values, 1)]
        if len(values) > 1:
            (f1, d1), (f2, d2) = values[0], values[1]
            lines.append(f"ΔM2−M1 {f2 - f1:+.3f} MHz · {d2 - d1:+.1f} dB")
        return '  ·  '.join(lines)

    def set_reference(self, summary):
        from .rf_workflow import read_trace
        self.reference_points = read_trace(summary) if summary else []
        self.inspected.emit("Hover to inspect before/after median power and change in relative dB")
        self.update()

    def set_band_plan(self, plan, visible=True):
        self.band_plan = plan
        self.show_bands = visible
        self.update()

    def plot_rect(self):
        return QRectF(64, 76, max(1, self.width() - 90), max(1, self.height() - 132))

    def reset_view(self):
        self.bounds = self.full_bounds
        self.cursor = None
        if self.points:
            peak = max(self.points, key=lambda p: p[2])
            self.inspected.emit(f"Peak: {peak[0]:.3f} MHz • {peak[2]:.1f} relative dB • Hover to inspect; wheel to zoom; drag to pan")
        else:
            self.inspected.emit("No samples available")
        self.update()

    def marker_text(self):
        """Describe only the selected saved trace value, never calibrated power."""
        if self.cursor is None:
            return ""
        frequency, median = self.cursor[:2]
        value = f"{median:.1f}".replace('-', '−')
        caption = 'After median' if self.reference_points else 'Median'
        return f"{frequency:,.3f} MHz\n{caption} {value} dB relative"

    def set_bounds(self, low, high):
        a, b = self.full_bounds
        span = min(b - a, high - low)
        low = max(a, min(low, b - span))
        self.bounds = (low, low + span)
        self.update()

    def zoom(self, factor, anchor=None):
        low, high = self.bounds
        center = (low + high) / 2 if anchor is None else anchor
        span = max((self.full_bounds[1] - self.full_bounds[0]) / max(1, len(self.points) / 4), (high - low) * factor)
        ratio = (center - low) / max(high - low, 1e-9)
        self.set_bounds(center - span * ratio, center + span * (1 - ratio))

    def wheelEvent(self, event):
        plot = self.plot_rect()
        if self.points and plot.contains(event.position()):
            low, high = self.bounds
            anchor = low + (event.position().x() - plot.left()) / plot.width() * (high - low)
            self.zoom(0.75 if event.angleDelta().y() > 0 else 1.333333, anchor)
            event.accept()
        else:
            event.ignore()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.plot_rect().contains(event.position()):
            self.drag = (event.position().x(), self.bounds)
            self.setFocus()

    def mouseReleaseEvent(self, event):
        self.drag = None

    def mouseMoveEvent(self, event):
        plot = self.plot_rect()
        if self.drag:
            x, (low, high) = self.drag
            shift = (x - event.position().x()) / plot.width() * (high - low)
            self.set_bounds(low + shift, high + shift)
        if self.points and plot.contains(event.position()):
            low, high = self.bounds
            frequency = low + (event.position().x() - plot.left()) / plot.width() * (high - low)
            self.cursor = min(self.points, key=lambda p: abs(p[0] - frequency))
            context = (' • Expected uses: ' + ('; '.join(band_description(b) for b in bands_at(self.band_plan, self.cursor[0])) or 'No reference entry')) if self.show_bands else ''
            self.inspected.emit(f"{self.cursor[0]:.3f} MHz • Median {self.cursor[1]:.1f} dB • Maximum {self.cursor[2]:.1f} dB (relative, uncalibrated)" + context)
            if self.reference_points:
                before = min(self.reference_points, key=lambda p: abs(p[0] - self.cursor[0]))
                self.inspected.emit(f"{self.cursor[0]:.3f} MHz • Before {before[1]:.1f} dB • After {self.cursor[1]:.1f} dB • Change {self.cursor[1]-before[1]:+.1f} dB (relative)" + context)
            self.update()

    def keyPressEvent(self, event):
        key = event.key()
        if key in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
            self.zoom(0.75)
        elif key == Qt.Key.Key_Minus:
            self.zoom(1.333333)
        elif key == Qt.Key.Key_Home:
            self.reset_view()
        elif key == Qt.Key.Key_M:
            self.add_marker()
        elif key == Qt.Key.Key_P:
            self.next_peak()
        elif key == Qt.Key.Key_Delete:
            self.clear_markers()
        elif key in (Qt.Key.Key_Left, Qt.Key.Key_Right):
            low, high = self.bounds
            shift = (high - low) * (0.2 if key == Qt.Key.Key_Right else -0.2)
            self.set_bounds(low + shift, high + shift)
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#0d1822"))
        painter.setPen(QColor("#d4e2e8"))
        painter.drawText(QRectF(16, 10, self.width() - 32, 44), Qt.TextFlag.TextWordWrap, self.caption)
        if not self.points:
            return
        plot = self.plot_rect()
        painter.fillRect(plot, QColor("#07131a"))
        xlow, xhigh = self.bounds
        series = self._series()
        span = [i for i, p in enumerate(self.points) if xlow <= p[0] <= xhigh] or range(len(self.points))
        values = [data[i] for _key, data, _color, _width, _style in series for i in span]
        values += [p[1] for p in self.reference_points if xlow <= p[0] <= xhigh]
        low, high = min(values) - 5, max(values) + 5
        def xcoord(x):
            return plot.left() + (x - xlow) / max(1e-9, xhigh - xlow) * plot.width()
        def ycoord(y):
            return plot.bottom() - (y - low) / (high - low) * plot.height()
        ticks = max(2, min(8, int(plot.width() / 110)))
        for i in range(6):
            value = low + (high - low) * i / 5
            y = ycoord(value)
            painter.setPen(QPen(QColor("#243945"), 1))
            painter.drawLine(plot.left(), y, plot.right(), y)
            painter.setPen(QColor("#a9bdc8"))
            painter.drawText(QRectF(0, y - 9, 55, 20), Qt.AlignmentFlag.AlignRight, f"{value:.0f}")
        for i in range(ticks + 1):
            frequency = xlow + (xhigh - xlow) * i / ticks
            painter.setPen(QPen(QColor("#243945"), 1))
            painter.drawLine(xcoord(frequency), plot.top(), xcoord(frequency), plot.bottom())
            painter.setPen(QColor("#a9bdc8"))
            painter.drawText(QRectF(xcoord(frequency) - 40, plot.bottom() + 7, 80, 20), Qt.AlignmentFlag.AlignCenter, f"{frequency:.2f}")
        painter.setPen(QPen(QColor("#38515d"), 1))
        painter.drawRect(plot)
        painter.save()
        painter.setClipRect(plot)
        if self.show_bands:
            label_ends = [-1.0, -1.0, -1.0]
            for index, band in enumerate(self.band_plan['bands']):
                left, right = max(xlow, band['min_mhz']), min(xhigh, band['max_mhz'])
                if band.get('kind') == 'marker' and xlow <= band['min_mhz'] <= xhigh:
                    painter.setPen(QPen(QColor('#a9bee0'), 1, Qt.PenStyle.DotLine))
                    painter.drawLine(xcoord(left), plot.top(), xcoord(left), plot.bottom())
                    right = min(xhigh, left + (xhigh-xlow)*0.18)
                if right <= left:
                    continue
                rect = QRectF(xcoord(left), plot.top(), xcoord(right)-xcoord(left), plot.height())
                if band.get('kind') != 'marker':
                    painter.fillRect(rect, QColor(88, 130, 200, 12))
                painter.setPen(QColor('#a9bee0'))
                painter.drawLine(rect.left(), plot.top(), rect.left(), plot.bottom())
                lane = next((i for i, end in enumerate(label_ends) if rect.left() >= end+4), None)
                if rect.width() > 45 and lane is not None:
                    text = painter.fontMetrics().elidedText(band['label'], Qt.TextElideMode.ElideRight, int(rect.width())-8)
                    painter.drawText(QRectF(rect.left()+4, plot.top()+3+lane*18, rect.width()-8, 18), Qt.AlignmentFlag.AlignLeft, text)
                    label_ends[lane] = rect.right()
        for key, data, color, width, style in series:
            path = QPainterPath()
            for i, point in enumerate(self.points):
                if i == 0:
                    path.moveTo(xcoord(point[0]), ycoord(data[i]))
                else:
                    path.lineTo(xcoord(point[0]), ycoord(data[i]))
            if key == 'median' and not self.reference_points and len(self.points) > 1:
                area = QPainterPath(path)
                area.lineTo(xcoord(self.points[-1][0]), plot.bottom())
                area.lineTo(xcoord(self.points[0][0]), plot.bottom())
                area.closeSubpath()
                painter.fillPath(area, QColor(54, 220, 228, 25))
            pen = QPen(QColor(color), width)
            pen.setStyle(style)
            painter.setPen(pen)
            painter.drawPath(path)
        if self.threshold is not None and not self.reference_points and low <= self.threshold <= high:
            ty = ycoord(self.threshold)
            painter.setPen(QPen(QColor('#e7c66b'), 1, Qt.PenStyle.DotLine))
            painter.drawLine(plot.left(), ty, plot.right(), ty)
        if self.occupancy_rows and not self.reference_points:
            step = (self.points[1][0] - self.points[0][0]) if len(self.points) > 1 else (xhigh - xlow)
            for mhz, pct in self.occupancy_rows:
                if xlow - step <= mhz <= xhigh + step and pct > 0:
                    left_x, right_x = xcoord(mhz - step / 2), xcoord(mhz + step / 2)
                    painter.fillRect(QRectF(left_x, plot.bottom() - 6, max(1.0, right_x - left_x), 6),
                                     QColor(231, 198, 107, int(40 + 2.15 * pct)))
        for number, mhz in enumerate(self.markers, 1):
            if xlow <= mhz <= xhigh:
                mx = xcoord(mhz)
                painter.setPen(QPen(QColor('#f3d06e'), 1))
                painter.drawLine(mx, plot.top(), mx, plot.bottom())
                painter.drawText(QRectF(mx + 3, plot.top() + 58, 40, 18), Qt.AlignmentFlag.AlignLeft, f"M{number}")
        if self.reference_points:
            path = QPainterPath()
            for i, point in enumerate(self.reference_points):
                if i == 0:
                    path.moveTo(xcoord(point[0]), ycoord(point[1]))
                else:
                    path.lineTo(xcoord(point[0]), ycoord(point[1]))
            painter.setPen(QPen(QColor("#bd9cff"), 1.8, Qt.PenStyle.DashLine))
            painter.drawPath(path)
        if self.cursor and xlow <= self.cursor[0] <= xhigh:
            px, py = xcoord(self.cursor[0]), ycoord(self.cursor[1])
            painter.setPen(QPen(QColor("#e7c66b"), 1, Qt.PenStyle.DashLine))
            painter.drawLine(px, plot.top(), px, plot.bottom())
            painter.drawLine(plot.left(), py, plot.right(), py)
            painter.setPen(QPen(QColor("#07131a"), 1.5))
            painter.setBrush(QColor("#f3d06e"))
            painter.drawEllipse(QRectF(px - 4, py - 4, 8, 8))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            lines = self.marker_text().splitlines()
            metrics = painter.fontMetrics()
            width = min(plot.width() - 8, max(metrics.horizontalAdvance(line) for line in lines) + 18)
            height = metrics.height() * len(lines) + 12
            left = min(max(px + 10, plot.left() + 4), plot.right() - width - 4)
            top = min(max(py - height - 8, plot.top() + 4), plot.bottom() - height - 4)
            box = QRectF(left, top, width, height)
            painter.setPen(QPen(QColor("#d5b65c"), 1))
            painter.setBrush(QColor("#17232a"))
            painter.drawRoundedRect(box, 5, 5)
            painter.setPen(QColor("#f5e6af"))
            painter.drawText(box.adjusted(9, 5, -9, -5), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self.marker_text())
            painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.restore()
        painter.setPen(QColor("#a9bdc8"))
        painter.drawText(16, 63, "Relative power (dB; uncalibrated)")
        legend = "Frequency (MHz)  •  Cyan: after median  •  Purple: before median" if self.reference_points else self.legend_text()
        legend = painter.fontMetrics().elidedText(legend, Qt.TextElideMode.ElideRight, int(self.width() - 32))
        painter.drawText(QRectF(16, self.height() - 24, self.width() - 32, 20), Qt.AlignmentFlag.AlignCenter, legend)

    def legend_text(self):
        names = {'median': 'Cyan median', 'max': 'Amber max hold', 'min': 'Blue min hold',
                 'mean': 'Green power average'}
        parts = ['Frequency (MHz)'] + [names[key] for key in TRACE_MODES if key in self.trace_modes]
        if self.occupancy_rows:
            parts.append('Gold strip occupancy')
        return '  •  '.join(parts)

    def _series(self):
        """(key, values, colour, width, pen style) for each visible trace."""
        medians = [p[1] for p in self.points]
        if self.reference_points:
            return [('median', medians, '#36dce4', 2.0, Qt.PenStyle.SolidLine)]
        tr = self.traces or {'max': [p[2] for p in self.points], 'min': medians, 'mean': medians}
        styles = {'max': (tr['max'], '#e9b86e', 1.4, Qt.PenStyle.DashLine),
                  'min': (tr['min'], '#8fa6c8', 1.4, Qt.PenStyle.DotLine),
                  'mean': (tr['mean'], '#8fd694', 1.6, Qt.PenStyle.SolidLine),
                  'median': (medians, '#36dce4', 2.0, Qt.PenStyle.SolidLine)}
        order = ('max', 'min', 'mean', 'median')
        shown = [(key, *styles[key]) for key in order if key in self.trace_modes]
        return shown or [('median', medians, '#36dce4', 2.0, Qt.PenStyle.SolidLine)]
