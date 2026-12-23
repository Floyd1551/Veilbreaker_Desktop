"""Configuration › Offline data: import the operator's NOAA Weather Radio transmitter list."""
from pathlib import Path

from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QVBoxLayout)

from .noaa_reference import import_reference, load_reference

INTRO = ('Import a CSV of NOAA Weather Radio transmitters so the band survey can list candidate stations for each '
         'channel it hears. Columns: call_sign, frequency_mhz, site, latitude, longitude; optional power_w and source. '
         'Veilbreaker does not bundle a list and does not decode the station identification, so matches are '
         'candidates, not confirmations.')


class NOAAReferenceDialog(QDialog):
    def __init__(self, root, parent=None):
        super().__init__(parent)
        self.root = Path(root)
        self.setWindowTitle('NOAA Weather Radio transmitters')
        layout = QVBoxLayout(self)
        intro = QLabel(INTRO)
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        self.status_label.setAccessibleName('Transmitter list status')
        layout.addWidget(self.status_label)
        source_row = QHBoxLayout()
        source_row.addWidget(QLabel('Where the list came from:'))
        self.source = QLineEdit()
        self.source.setAccessibleName('Source of the transmitter list')
        self.source.setPlaceholderText('For example: NWS station listing, copied 2026-12-23')
        source_row.addWidget(self.source, 1)
        layout.addLayout(source_row)
        choose = QPushButton('Import CSV…')
        choose.clicked.connect(self.choose_file)
        layout.addWidget(choose)
        self.error_label = QLabel()
        self.error_label.setWordWrap(True)
        self.error_label.setObjectName('errorText')
        layout.addWidget(self.error_label)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.refresh()

    def refresh(self):
        stored = load_reference(self.root)
        if not stored:
            self.status_label.setText('No transmitter list imported.')
            return
        source = stored.get('source') or 'not stated'
        self.status_label.setText(f"{len(stored['transmitters'])} transmitters · SHA-256 {stored['sha256'][:8]}… · source: {source}")

    def choose_file(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Import NOAA Weather Radio transmitters', '', 'CSV files (*.csv)')
        if path:
            self.import_path(Path(path))

    def import_path(self, path):
        try:
            import_reference(self.root, path, self.source.text())
        except (OSError, ValueError, UnicodeDecodeError) as exc:
            self.error_label.setText(f'Not imported: {exc}')
            return False
        self.error_label.setText('')
        self.refresh()
        return True
