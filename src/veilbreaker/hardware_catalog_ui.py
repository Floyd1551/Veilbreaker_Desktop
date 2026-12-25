"""Configuration › Hardware catalog: what Veilbreaker reads today and what is queued."""
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QHeaderView, QLabel, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from .hardware_catalog import CATEGORIES, STATUSES, catalog_rows

COLUMNS = ('Family', 'Category', 'Status', 'Interface', 'Note')


class HardwareCatalogPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        intro = QLabel('Every device family Veilbreaker reads, and those queued for development. '
                       'Field-qualified: checked against the device in the field. Fixture-tested: tested against '
                       'vendor-documented output only. Planned: queued, with what it needs. Not planned: with the reason. '
                       'docs/hardware-roadmap.md holds the same list.')
        intro.setObjectName('muted')
        intro.setWordWrap(True)
        layout.addWidget(intro)
        row = QHBoxLayout()
        category_label = QLabel('Category')
        self.category = QComboBox()
        self.category.addItems(['All', *CATEGORIES])
        self.category.setAccessibleName('Hardware catalog category')
        category_label.setBuddy(self.category)
        self.category.currentTextChanged.connect(self.show_rows)
        row.addWidget(category_label)
        row.addWidget(self.category)
        row.addStretch()
        layout.addLayout(row)
        self.counts = QLabel('')
        self.counts.setObjectName('muted')
        self.counts.setWordWrap(True)
        layout.addWidget(self.counts)
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setWordWrap(True)
        header = self.table.horizontalHeader()
        for column in range(len(COLUMNS) - 1):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Interactive)
        header.setStretchLastSection(True)
        self.table.setColumnWidth(0, 260)
        self.table.setColumnWidth(1, 150)
        self.table.setColumnWidth(2, 110)
        self.table.setColumnWidth(3, 200)
        self.table.setAccessibleName('Hardware catalog')
        layout.addWidget(self.table, 1)
        self.show_rows()

    def show_rows(self, _category=None):
        rows = catalog_rows(self.category.currentText())
        self.table.setRowCount(len(rows))
        for index, entry in enumerate(rows):
            for column, value in enumerate((entry.family, entry.category, entry.status, entry.interface, entry.note)):
                item = QTableWidgetItem(value)
                item.setToolTip(value)
                self.table.setItem(index, column, item)
        self.table.resizeRowsToContents()
        tally = {status: sum(1 for e in rows if e.status == status) for status in STATUSES}
        self.counts.setText(' · '.join(f'{status}: {count}' for status, count in tally.items()))
