"""Path trace result section: plain summary and per-hop table."""
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import QHeaderView, QLabel, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget

EMPTY = 'Not run. Select Path trace under Run diagnostic, then run.'
COLUMNS = ['Hop', 'Address', 'Loss %', 'Best ms', 'Avg ms', 'Worst ms', 'Jitter ms', 'Replies']
HIDDEN = 'No reply (hidden hop)'
ONSET_TINT = QColor(243, 176, 74, 70)


def _number(value, digits=1):
    return 'Unknown' if value is None else f'{value:.{digits}f}'


class PathTracePanel(QWidget):
    def __init__(self):
        super().__init__()
        self.trace = None
        layout = QVBoxLayout(self)
        self.headline = QLabel(EMPTY)
        self.headline.setWordWrap(True)
        self.next_step = QLabel('')
        self.next_step.setObjectName('muted')
        self.next_step.setWordWrap(True)
        self.detail = QLabel('')
        self.detail.setObjectName('muted')
        self.detail.setWordWrap(True)
        for widget in (self.headline, self.next_step, self.detail):
            layout.addWidget(widget)
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setAccessibleName('Path trace hops')
        self.table.setMinimumHeight(220)
        layout.addWidget(self.table, 1)

    def show_trace(self, trace):
        self.trace = trace if isinstance(trace, dict) else None
        self.table.setRowCount(0)
        if not self.trace:
            self.headline.setText(EMPTY)
            self.next_step.setText('')
            self.detail.setText('')
            return
        summary = self.trace.get('summary') or {}
        self.headline.setText(summary.get('headline', ''))
        self.next_step.setText(summary.get('next_step', ''))
        reached = 'reached' if self.trace.get('destination_reached') else 'not reached'
        self.detail.setText(f"{self.trace.get('tool', 'trace')} to {self.trace.get('target', 'unknown')}; destination "
                            f"{reached}. Loss and delay per hop come from {self.trace.get('pings_per_hop', 10)} echo "
                            'requests to each responding router; a router answering slowly is not proof that it forwards slowly.')
        onset = self.trace.get('onset') or {}
        onset_hop = onset.get('onset_hop') if onset.get('kind') == 'path' else None
        limited = set(onset.get('deprioritised_hops') or [])
        rows = self.trace.get('rows') or []
        self.table.setRowCount(len(rows))
        for index, row in enumerate(rows):
            if row.get('address'):
                sent, replies = row.get('sent'), row.get('replies')
                values = [str(row['hop']), row['address'], _number(row.get('loss_pct')), _number(row.get('best_ms')),
                          _number(row.get('avg_ms')), _number(row.get('worst_ms')), _number(row.get('jitter_ms')),
                          f'{replies}/{sent}' if sent else 'Unknown']
            else:
                values = [str(row['hop']), HIDDEN] + ['—'] * (len(COLUMNS) - 2)
            for column, text in enumerate(values):
                item = QTableWidgetItem(text)
                if onset_hop is not None and row['hop'] >= onset_hop:
                    item.setBackground(QBrush(ONSET_TINT))
                if column == 2 and row.get('loss_basis') == 'calculated from echo replies':
                    item.setToolTip('Calculated from the echo replies counted; ping did not report a summary it could read.')
                if column == 2 and row['hop'] in limited:
                    item.setToolTip('probe replies limited: this router drops some replies to probes, '
                                    'but later hops are clean, so traffic is passing.')
                self.table.setItem(index, column, item)
