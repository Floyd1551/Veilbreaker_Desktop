"""Named operator area settings and saved coverage checks."""
import sqlite3

from PySide6.QtWidgets import QWidget, QComboBox, QPushButton, QInputDialog, QMessageBox

from .field_areas import FieldAreaStore
from .widgets import FlowLayout


class AreaProfilesPanel(QWidget):
    def __init__(self, owner):
        super().__init__(owner)
        self.owner = owner
        self.store = FieldAreaStore(owner.config.root / 'field-areas.sqlite3')
        self.loaded = None
        self.rows = {}
        self.available = True
        layout = FlowLayout(self)
        self.selector = QComboBox()
        self.selector.setAccessibleName('Saved field area')
        self.selector.setMinimumContentsLength(18)
        self.selector.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        layout.addWidget(self.selector)
        self.load_button = QPushButton('Load area')
        self.new_button = QPushButton('Save new…')
        self.update_button = QPushButton('Update area')
        self.delete_button = QPushButton('Delete…')
        for control, action in ((self.load_button, self.load_selected),
                                (self.new_button, self.save_new),
                                (self.update_button, self.update_selected),
                                (self.delete_button, self.delete_selected)):
            control.clicked.connect(action)
            layout.addWidget(control)
        self.selector.currentIndexChanged.connect(self.update_actions)
        self.refresh()

    def refresh(self, selected_id=None):
        try:
            rows = sorted(self.store.list(), key=lambda row: (row['name'].casefold(), row['area_id']))
        except (OSError, ValueError, sqlite3.Error) as exc:
            self.available = False
            self.owner.status.setText(f'Could not read saved areas: {exc}')
            rows = []
        else:
            self.available = True
        self.rows = {row['area_id']: row for row in rows}
        self.selector.blockSignals(True)
        try:
            self.selector.clear()
            for row in rows:
                self.selector.addItem(row['name'], row['area_id'])
            if not rows:
                self.selector.addItem('No saved areas', None)
            index = self.selector.findData(selected_id)
            if index >= 0:
                self.selector.setCurrentIndex(index)
        finally:
            self.selector.blockSignals(False)
        self.update_actions()

    def update_actions(self, *_args):
        selected_id = self.selector.currentData()
        self.load_button.setEnabled(self.available and selected_id in self.rows)
        self.new_button.setEnabled(self.available)
        self.delete_button.setEnabled(self.available and selected_id in self.rows)
        self.update_button.setEnabled(bool(self.available and self.loaded and selected_id == self.loaded['area_id']))

    def load_selected(self):
        if self.owner.worker is not None:
            return
        try:
            profile = self.store.get(self.selector.currentData())
            if profile is None:
                raise ValueError('The selected area was removed. Refresh the saved-area list.')
            self.owner.load_area_profile(profile)
        except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, OverflowError, sqlite3.Error) as exc:
            self.refresh(self.loaded['area_id'] if self.loaded else None)
            self.owner.status.setText(f'Could not load area: {exc}')
            return
        self.loaded = profile
        self.refresh(profile['area_id'])

    def save_new(self):
        if self.owner.worker is not None:
            return
        name, accepted = QInputDialog.getText(self, 'Save field area', 'Area name')
        if accepted:
            self._save(name)

    def update_selected(self):
        if self.owner.worker is None and self.loaded and self.selector.currentData() == self.loaded['area_id']:
            self._save(self.loaded['name'], self.loaded)

    def _save(self, name, previous=None):
        try:
            bounds, options = self.owner.area_settings()
            snapshot = self.owner.coverage_result
            if snapshot is not None and (snapshot.get('bounds') != bounds or snapshot.get('check_options') != options):
                snapshot = None
            expected = {} if previous is None else {
                'area_id': previous['area_id'], 'expected_revision': previous['revision']}
            profile = self.store.save(name, bounds, options, snapshot, **expected)
        except (OSError, ValueError, sqlite3.Error) as exc:
            self.owner.status.setText(f'Could not save area: {exc}')
            return
        self.loaded = profile
        self.refresh(profile['area_id'])
        snapshot = profile['snapshot']
        self.owner.status.setText(
            f"Area saved with check from {snapshot['checked_utc']}." if snapshot else
            'Area settings saved. Check local data, then Update area to retain the results.')

    def delete_selected(self):
        if self.owner.worker is not None:
            return
        profile = self.rows.get(self.selector.currentData())
        if profile is None:
            return
        answer = QMessageBox.question(self, 'Delete saved area',
            f"Delete {profile['name']} and its saved coverage check?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.store.delete(profile['area_id'], expected_revision=profile['revision'])
        except (OSError, ValueError, sqlite3.Error) as exc:
            self.owner.status.setText(f'Could not delete area: {exc}')
            return
        if self.loaded and self.loaded['area_id'] == profile['area_id']:
            self.loaded = None
        self.refresh()
        self.owner.status.setText('Saved area deleted.')
