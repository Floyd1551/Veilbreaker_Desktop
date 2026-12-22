"""Reusable native dialog for offline field calculations."""
import html
import json
import math
from copy import deepcopy
from pathlib import Path
from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
    QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QScrollArea,
    QTextBrowser, QVBoxLayout, QWidget,
)
from .field_tools import TOOLS, REGISTRY, calculate, format_snapshot
from .paths import data_root
from .tool_presets import delete_preset, list_presets, save_preset


class RFToolsDialog(QDialog):
    handoff_requested = Signal(dict)
    # A field library link (veilbreaker://reference/<slug>) chosen from the related references line.
    link_requested = Signal(str)

    def __init__(self, parent=None, embedded=False, preset_path=None):
        super().__init__(parent)
        self.embedded = embedded
        if embedded:
            self.setWindowFlags(Qt.WindowType.Widget)
        self.setWindowTitle('Field calculators')
        self.resize(760, 780)
        self.inputs = {}
        self.snapshot = None
        self._source = None
        self.preset_path = Path(preset_path) if preset_path is not None else data_root() / 'tool-presets.json'
        layout = QVBoxLayout(self)
        heading = QLabel('Field calculators')
        heading.setObjectName('section')
        layout.addWidget(heading)
        caption = QLabel('Offline planning tools · Results are calculated estimates, not measured signals.')
        caption.setWordWrap(True)
        layout.addWidget(caption)
        self.search = QLineEdit()
        self.search.setPlaceholderText('Find a calculator: power, wavelength, loss, margin…')
        self.search.setAccessibleName('Find a calculator')
        layout.addWidget(self.search)
        self.selector = QComboBox()
        self.selector.setAccessibleName('Calculator')
        layout.addWidget(self.selector)
        self.purpose = QLabel()
        self.purpose.setWordWrap(True)
        layout.addWidget(self.purpose)
        preset_heading = QLabel('Saved input presets · operator-entered specifications')
        preset_heading.setWordWrap(True)
        layout.addWidget(preset_heading)
        self.preset_selector = QComboBox()
        self.preset_selector.setAccessibleName('Saved calculator input preset')
        layout.addWidget(self.preset_selector)
        preset_actions = QHBoxLayout()
        self.preset_save_button = QPushButton('Save preset…')
        self.preset_load_button = QPushButton('Load inputs')
        self.preset_delete_button = QPushButton('Delete preset')
        for control in (self.preset_save_button, self.preset_load_button, self.preset_delete_button):
            preset_actions.addWidget(control)
        layout.addLayout(preset_actions)
        self.preset_status = QLabel()
        self.preset_status.setWordWrap(True)
        self.preset_status.hide()  # shown only while it has a message
        layout.addWidget(self.preset_status)
        self.source_label = QLabel()
        self.source_label.setWordWrap(True)
        self.source_label.hide()
        layout.addWidget(self.source_label)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setMinimumHeight(140)
        self.form_widget = QWidget()
        self.form = QFormLayout(self.form_widget)
        self.form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        scroll.setWidget(self.form_widget)
        layout.addWidget(scroll, 1)
        actions = QHBoxLayout()
        self.calculate_button = QPushButton('Calculate')
        self.calculate_button.setDefault(True)
        self.copy_button = QPushButton('Copy result with inputs')
        self.save_button = QPushButton('Save result…')
        self.handoff_button = QPushButton('Use path loss in new Link budget tab')
        self.handoff_button.setEnabled(False)
        self.handoff_button.hide()
        actions.addWidget(self.calculate_button)
        actions.addWidget(self.copy_button)
        actions.addWidget(self.save_button)
        layout.addLayout(actions)
        layout.addWidget(self.handoff_button)
        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        # Result, diagrams and chart share one scrolling output area so a
        # calculation never makes the panel taller than a laptop screen.
        output = QScrollArea()
        output.setObjectName('calculatorOutput')
        output.setWidgetResizable(True)
        output.setMinimumHeight(190)
        output_widget = QWidget()
        output_layout = QVBoxLayout(output_widget)
        output_layout.setContentsMargins(0, 0, 0, 0)
        # The result (value, inputs, method, limitations) comes first so it is
        # in view after Calculate; diagrams and the chart follow below it.
        self.result = QTextBrowser()
        self.result.setAccessibleName('Calculation result and assumptions')
        self.result.setMinimumHeight(180)
        output_layout.addWidget(self.result, 1)
        self.related_references = QLabel()
        self.related_references.setWordWrap(True)
        self.related_references.setAccessibleName('Related field references')
        self.related_references.setTextFormat(Qt.TextFormat.RichText)
        self.related_references.setTextInteractionFlags(Qt.TextInteractionFlag.LinksAccessibleByMouse
                                                        | Qt.TextInteractionFlag.LinksAccessibleByKeyboard)
        self.related_references.linkActivated.connect(self.link_requested)
        self.related_references.hide()
        output_layout.addWidget(self.related_references)
        from .rf_diagrams import RFDiagram
        self.diagram = RFDiagram(self)
        self.diagram.hide()
        output_layout.addWidget(self.diagram)
        from .engineering_diagrams import EngineeringDiagram
        self.flow_diagram = EngineeringDiagram(self)
        self.flow_diagram.hide()
        output_layout.addWidget(self.flow_diagram)
        from .calculator_charts import CalculatorChart
        self.chart = CalculatorChart(self)
        output_layout.addWidget(self.chart)
        output.setWidget(output_widget)
        self.output_area = output
        layout.addWidget(output, 2)
        close = QPushButton('Close')
        close.clicked.connect(self.accept)
        layout.addWidget(close)
        close.setVisible(not embedded)
        self.calculate_button.clicked.connect(self.run_calculation)
        self.copy_button.clicked.connect(self.copy_result)
        self.save_button.clicked.connect(self.save_result)
        self.handoff_button.clicked.connect(self.request_handoff)
        self.preset_save_button.clicked.connect(self._save_preset_clicked)
        self.preset_load_button.clicked.connect(self.load_selected_preset)
        self.preset_delete_button.clicked.connect(lambda: self.delete_selected_preset())
        self.search.textChanged.connect(self.filter_tools)
        self.selector.currentIndexChanged.connect(self.select_tool)
        self.filter_tools('')

    def reject(self):
        if not self.embedded:
            super().reject()

    def accept(self):
        if not self.embedded:
            super().accept()

    def filter_tools(self, query):
        previous = self.selector.currentData()
        self.selector.blockSignals(True)
        self.selector.clear()
        for tool in TOOLS:
            if query.casefold().strip() in (tool.title + ' ' + tool.purpose).casefold():
                self.selector.addItem(tool.title, tool.key)
        index = self.selector.findData(previous)
        if index >= 0:
            self.selector.setCurrentIndex(index)
        self.selector.blockSignals(False)
        if self.selector.currentData() != previous or not self.inputs:
            self.select_tool()

    def select_tool(self, *_):
        self._source = None
        self.source_label.hide()
        self.inputs = {}
        while self.form.rowCount():
            self.form.removeRow(0)
        tool = REGISTRY.get(self.selector.currentData())
        self.calculate_button.setEnabled(tool is not None)
        self.purpose.setText(tool.purpose if tool else 'No matching calculators. Try a broader search.')
        self._show_related_references(tool.key if tool else None)
        if tool:
            for field in tool.fields:
                entry = QLineEdit(f'{field.default:g}')
                entry.setAccessibleName(field.label)
                entry.setToolTip(f'Range: {field.minimum:g} to {field.maximum:g}. Decimal point or scientific notation accepted.')
                entry.textChanged.connect(self.invalidate)
                self.form.addRow(field.label, entry)
                self.inputs[field.key] = entry
        self.refresh_presets()
        self.invalidate()

    def _show_related_references(self, tool_id):
        from . import references
        related = [article for article in references.ARTICLES if tool_id and tool_id in article.related_tools]
        links = ' · '.join(f'<a href="veilbreaker://reference/{article.slug}" style="color: #72e2ed">{html.escape(article.title)}</a>'
                           for article in related)
        self.related_references.setText('Related references: ' + links if related else '')
        self.related_references.setVisible(bool(related))

    def refresh_presets(self, selected_id=None):
        self.preset_selector.clear()
        try:
            records = list_presets(self.preset_path, self.selector.currentData())
        except ValueError as exc:
            records = ()
            self._set_preset_status(str(exc))
        else:
            self._set_preset_status('')
        for record in records:
            self.preset_selector.addItem(record.get('name', 'Unnamed preset'), record['id'])
            self.preset_selector.setItemData(self.preset_selector.count() - 1,
                                             record.get('notes', ''), Qt.ItemDataRole.ToolTipRole)
        if selected_id:
            index = self.preset_selector.findData(selected_id)
            if index >= 0:
                self.preset_selector.setCurrentIndex(index)
        self.preset_save_button.setEnabled(bool(self.selector.currentData()))
        self.preset_load_button.setEnabled(bool(records))
        self.preset_delete_button.setEnabled(bool(records))

    def _save_preset_clicked(self):
        details = QDialog(self)
        details.setWindowTitle('Save calculator input preset')
        form = QFormLayout(details)
        name = QLineEdit()
        name.setAccessibleName('Preset name')
        notes = QLineEdit()
        notes.setAccessibleName('Preset notes')
        form.addRow('Name', name)
        form.addRow('Notes (optional)', notes)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(details.accept)
        buttons.rejected.connect(details.reject)
        form.addRow(buttons)
        if details.exec() == QDialog.DialogCode.Accepted:
            self.save_current_preset(name.text(), notes.text())

    def save_current_preset(self, name, notes=''):
        try:
            record = save_preset(self.preset_path, name, self.selector.currentData(),
                                 {key: entry.text() for key, entry in self.inputs.items()}, notes)
        except (ValueError, OSError) as exc:
            self._set_preset_status(f'Could not save preset: {exc}')
            return False
        self.refresh_presets(record['id'])
        self._set_preset_status(f'Saved operator input preset: {record["name"]}. No measurement was created.')
        return True

    def load_selected_preset(self):
        preset_id = self.preset_selector.currentData()
        try:
            record = next((item for item in list_presets(self.preset_path, self.selector.currentData())
                           if item['id'] == preset_id), None)
            if record is None or set(record['inputs']) != set(self.inputs):
                raise ValueError('Selected preset is unavailable or does not match this calculator.')
            calculate(record['tool_id'], record['inputs'])
        except (ValueError, OSError) as exc:
            self._set_preset_status(f'Could not load preset: {exc}')
            return False
        self._source = None
        self.source_label.hide()
        for key, value in record['inputs'].items():
            self.inputs[key].setText(f'{value:g}')
        self.invalidate()
        self._set_preset_status(f'Loaded operator inputs from {record["name"]}. Choose Calculate for a new result.')
        return True

    def delete_selected_preset(self, confirm=True):
        preset_id = self.preset_selector.currentData()
        if not preset_id:
            return False
        if confirm and QMessageBox.question(self, 'Delete input preset',
                                            'Delete this saved calculator input preset?') != QMessageBox.StandardButton.Yes:
            return False
        try:
            removed = delete_preset(self.preset_path, preset_id)
        except (ValueError, OSError) as exc:
            self._set_preset_status(f'Could not delete preset: {exc}')
            return False
        self.refresh_presets()
        self._set_preset_status('Deleted saved input preset.' if removed else 'Preset was already absent.')
        return removed

    def invalidate(self, *_):
        if self._source is not None:
            try:
                current = float(self.inputs['path_loss'].text())
            except (KeyError, ValueError):
                current = math.nan
            if not math.isclose(current, self._source['value'], rel_tol=1e-10, abs_tol=1e-9):
                self._source = None
                self.source_label.hide()
        self.snapshot = None
        self.result.clear()
        self.diagram.set_snapshot(None)
        self.flow_diagram.set_snapshot(None)
        self.chart.set_snapshot(None)
        self.copy_button.setEnabled(False)
        self.save_button.setEnabled(False)
        self.handoff_button.setEnabled(False)
        self.handoff_button.setVisible(self.selector.currentData() == 'fspl')
        self.status.setText('Enter values and choose Calculate.' if self.inputs else '')

    def _reveal_result(self):
        """Scroll each enclosing scroll area (the page's too, in short windows) to the result.

        ensureWidgetVisible() aims at a text widget's cursor rectangle, which is
        already in view when only the result's first line shows, so scroll to
        the whole widget rectangle instead.
        """
        parent = self.output_area.parentWidget()
        while parent is not None:
            content = parent.widget() if isinstance(parent, QScrollArea) else None
            if content is not None and content.isAncestorOf(self.result):
                top = self.result.mapTo(content, QPoint(0, 0)).y()
                half = min(self.result.height(), parent.viewport().height()) // 2
                parent.ensureVisible(0, top + half, 0, half)
            parent = parent.parentWidget()

    def _set_preset_status(self, text):
        self.preset_status.setText(text)
        self.preset_status.setVisible(bool(text))

    def run_calculation(self):
        self.invalidate()
        if not self.selector.currentData():
            return
        try:
            self.snapshot = calculate(self.selector.currentData(), {k: entry.text() for k, entry in self.inputs.items()})
        except ValueError as exc:
            self.status.setText(str(exc))
            return
        if self._source is not None:
            self.snapshot['source'] = deepcopy(self._source)
        self.result.setPlainText(format_snapshot(self.snapshot))
        self.diagram.set_snapshot(self.snapshot)
        self.flow_diagram.set_snapshot(self.snapshot)
        self.chart.set_snapshot(self.snapshot)
        self.output_area.verticalScrollBar().setValue(0)
        self._reveal_result()
        self.copy_button.setEnabled(True)
        self.save_button.setEnabled(True)
        self.handoff_button.setEnabled(self.snapshot['tool_id'] == 'fspl')
        self.status.setText('WARNING: Approximation is unsuitable for clearance decisions at these inputs. See limitations below.'
                            if self.snapshot['limitations'].startswith('WARNING:') else
                            'Calculated estimate. Review the assumptions below before applying it to a survey.')

    def apply_handoff(self, handoff):
        if handoff.get('tool_id') != 'link_budget' or self.selector.currentData() != 'link_budget':
            raise ValueError('Handoff destination must be Link budget.')
        source = handoff['source']
        self.inputs['path_loss'].setText(f'{handoff["inputs"]["path_loss"]:.15g}')
        self._source = deepcopy(source)
        self.source_label.setText('Path loss from Free-space path loss calculation · '
                                  f'{source["inputs"]["frequency"]:g} MHz, '
                                  f'{source["inputs"]["distance"]:g} km · ideal free-space model. '
                                  'Review all other link inputs, then calculate.')
        self.source_label.show()
        self.invalidate()

    def request_handoff(self):
        if self.snapshot is not None and self.snapshot.get('tool_id') == 'fspl':
            self.handoff_requested.emit(deepcopy(self.snapshot))

    def copy_result(self):
        if self.snapshot is not None:
            QApplication.clipboard().setText(format_snapshot(self.snapshot))
            self.status.setText('Copied result, inputs, method and limitations.')

    def save_result(self):
        if self.snapshot is None:
            return
        target, selected = QFileDialog.getSaveFileName(
            self, 'Save calculation snapshot', self.snapshot['tool_id'] + '.txt',
            'Text report (*.txt);;JSON snapshot (*.json)')
        if not target:
            return
        path = Path(target)
        # A typed extension takes precedence over the selected chooser filter.
        as_json = path.suffix.lower() == '.json' or (not path.suffix and selected.startswith('JSON'))
        # Keep the exact chooser path so its overwrite confirmation covers the file written.
        content = json.dumps(self.snapshot, ensure_ascii=False, indent=2, allow_nan=False) if as_json else format_snapshot(self.snapshot)
        try:
            path.write_text(content + '\n', encoding='utf-8')
        except OSError as exc:
            self.status.setText(f'Could not save calculation: {exc}')
            return
        self.status.setText(f'Saved calculation snapshot: {path}')
