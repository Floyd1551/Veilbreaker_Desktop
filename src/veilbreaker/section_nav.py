"""Grouped section list with the method names of QTabWidget.

Investigate and Configuration use it in place of a tab row so every section is
visible at once, grouped under headings, without nested tabs. Existing code
that calls addTab, indexOf, setCurrentWidget, tabText or listens to
currentChanged keeps working unchanged.

In compact windows (set_compact) the side list gives its width back to the
panel and a drop-down above the panel lists the same groups and sections.
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QListWidget, QListWidgetItem, QStackedWidget, QVBoxLayout, QWidget

LIST_WIDTH = 184
_PANEL = Qt.ItemDataRole.UserRole


class SectionNavigator(QWidget):
    currentChanged = Signal(int)

    def __init__(self, accessible_name, parent=None):
        super().__init__(parent)
        self.setAccessibleName(accessible_name)
        self.section_list = QListWidget()
        self.section_list.setObjectName('sectionList')
        self.section_list.setAccessibleName(accessible_name + ' list')
        self.section_list.setFixedWidth(LIST_WIDTH)
        self.section_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.section_list.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.section_list.setWordWrap(False)
        # Rows mirror section_list exactly; headings are disabled entries.
        self.section_picker = QComboBox()
        self.section_picker.setAccessibleName('Choose section: ' + accessible_name)
        self.section_picker.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.section_picker.hide()
        self.stack = QStackedWidget()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(10)
        outer.addWidget(self.section_picker, 0, Qt.AlignmentFlag.AlignLeft)
        body = QHBoxLayout()
        body.setSpacing(14)
        body.addWidget(self.section_list, 0, Qt.AlignmentFlag.AlignTop)
        body.addWidget(self.stack, 1)
        outer.addLayout(body, 1)
        self._rows = []
        self._current = -1
        self.section_list.currentRowChanged.connect(self._row_changed)
        self.section_picker.currentIndexChanged.connect(self._picker_changed)

    # Building
    def add_group(self, title):
        item = QListWidgetItem(title)
        item.setFlags(Qt.ItemFlag.NoItemFlags)
        font = item.font()
        font.setBold(True)
        item.setFont(font)
        item.setToolTip(title)
        self.section_list.addItem(item)
        self.section_picker.addItem(title)
        self.section_picker.model().item(self.section_picker.count() - 1).setEnabled(False)
        self._fit_height()

    def set_compact(self, compact):
        """Show a drop-down above the panel instead of the side list."""
        self.section_list.setVisible(not compact)
        self.section_picker.setVisible(compact)

    def addTab(self, widget, title):
        index = len(self._rows)
        item = QListWidgetItem(title)
        item.setData(_PANEL, index)
        item.setToolTip(title)
        self.section_list.addItem(item)
        self.section_picker.blockSignals(True)
        self.section_picker.addItem(title)
        self.section_picker.blockSignals(False)
        self._rows.append(self.section_list.count() - 1)
        self.stack.addWidget(widget)
        self._fit_height()
        if index == 0:
            self.setCurrentIndex(0)
        return index

    def removeTab(self, index):
        if not 0 <= index < len(self._rows):
            return
        previous = self.currentWidget()
        old_index = self._current
        removed = self.stack.widget(index)
        self.section_list.blockSignals(True)
        self.section_list.takeItem(self._rows[index])
        self.section_picker.blockSignals(True)
        self.section_picker.removeItem(self._rows[index])
        self.stack.removeWidget(removed)
        self._rows = []
        for row in range(self.section_list.count()):
            item = self.section_list.item(row)
            if item.data(_PANEL) is not None:
                item.setData(_PANEL, len(self._rows))
                self._rows.append(row)
        if not self._rows:
            self._current = -1
        else:
            keep = self.stack.indexOf(previous) if previous is not removed else -1
            self._current = keep if keep >= 0 else min(index, len(self._rows) - 1)
            self.section_list.setCurrentRow(self._rows[self._current])
            self.stack.setCurrentIndex(self._current)
        self.section_picker.setCurrentIndex(self.section_list.currentRow())
        self.section_picker.blockSignals(False)
        self.section_list.blockSignals(False)
        self._fit_height()
        if self._current != old_index:
            self.currentChanged.emit(self._current)

    # QTabWidget-compatible queries
    def count(self):
        return len(self._rows)

    def widget(self, index):
        return self.stack.widget(index) if 0 <= index < len(self._rows) else None

    def indexOf(self, widget):
        return self.stack.indexOf(widget)

    def tabText(self, index):
        return self.section_list.item(self._rows[index]).text() if 0 <= index < len(self._rows) else ''

    def currentIndex(self):
        return self._current

    def currentWidget(self):
        return self.widget(self._current)

    # Selection
    def setCurrentIndex(self, index):
        if 0 <= index < len(self._rows):
            self.section_list.setCurrentRow(self._rows[index])

    def setCurrentWidget(self, widget):
        self.setCurrentIndex(self.indexOf(widget))

    def show_section(self, title):
        for index in range(self.count()):
            if self.tabText(index) == title:
                self.setCurrentIndex(index)
                return
        names = ', '.join(self.tabText(index) for index in range(self.count()))
        raise ValueError(f'Unknown section {title!r}; choose from {names}')

    def _picker_changed(self, row):
        item = self.section_list.item(row)
        if item is not None and item.data(_PANEL) is not None:
            self.section_list.setCurrentRow(row)

    def _row_changed(self, row):
        self.section_picker.blockSignals(True)
        self.section_picker.setCurrentIndex(row)
        self.section_picker.blockSignals(False)
        item = self.section_list.item(row)
        index = item.data(_PANEL) if item is not None else None
        if index is None or index == self._current:
            return
        self._current = index
        self.stack.setCurrentIndex(index)
        self.currentChanged.emit(index)

    # Every section stays visible: the list never scrolls inside itself.
    def _fit_height(self):
        rows = self.section_list
        rows.ensurePolished()
        height = sum(rows.sizeHintForRow(row) for row in range(rows.count()))
        rows.setMinimumHeight(height + 2 * rows.frameWidth() + 6)

    def showEvent(self, event):
        self._fit_height()
        super().showEvent(event)
