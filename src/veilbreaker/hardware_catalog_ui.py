"""Configuration › Hardware catalog: what Veilbreaker reads today and what is queued."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QHeaderView, QLabel, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from html import escape

from .hardware_catalog import CATEGORIES, STATUSES, catalog_rows

COLUMNS = ('Family', 'Category', 'Status', 'Interface')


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
        self.table.setWordWrap(False)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column in (1, 2):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Interactive)
        self.table.setColumnWidth(3, 220)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.table.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.table.setAccessibleName('Hardware catalog')
        self.table.setMinimumHeight(160)
        self.table.itemSelectionChanged.connect(self.show_detail)
        layout.addWidget(self.table, 1)
        self.detail = QLabel('')
        self.detail.setWordWrap(True)
        self.detail.setAccessibleName('Selected hardware family')
        layout.addWidget(self.detail)
        self.show_rows()

    def show_rows(self, _category=None):
        self.rows = catalog_rows(self.category.currentText())
        self.table.setRowCount(len(self.rows))
        for index, entry in enumerate(self.rows):
            for column, value in enumerate((entry.family, entry.category, entry.status, entry.interface)):
                item = QTableWidgetItem(value)
                item.setToolTip(f'{entry.family}: {entry.note}')
                self.table.setItem(index, column, item)
        rows = self.rows
        if rows:
            self.table.selectRow(0)
        self.show_detail()
        tally = {status: sum(1 for e in rows if e.status == status) for status in STATUSES}
        self.counts.setText(' · '.join(f'{status}: {count}' for status, count in tally.items()))

    def show_detail(self):
        selected = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        if not selected or selected[0].row() >= len(self.rows):
            self.detail.setText('Select a family to see what it needs.')
            return
        entry = self.rows[selected[0].row()]
        self.detail.setText(f'<b>{escape(entry.family)}</b> · {escape(entry.status)} · {escape(entry.interface)}<br>{escape(entry.note)}')
