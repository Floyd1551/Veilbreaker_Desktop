"""Browse Mobile project bundles copied into Desktop. Nothing is analysed until the operator chooses an item."""
from PySide6.QtCore import Qt, Slot
from PySide6.QtWidgets import (QAbstractItemView, QFileDialog, QHBoxLayout, QLabel, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout)

from .background_dialog import JobDialog
from .mobile_project_bundle import read_bundle
from .mobile_project_library import import_bundle, list_projects, read_project, unfiled_items
from .mobile_survey_import import load_mobile_survey
from .mobile_survey_ui import MobileSurveyReviewDialog

UNFILED = 'Unfiled items'
KIND_LABELS = {'capture': 'Capture', 'survey': 'Survey', 'walk': 'Walk'}
NO_SURVEY_OPEN = 'Open a Desktop survey first.'


def _plural(count, word):
    return f'{count} {word}' + ('' if count == 1 else 's')


def import_summary(result):
    present = result['items_present'] + result['projects_present']
    text = (f"Imported {_plural(result['items_added'], 'item')} and {_plural(result['projects_added'], 'project')}. "
            f"{present} {'was' if present == 1 else 'were'} already present.")
    if result['surveys_added']:
        text += f" {_plural(result['surveys_added'], 'survey')} {'was' if result['surveys_added'] == 1 else 'were'} added to Imported mobile surveys."
    for note in result['notes']:
        text += ' ' + note
    return text


def _table(headers):
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.horizontalHeader().setStretchLastSection(True)
    return table


class MobileProjectLibraryDialog(JobDialog):
    def __init__(self, parent, config, attach_input=None, attach_walk=None):
        super().__init__(parent)
        self.config, self.attach_input, self.attach_walk = config, attach_input, attach_walk
        self.project_rows, self.unfiled, self.item_rows = [], [], []
        self.mode, self.notice, self.refresh_after, self.pending_review, self.shown = '', '', False, None, None
        self.setWindowTitle('Mobile projects')
        self.resize(980, 680)
        layout = QVBoxLayout(self)
        info = QLabel('Project bundles exported from Veilbreaker Mobile. Each capture, survey and walk is kept exactly as the '
                      'phone stored it, and nothing is analysed automatically: choose an item to use it. Copies stay separate '
                      'from Desktop diagnostic surveys; keep the original bundle as a backup.')
        info.setTextFormat(Qt.TextFormat.PlainText)
        info.setWordWrap(True)
        layout.addWidget(info)
        self.projects = _table(['Project', 'Site', 'Items', 'Updated UTC'])
        layout.addWidget(self.projects, 1)
        self.items = _table(['Kind', 'Item', 'Details', 'Fingerprint'])
        layout.addWidget(self.items, 1)
        self.status = QLabel('Loading Mobile projects…')
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        actions = QHBoxLayout()
        self.import_button = self._button(actions, 'Import project bundle…', self.import_bundle_file)
        self.capture_button = self._button(actions, 'Use capture as diagnostic input', self.use_capture)
        self.walk_button = self._button(actions, 'Attach walk to the open survey', self.attach_selected_walk)
        self.open_survey_button = self._button(actions, 'Open survey', self.open_survey)
        self.refresh_button = self._button(actions, 'Refresh', self.refresh)
        self._button(actions, 'Close', self.reject)
        layout.addLayout(actions)
        self.controls = [self.projects, self.items, self.import_button, self.capture_button, self.walk_button,
                         self.open_survey_button, self.refresh_button]
        self.projects.itemSelectionChanged.connect(self.project_selected)
        self.items.itemSelectionChanged.connect(self.update_selection)
        self.refresh()

    def _button(self, layout, text, action):
        button = QPushButton(text)
        button.clicked.connect(action)
        layout.addWidget(button)
        return button

    def set_busy(self, busy):
        super().set_busy(busy)
        if not busy:
            self.update_selection()

    def selected_item(self):
        row = self.items.currentRow()
        if self.worker is not None or not self.items.selectedItems() or not 0 <= row < len(self.item_rows):
            return None
        return self.item_rows[row]

    def update_selection(self):
        item = self.selected_item()
        stored = item is not None and item['path'] is not None
        kind = item['kind'] if stored else None
        self.capture_button.setEnabled(kind == 'capture' and self.attach_input is not None)
        self.open_survey_button.setEnabled(kind == 'survey')
        self.walk_button.setEnabled(kind == 'walk' and self.attach_walk is not None)
        self.walk_button.setToolTip(NO_SURVEY_OPEN if self.attach_walk is None else '')
        self.capture_button.setToolTip('' if self.attach_input is not None else 'Captures can be used from the Survey workspace.')
        busy = self.worker is not None
        for control in (self.import_button, self.refresh_button, self.projects, self.items):
            control.setEnabled(not busy)

    def refresh(self):
        if self.worker is not None:
            return
        self.mode = 'list'
        self.status.setText('Checking saved Mobile projects…')
        self.start_job(lambda cancelled, progress: (list_projects(self.config), unfiled_items(self.config)))

    def import_bundle_file(self):
        if self.worker is not None:
            return
        path, _ = QFileDialog.getOpenFileName(self, 'Import Mobile project bundle', '', 'Mobile project bundle (*.zip)')
        if not path:
            return
        self.mode = 'import'
        self.status.setText('Checking every item in the bundle and saving exact copies…')

        def work(cancelled, progress):
            digest = read_bundle(path)['sha256']
            if cancelled():
                return None
            return import_bundle(self.config, path, digest)
        self.start_job(work)

    def project_selected(self):
        row = self.projects.currentRow()
        if self.worker is not None or not self.projects.selectedItems() or not 0 <= row < self.projects.rowCount():
            return
        if row >= len(self.project_rows):
            self.shown = UNFILED
            self.show_items(self.unfiled)
            return
        project_id = self.project_rows[row]['project_id']
        self.shown = project_id
        self.mode = 'project'
        self.status.setText('Checking the stored copies…')
        self.start_job(lambda cancelled, progress: read_project(self.config, project_id))

    def show_items(self, items):
        self.item_rows = items
        self.items.clearSelection()
        self.items.setRowCount(len(items))
        for row, item in enumerate(items):
            values = (KIND_LABELS[item['kind']], item['id'], item['summary'], (item['sha256'] or '—')[:12])
            for column, value in enumerate(values):
                self.items.setItem(row, column, QTableWidgetItem(value))
        self.update_selection()

    def use_capture(self):
        item = self.selected_item()
        if item is None or item['kind'] != 'capture' or item['path'] is None or self.attach_input is None:
            return
        if self.attach_input(item['path']):
            self.accept()

    def attach_selected_walk(self):
        item = self.selected_item()
        if item is None or item['kind'] != 'walk' or item['path'] is None or self.attach_walk is None:
            return
        if self.attach_walk(item['path']):
            self.status.setText('Walk attached to the open survey.')

    def open_survey(self):
        item = self.selected_item()
        if item is None or item['kind'] != 'survey' or item['path'] is None:
            return
        path = item['path']
        self.mode = 'open'
        self.status.setText('Checking the stored survey…')
        self.start_job(lambda cancelled, progress: (path, load_mobile_survey(path)))

    @Slot(object)
    def job_ready(self, value):
        if self.closing:
            return
        if self.mode == 'list':
            (self.project_rows, unavailable), self.unfiled = value
            self.projects.clearSelection()
            self.projects.setRowCount(len(self.project_rows) + bool(self.unfiled))
            for row, project in enumerate(self.project_rows):
                values = (project['name'], project['site_name'] or '', str(project['item_count']), project['updated_utc'])
                for column, text in enumerate(values):
                    self.projects.setItem(row, column, QTableWidgetItem(text))
            if self.unfiled:
                row = len(self.project_rows)
                for column, text in enumerate((UNFILED, '', str(len(self.unfiled)), '')):
                    self.projects.setItem(row, column, QTableWidgetItem(text))
            self.show_items([])
            count = f'{_plural(len(self.project_rows), "project")} saved.'
            if unavailable:
                count += f' {unavailable} unreadable or changed project record(s) were preserved.'
            self.status.setText((self.notice + ' ' if self.notice else '') + count)
            self.notice = ''
        elif self.mode == 'import' and value is not None:
            self.notice = import_summary(value)
            self.refresh_after = True
        elif self.mode == 'project':
            self.show_items(value['items'])
            extra = f" {value['unavailable']} unreadable record(s) were preserved." if value['unavailable'] else ''
            self.status.setText(f"{value['project']['name']}: {_plural(len(value['items']), 'item')}.{extra}")
        elif self.mode == 'open':
            self.pending_review = value

    @Slot()
    def job_finished(self):
        closing = self.closing
        super().job_finished()
        if closing:
            return
        if self.refresh_after:
            self.refresh_after = False
            self.refresh()
        elif self.pending_review is not None:
            (path, loaded), self.pending_review = self.pending_review, None
            if MobileSurveyReviewDialog(self, path, loaded, attach_input=self.attach_input).exec() == self.DialogCode.Accepted:
                self.accept()
