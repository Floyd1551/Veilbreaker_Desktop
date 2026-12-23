"""In-app management of regional terrain and structure reference packs."""
from functools import partial
import threading
import json

from PySide6.QtCore import Qt, Slot, QStandardPaths, QSignalBlocker
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout,
                               QHeaderView, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea,
                               QListWidget, QListWidgetItem, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)
from pathlib import Path

from .background_dialog import JobDialog
from .regional_pack_download import download_and_install, download_terrain_batch, sanitized_source_url
from .regional_packs import RegionalPackStore
from .usgs_terrain_catalog import search_terrain_products, plan_terrain_products
from .conus_terrain_areas import STATE_CENTERS, CONUS_BOUNDS, starter_bounds
from .widgets import FlowLayout


def _install_job(root, kind, path, metadata, cancelled, progress):
    return {'installed': RegionalPackStore(root).install_local(kind, path, metadata, cancelled, progress)}


def _download_job(root, kind, url, metadata, checksum, cancelled, progress):
    return {'installed': download_and_install(RegionalPackStore(root), kind, url, metadata, cancelled,
                                              progress, expected_sha256=checksum or None)}


def _batch_job(root, products, datum, units, stop, cancelled, progress):
    return {'batch': download_terrain_batch(RegionalPackStore(root), products, datum, units,
                                           lambda: stop.is_set() or cancelled(), progress)}


class TerrainBatchReview(QDialog):
    """Review catalog products and their shared, operator-confirmed elevation metadata."""
    def __init__(self, parent, products, installed):
        super().__init__(parent)
        self.setWindowTitle('Review USGS terrain tiles')
        self.resize(750, 520)
        layout = QVBoxLayout(self)
        hint = QLabel('Select up to 20 tiles. Source dates and sizes are catalog estimates; raster extent and no-data are validated separately. Matching terrain packs are checksum-verified before they are skipped; conflicting datum or units stop the batch. Damaged packs are retained and a new copy is installed. Older redirected downloads may not record the original URL. Confirm datum and units from the source metadata for every selected tile.')
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.items = QListWidget()
        self.items.setAccessibleName('Terrain tiles to download')
        for product in products:
            origin = sanitized_source_url(product['url'])
            available = origin in installed
            item = QListWidgetItem(f"{product['title']} · {product.get('bytes', 0)/1024/1024:.0f} MiB · {product['source_date']}" + (' · Present; verify on download' if available else ''))
            item.setData(Qt.ItemDataRole.UserRole, product)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            item.setToolTip(f"{product['source']} · {product['license']}\n{origin}\nReported bounds: {product.get('reported_bounds_wgs84', 'unknown')}")
            self.items.addItem(item)
        layout.addWidget(self.items, 1)
        self.summary = QLabel()
        layout.addWidget(self.summary)
        form = QFormLayout()
        self.datum = QLineEdit()
        self.datum.setPlaceholderText('Confirm from source metadata, e.g. NAVD88')
        self.units = QComboBox()
        self.units.addItems(['Select elevation units', 'm', 'ft', 'us-ft'])
        form.addRow('Vertical datum', self.datum)
        form.addRow('Elevation units', self.units)
        layout.addLayout(form)
        controls = QHBoxLayout()
        cancel = QPushButton('Cancel')
        cancel.clicked.connect(self.reject)
        self.download_button = QPushButton('Download selected tiles')
        self.download_button.clicked.connect(self.accept)
        controls.addWidget(cancel)
        controls.addWidget(self.download_button)
        layout.addLayout(controls)
        self.items.itemChanged.connect(self.update_review)
        self.datum.textChanged.connect(self.update_review)
        self.units.currentIndexChanged.connect(self.update_review)
        self.update_review()

    def selected_products(self):
        return [self.items.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.items.count())
                if self.items.item(i).checkState() == Qt.CheckState.Checked]

    def update_review(self, *_args):
        products = self.selected_products()
        total = sum(p.get('bytes', 0) for p in products)
        self.summary.setText(f'{len(products)} selected · estimated {total / 1024 / 1024:.0f} MiB · maximum 20 tiles per batch')
        self.download_button.setEnabled(1 <= len(products) <= 20 and bool(self.datum.text().strip()) and self.units.currentIndex() > 0)


def _verify_job(root, pack_id, cancelled, progress):
    return {'verified': RegionalPackStore(root).verify(pack_id, cancelled), 'pack_id': pack_id}


def _bundled_structures_job(config, cancelled, progress):
    from .deployment_data import install_bundled_structures
    return {'bundled_structures': install_bundled_structures(config, cancelled=cancelled, progress=progress)}


def _search_usgs_job(bounds, cancelled, progress):
    result = search_terrain_products(bounds, cancelled, progress)
    result['plan'] = plan_terrain_products(bounds, result['products'])
    return {'catalog': result}


def _coverage_job(root, catalog_path, bounds, sample_grid, cancelled, progress, verify_integrity=False, verify_cell=False, verify_map=False):
    from .area_coverage import area_preview
    from .deployment_data import bundled_map
    from .area_map_readiness import check_catalog_maps
    try:
        included = bundled_map()
        included_error = None
    except (OSError, ValueError) as exc:
        included = None
        included_error = 'Included map could not be inspected: ' + str(exc)
    map_inspection = check_catalog_maps(catalog_path, included, bounds, cancelled, progress, verify_checksum=verify_map)
    if included_error:
        map_inspection['complete'] = False
        map_inspection['warnings'].append(included_error)
    maps = map_inspection['entries']
    store=RegionalPackStore(Path(root)/'regional-packs')
    cell_root = Path(root)/'cell-references'
    dataset_id = before = None
    if verify_cell:
        from .cell_reference import active_reference, reference_database_signature
        try:
            reference = active_reference(cell_root)
            if reference:
                dataset_id = reference['dataset_id']
                before = reference_database_signature(cell_root, dataset_id)
        except (OSError, ValueError, KeyError, TypeError):
            pass
    report=area_preview(bounds,store.list_packs(),maps,cell_root,cancelled)
    report['map_inspection']=map_inspection
    if verify_cell:
        from .cell_reference import verify_reference_database
        report['cell_integrity'] = verify_reference_database(cell_root, dataset_id=dataset_id, cancelled=cancelled)
        if cancelled():
            raise ValueError('Area verification cancelled.')
        try:
            current = active_reference(cell_root)
            after = reference_database_signature(cell_root, dataset_id) if dataset_id else None
        except (OSError, ValueError, KeyError, TypeError):
            current = after = None
        stable = (dataset_id and report['cell'].get('dataset_id') == dataset_id and current and current == reference and current.get('dataset_id') == dataset_id and before is not None
                  and before == after == report['cell_integrity'].get('file_signature')
                  and report['cell_integrity']['status'] == 'verified')
        report['cell_integrity']['counts_status'] = 'stable' if stable else 'unverified'
        if not stable and report['cell'].get('count') is not None:
            report['cell']['count'] = None
            report['cell']['groups'] = []
            report['cell']['status'] = 'counts withheld'
            report['cell']['note'] += ' Counts withheld because the database check and query could not be tied to the same stable active reference.'
    if verify_integrity:
        from .area_pack_integrity import verify_area_packs
        report['integrity']=verify_area_packs(store,bounds,cancelled,progress)
        if cancelled():
            raise ValueError('Area verification cancelled.')
    if sample_grid is not None:
        integrity=report.get('integrity')
        unsafe=integrity and (not integrity['complete'] or any(
            row.get('kind') == 'terrain' and row.get('status') != 'verified' for row in integrity['packs']))
        if unsafe:
            report['terrain']['sample']=dict(status='skipped_integrity',note='Terrain sampling skipped because verification was incomplete or a terrain pack failed verification. Repair or remove affected packs and check again.')
        elif sample_grid == 'full':
            from .terrain_area_sample import scan_area
            report['terrain']['sample']=scan_area(store,bounds,cancelled)
        else:
            from .terrain_area_sample import sample_area
            report['terrain']['sample']=sample_area(store,bounds,cancelled,grid_size=sample_grid)
    report['check_options'] = dict(sample_grid=sample_grid, verify_integrity=verify_integrity,
                                   verify_cell=verify_cell, verify_map=verify_map)
    # Map file signatures use tuples locally; saved reports use portable JSON.
    return {'coverage': json.loads(json.dumps(report, allow_nan=False))}


class RegionalPacksDialog(JobDialog):
    def __init__(self, parent, config):
        super().__init__(parent)
        self.config = config
        self.store = RegionalPackStore(config.root / 'regional-packs')
        self.rows = []
        self.setWindowTitle('Regional terrain and structure packs')
        self.resize(980, 760)
        layout = QVBoxLayout(self)
        introduction = QLabel('Prepare local data before field work. Terrain is bare earth; structure records are references, not serving-cell or carrier identification.')
        introduction.setWordWrap(True)
        layout.addWidget(introduction)
        self.workspace_tabs = QTabWidget()
        installed_page = QWidget()
        installed_layout = QVBoxLayout(installed_page)
        prepare_page = QWidget()
        prepare_layout = QVBoxLayout(prepare_page)
        self.workspace_tabs.addTab(installed_page, 'Installed packs')
        prepare_scroll = QScrollArea()
        prepare_scroll.setWidgetResizable(True)
        prepare_scroll.setWidget(prepare_page)
        self.workspace_tabs.addTab(prepare_scroll, 'Add / download')
        coverage_page = QWidget()
        self.coverage_page = QScrollArea()
        self.coverage_page.setWidgetResizable(True)
        self.coverage_page.setWidget(coverage_page)
        coverage_layout = QVBoxLayout(coverage_page)
        self.workspace_tabs.addTab(self.coverage_page, 'Area preview')
        coverage_hint = QLabel('Check offline data for a WGS84 area before field work. Extents are indicative; validate terrain, cell identities and site conditions separately.')
        coverage_hint.setWordWrap(True);coverage_layout.addWidget(coverage_hint)
        self.coverage_bounds = QLineEdit()
        self.coverage_bounds.setPlaceholderText('west, south, east, north · WGS84 degrees')
        self.coverage_bounds.setAccessibleName('Area preview bounds')
        coverage_layout.addWidget(self.coverage_bounds)
        coverage_actions = FlowLayout()
        self.coverage_preset = QPushButton('Huntsville, AL area')
        self.coverage_preset.clicked.connect(self.coverage_huntsville)
        self.coverage_conus_button = QPushButton('CONUS overview')
        self.coverage_conus_button.clicked.connect(self.coverage_conus)
        self.coverage_check = QPushButton('Check local data')
        self.coverage_check.clicked.connect(self.check_coverage)
        self.coverage_cancel = QPushButton('Cancel area check')
        self.coverage_cancel.setEnabled(False)
        self.coverage_cancel.clicked.connect(self.cancel_coverage)
        self.coverage_save = QPushButton('Save preview report…')
        self.coverage_save.setEnabled(False)
        self.coverage_save.clicked.connect(self.save_coverage_report)
        coverage_actions.addWidget(self.coverage_preset);coverage_actions.addWidget(self.coverage_conus_button);coverage_actions.addWidget(self.coverage_check);coverage_actions.addWidget(self.coverage_cancel);coverage_actions.addWidget(self.coverage_save)
        coverage_layout.addLayout(coverage_actions)
        self.coverage_options_toggle = QPushButton('Check options…')
        self.coverage_options_toggle.setCheckable(True)
        self.coverage_options_summary = QLabel()
        self.coverage_options_summary.setWordWrap(True)
        options_heading = QHBoxLayout()
        options_heading.addWidget(self.coverage_options_toggle)
        options_heading.addWidget(self.coverage_options_summary, 1)
        coverage_layout.addLayout(options_heading)
        self.coverage_options_panel = QWidget()
        options_layout = QVBoxLayout(self.coverage_options_panel)
        options_layout.setContentsMargins(0, 0, 0, 0)
        self.coverage_options_toggle.toggled.connect(self.coverage_options_panel.setVisible)
        self.coverage_options_panel.hide()
        coverage_layout.addWidget(self.coverage_options_panel)
        self.coverage_sample = QCheckBox('Also check terrain for no-data')
        self.coverage_sample.setToolTip('Optional no-data check: a sparse grid preview, or a full-resolution scan of every pixel in the area. '
                                        'Neither reverifies file checksums.')
        self.coverage_grid = QComboBox()
        self.coverage_grid.setAccessibleName('Terrain sample grid density')
        for size in (11,21,41):
            self.coverage_grid.addItem(f'{size} × {size} · {size*size} points',size)
        self.coverage_grid.addItem('Every pixel · full resolution','full')
        self.coverage_grid.setEnabled(False)
        self.coverage_sample.toggled.connect(self.coverage_grid.setEnabled)
        sample_row=QHBoxLayout();sample_row.addWidget(self.coverage_sample);sample_row.addWidget(self.coverage_grid);options_layout.addLayout(sample_row)
        self.coverage_verify = QCheckBox('Verify intersecting terrain and structure packs')
        self.coverage_verify.setToolTip('Optional SHA-256 integrity check. It can take time and does not prove map coverage, data accuracy, or absence of terrain gaps.')
        options_layout.addWidget(self.coverage_verify)
        self.coverage_verify_cell = QCheckBox('Verify active cell reference database')
        self.coverage_verify_cell.setToolTip('Compare the derived SQLite database against its saved checksum. Older references without a database checksum remain unverified. This can take time.')
        options_layout.addWidget(self.coverage_verify_cell)
        self.coverage_verify_map = QCheckBox('Verify map archive checksums')
        self.coverage_verify_map.setToolTip('Optional checksum comparison when a local source checksum is available. Map headers are inspected on every area check. Checksums do not prove map detail or authenticity.')
        options_layout.addWidget(self.coverage_verify_map)
        self.coverage_notice = QLabel('Check local data to record an availability snapshot.')
        self.coverage_notice.setTextFormat(Qt.TextFormat.PlainText)
        self.coverage_notice.setWordWrap(True)
        coverage_layout.addWidget(self.coverage_notice)
        self.coverage_table = QTableWidget(0, 2)
        self.coverage_table.setHorizontalHeaderLabels(['Layer', 'Result'])
        self.coverage_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.coverage_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.coverage_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.coverage_table.setMinimumHeight(180)
        self.coverage_table.itemSelectionChanged.connect(self.show_coverage_details)
        coverage_layout.addWidget(self.coverage_table, 1)
        self.coverage_details = QPlainTextEdit()
        self.coverage_details.setReadOnly(True)
        self.coverage_details.setAccessibleName('Selected coverage layer details')
        self.coverage_details.setMaximumHeight(90)
        self.coverage_details.setPlainText('Select an area and check local data, then select a layer for details.')
        coverage_layout.addWidget(self.coverage_details)
        self.coverage_result = None
        self.coverage_running = False
        self.coverage_bounds.textChanged.connect(self.invalidate_coverage)
        self.coverage_sample.toggled.connect(self.invalidate_coverage)
        self.coverage_grid.currentIndexChanged.connect(self.invalidate_coverage)
        self.coverage_verify.toggled.connect(self.invalidate_coverage)
        self.coverage_verify_cell.toggled.connect(self.invalidate_coverage)
        self.coverage_verify_map.toggled.connect(self.invalidate_coverage)
        for control in (self.coverage_sample, self.coverage_verify, self.coverage_verify_cell, self.coverage_verify_map):
            control.toggled.connect(self.update_area_options_summary)
        self.coverage_grid.currentIndexChanged.connect(self.update_area_options_summary)
        self.update_area_options_summary()
        layout.addWidget(self.workspace_tabs, 1)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(['Kind', 'Pack', 'WGS84 bounds', 'Source / date', 'Size', 'Status'])
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.itemSelectionChanged.connect(self.select_pack)
        installed_layout.addWidget(self.table, 2)
        self.details = QLabel('Select a pack for its full provenance and checksum.')
        self.details.setTextFormat(Qt.TextFormat.PlainText)
        self.details.setWordWrap(True)
        installed_layout.addWidget(self.details)
        existing = QHBoxLayout()
        self.verify_button = QPushButton('Verify SHA-256')
        self.verify_button.clicked.connect(self.verify_selected)
        self.remove_button = QPushButton('Remove pack…')
        self.remove_button.clicked.connect(self.remove_selected)
        self.records_button = QPushButton('View records')
        self.records_button.clicked.connect(self.show_structure_records)
        for button in (self.verify_button, self.remove_button, self.records_button):
            existing.addWidget(button)
        installed_layout.addLayout(existing)
        self.structures_table = QTableWidget(0, 4)
        self.structures_table.setHorizontalHeaderLabels(['Structure ID', 'Longitude', 'Latitude', 'Owner / height'])
        self.structures_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.structures_table.setMaximumHeight(180)
        self.structures_table.hide()
        installed_layout.addWidget(self.structures_table)
        form = QFormLayout()
        self.kind = QComboBox()
        self.kind.addItem('Terrain · GeoTIFF', 'terrain')
        self.kind.addItem('Physical structures · GeoJSON', 'structures')
        self.name = QLineEdit()
        self.source = QLineEdit()
        self.license = QLineEdit()
        self.date = QLineEdit()
        self.datum = QLineEdit()
        self.units = QComboBox()
        self.units.addItems(['Select elevation units', 'm', 'ft', 'us-ft'])
        self.bounds = QLineEdit()
        self.bounds.setPlaceholderText('west, south, east, north · WGS84 degrees')
        self.huntsville_button = QPushButton('Huntsville, AL area')
        self.huntsville_button.clicked.connect(self.use_huntsville_area)
        self.url = QLineEdit()
        self.url.setPlaceholderText('https://provider.example/region.tif (URL query is not saved)')
        self.checksum = QLineEdit()
        self.checksum.setPlaceholderText('Optional published SHA-256')
        for label, widget in [('Data class', self.kind), ('Pack name', self.name), ('Source / provider', self.source),
                              ('License / terms', self.license), ('Source data date', self.date),
                              ('Terrain vertical datum', self.datum), ('Terrain elevation units', self.units),
                              ('Area bounds / structure extent', self.bounds), ('HTTPS download URL', self.url),
                              ('Expected checksum', self.checksum)]:
            form.addRow(label, widget)
        prepare_layout.addLayout(form)
        prepare_layout.addWidget(self.huntsville_button)
        self.state_picker = QComboBox()
        self.state_picker.setAccessibleName('Contiguous U.S. state starter area')
        self.state_picker.addItem('Choose a state starter area')
        self.state_picker.addItems(sorted(STATE_CENTERS))
        self.state_picker.currentIndexChanged.connect(self.use_state_area)
        prepare_layout.addWidget(self.state_picker)
        state_note = QLabel('State choices start a small editable 2° × 2° search window, not a state boundary or complete state coverage. Move the window or enter survey-area bounds.')
        state_note.setWordWrap(True);prepare_layout.addWidget(state_note)
        self.move_west = QPushButton('← West');self.move_east = QPushButton('East →')
        self.move_north = QPushButton('↑ North');self.move_south = QPushButton('South ↓')
        self.move_west.clicked.connect(lambda: self.shift_search_area(-1,0))
        self.move_east.clicked.connect(lambda: self.shift_search_area(1,0))
        self.move_north.clicked.connect(lambda: self.shift_search_area(0,1))
        self.move_south.clicked.connect(lambda: self.shift_search_area(0,-1))
        move_row=FlowLayout()
        for button in (self.move_west,self.move_east,self.move_north,self.move_south): move_row.addWidget(button)
        prepare_layout.addLayout(move_row)
        catalog_row = QHBoxLayout()
        self.search_button = QPushButton('Find USGS terrain for area')
        self.search_button.clicked.connect(self.search_usgs)
        self.preview_search_area = QPushButton('Check offline coverage for this area')
        self.preview_search_area.clicked.connect(self.check_search_area)
        self.catalog_view = QComboBox()
        self.catalog_view.addItem('Suggested tiles', 'suggested')
        self.catalog_view.addItem('All catalog results', 'all')
        self.catalog_view.currentIndexChanged.connect(self.show_catalog_products)
        self.catalog_result = None
        self.bounds.textChanged.connect(self.invalidate_catalog)
        self.catalog_summary = QLabel('Search an area to review suggested tiles and estimated download size.')
        self.catalog_summary.setWordWrap(True)
        self.catalog_summary.setTextFormat(Qt.TextFormat.PlainText)
        self.products = QComboBox()
        self.products.setAccessibleName('USGS terrain products for area')
        self.products.setMinimumContentsLength(25)
        self.products.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.use_product_button = QPushButton('Use selected product')
        self.use_product_button.clicked.connect(self.use_product)
        self.batch_button = QPushButton('Review suggested tiles…')
        self.batch_button.clicked.connect(self.review_suggested_tiles)
        prepare_layout.addWidget(self.search_button)
        prepare_layout.addWidget(self.preview_search_area)
        prepare_layout.addWidget(self.catalog_view)
        prepare_layout.addWidget(self.catalog_summary)
        catalog_row.addWidget(self.products, 1)
        catalog_row.addWidget(self.use_product_button)
        prepare_layout.addLayout(catalog_row)
        prepare_layout.addWidget(self.batch_button)
        hint = QLabel('Structure bounds are declared by the dataset provider and do not prove completeness. Terrain bounds are read from the raster; no-data gaps may remain. Downloads contact only the URL you choose.')
        hint.setWordWrap(True)
        prepare_layout.addWidget(hint)
        actions = QHBoxLayout()
        self.import_button = QPushButton('Import local file…')
        self.import_button.clicked.connect(self.import_local)
        self.download_button = QPushButton('Download and install URL')
        self.download_button.clicked.connect(self.download)
        self.fcc_import_button = QPushButton('Import FCC structure archive…')
        self.fcc_import_button.clicked.connect(self.import_fcc_archive)
        prepare_layout.addWidget(self.fcc_import_button)
        self.bundled_structures_button = QPushButton('Install included CONUS structures')
        self.bundled_structures_button.clicked.connect(self.install_included_structures)
        prepare_layout.addWidget(self.bundled_structures_button)
        self.close_button = QPushButton('Close')
        self.close_button.clicked.connect(self.reject)
        for button in (self.import_button, self.download_button, self.close_button):
            actions.addWidget(button)
        prepare_layout.addLayout(actions)
        prepare_layout.addStretch(1)
        self.status = QLabel('No regional data pack selected. Existing maps and diagnostics remain available.')
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.batch_stop = threading.Event()
        self.batch_cancel = QPushButton('Cancel tile downloads')
        self.batch_cancel.clicked.connect(self.cancel_batch)
        self.batch_cancel.hide()
        layout.addWidget(self.batch_cancel)
        self.controls = [self.table, self.verify_button, self.remove_button, self.records_button,
                         self.kind, self.name, self.source, self.license, self.date, self.datum,
                         self.units, self.bounds, self.url, self.checksum, self.import_button,
                         self.download_button, self.search_button, self.preview_search_area, self.products, self.use_product_button, self.catalog_view,
                         self.batch_button, self.fcc_import_button, self.bundled_structures_button,
                         self.state_picker, self.move_west, self.move_east, self.move_north, self.move_south]
        self.controls.append(self.huntsville_button)
        self.controls.extend([self.coverage_bounds, self.coverage_preset, self.coverage_conus_button, self.coverage_check, self.coverage_save, self.coverage_sample, self.coverage_grid, self.coverage_verify, self.coverage_verify_cell, self.coverage_verify_map, self.coverage_table])
        from .field_area_ui import AreaProfilesPanel
        self.area_profiles = AreaProfilesPanel(self)
        coverage_layout.insertWidget(1, self.area_profiles)
        self.controls.append(self.area_profiles)
        self.kind.currentIndexChanged.connect(self.update_kind)
        self.refresh()
        self.update_kind()

    def update_kind(self):
        terrain = self.kind.currentData() == 'terrain'
        self.datum.setEnabled(terrain)
        self.units.setEnabled(terrain)
        self.search_button.setEnabled(terrain)
        self.products.setEnabled(terrain)
        self.use_product_button.setEnabled(terrain and self.products.count() > 0)
        self.batch_button.setEnabled(terrain and bool(self.catalog_result and self.catalog_result.get('plan', {}).get('products')))

    def set_busy(self, busy):
        super().set_busy(busy)
        self.coverage_cancel.setEnabled(bool(busy and self.coverage_running and self.worker and not self.worker.cancelled.is_set()))
        self.coverage_grid.setEnabled(not busy and self.coverage_sample.isChecked())
        self.coverage_save.setEnabled(not busy and self.coverage_result is not None)
        if not busy:
            self.update_kind()
            self.area_profiles.update_actions()

    def area_settings(self):
        from .regional_packs import _bounds
        bounds = _bounds([float(part.strip()) for part in self.coverage_bounds.text().split(',')])
        options = dict(sample_grid=self.coverage_grid.currentData() if self.coverage_sample.isChecked() else None,
                       verify_integrity=self.coverage_verify.isChecked(),
                       verify_cell=self.coverage_verify_cell.isChecked(),
                       verify_map=self.coverage_verify_map.isChecked())
        return bounds, options

    def update_area_options_summary(self, *_args):
        labels = []
        if self.coverage_sample.isChecked():
            size = self.coverage_grid.currentData()
            labels.append('full-resolution terrain scan' if size == 'full' else f'{size} × {size} terrain sample')
        for control, name in ((self.coverage_verify, 'pack checksums'),
                              (self.coverage_verify_cell, 'cell checksum'),
                              (self.coverage_verify_map, 'map checksums')):
            if control.isChecked():
                labels.append(name)
        self.coverage_options_summary.setText(' + '.join(labels) if labels else 'Availability check')

    def load_area_profile(self, profile):
        if self.worker is not None:
            return
        snapshot = profile['snapshot']
        if snapshot is not None:
            from .area_coverage_report import report_html
            report_html(snapshot)
            previous_result = self.coverage_result
            previous_notice = self.coverage_notice.text()
            previous_details = self.coverage_details.toPlainText()
            previous_row = self.coverage_table.currentRow()
            previous_export = self.coverage_save.isEnabled()
            try:
                # Render before applying inputs so an unreadable saved check cannot
                # replace the currently loaded area's settings.
                self.show_coverage(snapshot, saved=True)
                with QSignalBlocker(self.coverage_table):
                    for row in range(self.coverage_table.rowCount()):
                        self.coverage_table.selectRow(row)
                        self.show_coverage_details()
                    self.coverage_table.selectRow(0)
                    self.show_coverage_details()
            except (ValueError, KeyError, TypeError, AttributeError, IndexError, OverflowError):
                if previous_result is None:
                    self.coverage_result = None
                    self.coverage_table.setRowCount(0)
                else:
                    self.show_coverage(previous_result)
                    if previous_row >= 0:
                        self.coverage_table.selectRow(previous_row)
                    else:
                        self.coverage_table.clearSelection()
                        self.coverage_table.setCurrentCell(-1, -1)
                self.coverage_notice.setText(previous_notice)
                self.coverage_details.setPlainText(previous_details)
                self.coverage_save.setEnabled(previous_export)
                raise
        else:
            self.invalidate_coverage()
        options = profile['options']
        with (QSignalBlocker(self.coverage_bounds), QSignalBlocker(self.coverage_sample),
              QSignalBlocker(self.coverage_grid), QSignalBlocker(self.coverage_verify),
              QSignalBlocker(self.coverage_verify_cell), QSignalBlocker(self.coverage_verify_map)):
            self.coverage_bounds.setText(', '.join(str(value) for value in profile['bounds']))
            self.coverage_sample.setChecked(options['sample_grid'] is not None)
            self.coverage_grid.setCurrentIndex(self.coverage_grid.findData(options['sample_grid'] or 11))
            for control, key in ((self.coverage_verify, 'verify_integrity'),
                                 (self.coverage_verify_cell, 'verify_cell'),
                                 (self.coverage_verify_map, 'verify_map')):
                control.setChecked(options[key])
        self.bounds.setText(self.coverage_bounds.text())
        self.coverage_grid.setEnabled(self.coverage_sample.isChecked())
        self.update_area_options_summary()
        self.workspace_tabs.setCurrentWidget(self.coverage_page)
        if snapshot is None:
            self.coverage_notice.setText('Saved area settings loaded. Check local data for an availability snapshot.')
        self.status.setText('Saved area loaded. Check local data to refresh its availability snapshot.')

    def metadata(self):
        value = dict(name=self.name.text().strip(), source=self.source.text().strip(),
                     license=self.license.text().strip(), source_date=self.date.text().strip())
        if self.kind.currentData() == 'terrain':
            value.update(vertical_datum=self.datum.text().strip(), units=self.units.currentText())
        else:
            try:
                value['bounds_wgs84'] = self._entered_bounds()
            except ValueError as exc:
                raise ValueError('Enter structure bounds as west, south, east, north.') from exc
        return value

    def _entered_bounds(self):
        return [float(piece.strip()) for piece in self.bounds.text().split(',')]

    @Slot()
    def use_huntsville_area(self):
        self.bounds.setText('-87.2, 34.3, -86.2, 35.2')
        self.status.setText('Huntsville, AL and surrounding area selected as a search area. Installed product coverage must be checked separately.')

    @Slot()
    def use_state_area(self, *_args):
        state = self.state_picker.currentText()
        if state not in STATE_CENTERS:return
        self.bounds.setText(', '.join(f'{value:g}' for value in starter_bounds(state)))
        self.status.setText(f'{state} starter search area selected. This small window is not the state boundary or state-wide coverage; edit or move it to the survey area.')

    def shift_search_area(self, east, north):
        try:
            from .regional_packs import _bounds
            old = _bounds(self._entered_bounds())
            dx, dy = (old[2]-old[0])*east, (old[3]-old[1])*north
            moved = _bounds([old[0]+dx, old[1]+dy, old[2]+dx, old[3]+dy])
        except ValueError as exc:
            self.status.setText('Cannot move this search area: '+str(exc));return
        self.bounds.setText(', '.join(f'{value:g}' for value in moved))
        self.status.setText('Search window moved. Find USGS terrain again for the new area.')

    @Slot()
    def invalidate_catalog(self, *_args):
        if self.catalog_result is None:return
        self.catalog_result = None
        self.products.clear()
        self.catalog_summary.setText('Search the changed area to review current suggested tiles.')
        self.use_product_button.setEnabled(False)
        self.batch_button.setEnabled(False)

    @Slot()
    def check_search_area(self):
        if self.worker is not None:
            return
        from .regional_packs import _bounds
        try:
            _bounds(self._entered_bounds())
        except ValueError as exc:
            self.status.setText(f'Enter valid search bounds before checking offline coverage: {exc}')
            self.bounds.setFocus()
            return
        self.coverage_bounds.setText(self.bounds.text())
        self.workspace_tabs.setCurrentWidget(self.coverage_page)
        self.check_coverage()

    @Slot()
    def coverage_huntsville(self):
        self.coverage_bounds.setText('-87.2, 34.3, -86.2, 35.2')

    @Slot()
    def coverage_conus(self):
        self.coverage_bounds.setText(', '.join(f'{value:g}' for value in CONUS_BOUNDS))
        self.status.setText('CONUS bounding rectangle selected. Bounding boxes are not proof of actual data coverage.')

    def invalidate_coverage(self, *_args):
        if self.coverage_result is None:
            return
        self.coverage_result = None
        self.coverage_save.setEnabled(False)
        self.coverage_table.setRowCount(0)
        self.coverage_details.setPlainText('Area, sampling, or verification options changed. Check local data again before saving a report.')
        self.coverage_notice.setText('Area or check options changed. Check local data again.')
        self.status.setText('Area preview needs to be checked again.')

    @Slot()
    def check_coverage(self):
        if self.worker is not None:return
        try:
            from .regional_packs import _bounds
            bounds = _bounds([float(part.strip()) for part in self.coverage_bounds.text().split(',')])
        except ValueError as exc:
            self.status.setText('Enter valid area bounds: '+str(exc));return
        catalog = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))/'map-catalog.json'
        self.coverage_result = None
        self.coverage_save.setEnabled(False)
        self.coverage_table.setRowCount(0)
        self.coverage_details.setPlainText('Checking the selected area…')
        self.coverage_notice.setText('Checking local data…')
        self.status.setText('Checking local extents and cell records…')
        grid=self.coverage_grid.currentData() if self.coverage_sample.isChecked() else None
        self.coverage_running=True
        options = {'verify_integrity': self.coverage_verify.isChecked()}
        if self.coverage_verify_cell.isChecked():
            options['verify_cell'] = True
        if self.coverage_verify_map.isChecked():
            options['verify_map'] = True
        self.start_job(partial(_coverage_job, self.store.root.parent, catalog, bounds, grid, **options))

    @Slot()
    def cancel_coverage(self):
        if not self.coverage_running or self.worker is None:return
        self.worker.cancelled.set()
        self.coverage_cancel.setEnabled(False)
        self.status.setText('Cancelling area check; waiting for the current operation to stop…')

    @Slot()
    def save_coverage_report(self):
        if self.coverage_result is None:
            return
        target,_=QFileDialog.getSaveFileName(self,'Save area readiness preview','area-readiness.html','HTML report (*.html)')
        if not target:
            return
        try:
            from .area_coverage_report import report_html
            Path(target).write_text(report_html(self.coverage_result),encoding='utf-8')
            self.status.setText('Area readiness preview saved. It reflects the checked area at the time of the preview.')
        except (OSError,ValueError,KeyError) as exc:
            self.status.setText('Could not save preview: '+str(exc))

    @Slot()
    def show_coverage_details(self):
        index = self.coverage_table.currentRow()
        if self.coverage_result is None or not 0 <= index < self.coverage_table.rowCount():
            return
        if index == 4:
            value=self.coverage_result.get('integrity') or {}
            lines=['SHA-256 verifies file integrity at the time checked; it is not coverage, accuracy, or terrain-gap verification. Files may change afterwards; any terrain sample is a separate check.',
                   'Checked (UTC): '+str(value.get('checked_utc') or 'Unknown')]
            for row in value.get('packs',[]):
                lines.append(f"{row.get('name','Unknown')} · {row.get('kind','Unknown')} · {row.get('status','Unknown')} · {row.get('detail','')}")
                lines.append(f"Source: {row.get('source','Unknown')} · date: {row.get('source_date','Unknown')} · terms: {row.get('license','Unknown')}")
                lines.append(f"Pack ID: {row.get('pack_id','Unknown')} · SHA-256: {row.get('sha256','Unknown')} · bounds: {row.get('bounds_wgs84','Unknown')} · {row.get('coverage_note','')}")
            lines.extend(str(warning) for warning in value.get('warnings',[]))
            self.coverage_details.setPlainText('\n'.join(lines));return
        key = ('map', 'terrain', 'cell', 'structures')[index]
        row = self.coverage_result[key]
        lines = [row['note']]
        if key == 'map' and (inspection := self.coverage_result.get('map_inspection')) is not None:
            lines.append('Map headers were inspected at check time. Checksums do not establish authenticity, complete tiles, or coverage; files may change afterwards. A local-looking path may be a mapped network drive, so offline availability is not guaranteed.')
            for pack in inspection.get('entries', []):
                checksum_source=pack.get('checksum_source') or ('Checksum source not inspected' if pack.get('checksum_status')=='not_checked' else 'No checksum source available')
                lines.append(f"{pack.get('name','Unknown')} · header: {pack.get('header_status','checked')} · checksum: {pack.get('checksum_status','not checked')} · {checksum_source}")
            for pack in inspection.get('rejected', []):
                lines.append(f"{pack.get('name','Unknown')} · {pack.get('status','unavailable')} · {pack.get('detail','')}")
            lines.extend(str(warning) for warning in inspection.get('warnings', []))
        if key == 'cell':
            check = self.coverage_result.get('cell_integrity')
            if check is None:
                lines.append('Cell database integrity: not checked. Reference counts are unverified.')
            else:
                lines.append(f"Cell database integrity: {check.get('status', 'unknown')} · checked (UTC): {check.get('checked_utc') or 'Unknown'}")
                lines.append('Checked dataset ID: '+str(check.get('dataset_id') or 'Unavailable'))
                lines.append(str(check.get('detail') or ''))
                lines.append('The database check is a point-in-time result; files may change afterwards. Count query and checksum are separate operations.')
                lines.append('Count query: ' + ('same stable active database' if check.get('counts_status') == 'stable' else 'unverified'))
                if check.get('counts_status') != 'stable':
                    lines.append('This verification is not applicable to the preview counts.')
                lines.append(f"Derived database SHA-256: expected {check.get('expected_sha256') or 'Unavailable'} · actual {check.get('actual_sha256') or 'Unavailable'}")
            if row.get('source'):
                lines.append(f"Source: {row['source']} · date: {row.get('date','Unknown')} · {row.get('attribution','')}")
                lines.append('Queried dataset ID: '+str(row.get('dataset_id') or 'Unavailable'))
                lines.append('Source file SHA-256: '+str(row.get('sha256') or 'Unavailable'))
                records = ('withheld / unavailable' if row.get('count') is None else
                           ', '.join(f"{v['radio']} {v['mcc']}/{v['mnc']}: {v['count']:,}" for v in row['groups']) or 'None in area')
                lines.append('Records: '+records)
        else:
            for pack in row.get('packs', [])[:8]:
                detail=f"{pack.get('name','Unnamed')} · source date: {pack.get('source_date') or 'Unknown'}"
                if key == 'map':
                    detail+=f" · zoom {pack.get('minzoom','?')}–{pack.get('maxzoom','?')} · {pack.get('attribution','Attribution unavailable')}"
                else:
                    detail+=f" · source: {pack.get('source','Unknown')}"
                lines.append(detail)
            if len(row.get('packs', [])) > 8:
                lines.append(f"{len(row['packs'])-8} more packs overlap.")
            if key == 'terrain' and row.get('gaps'):
                lines.append('Example uncovered bounds: '+str(row['gaps'][:3]))
            if key == 'terrain' and (sample := row.get('sample')):
                lines.append(sample['note'])
                if sample['status'] == 'sampled':
                    lines.append(f"Grid: {sample['grid_size']} × {sample['grid_size']} · valid: {sample['valid']} · missing: {sample['missing']} (outside: {sample['outside']}; no-data: {sample['nodata']}).")
                    lines.append(f"Declared datum: {', '.join(sample['datums'])} · units: {', '.join(sample['units'])} · " + ('consistent declarations' if sample['compatible'] else 'mixed declarations; do not combine for a path assessment'))
                    if sample['examples']:lines.append('Example missing coordinates (longitude, latitude): '+str(sample['examples'][:3]))
                elif sample['status'] == 'scanned':
                    lines.append(f"Pixels read: {sample['pixels']:,} · valid: {sample['valid']:,} · no-data: {sample['nodata']:,} "
                                 f"(filled by overlap: {sample['filled_by_overlap']:,}; not cross-checked: {sample['unchecked']:,}) · packs: {sample['pack_count']}.")
                    lines.append(f"Declared datum: {', '.join(sample['datums'])} · units: {', '.join(sample['units'])} · " + ('consistent declarations' if sample['compatible'] else 'mixed declarations; do not combine for a path assessment'))
                    if sample['examples']:lines.append('Example no-data coordinates (longitude, latitude): '+str(sample['examples'][:3]))
                elif sample['status'] != 'skipped_integrity':
                    lines.append('No overlapping available terrain packs were checked.')
        self.coverage_details.setPlainText('\n'.join(lines))

    @Slot()
    def search_usgs(self):
        if self.kind.currentData() != 'terrain':
            return
        try:
            bounds = self._entered_bounds()
        except ValueError:
            self.status.setText('Enter search bounds as west, south, east, north in WGS84 degrees.')
            return
        self.start_job(partial(_search_usgs_job, bounds))

    @Slot()
    def use_product(self):
        item = self.products.currentData()
        if not isinstance(item, dict):
            return
        self.kind.setCurrentIndex(self.kind.findData('terrain'))
        self.name.setText(item['title'])
        self.source.setText(item['source'])
        self.license.setText(item['license'])
        self.date.setText(item['source_date'])
        self.url.setText(item['url'])
        self.checksum.clear()
        self.datum.clear()
        self.units.setCurrentIndex(0)
        prefix = 'A pack from this source is present (size check only; verify its checksum). ' if self.product_installed(item) else ''
        self.status.setText(prefix+'USGS product selected. Confirm its vertical datum and elevation units from the product metadata before downloading. Product date is not the download date.')

    @Slot()
    def review_suggested_tiles(self):
        products = (self.catalog_result or {}).get('plan', {}).get('products', [])
        if not products:
            return
        installed = {origin for row in self.store.list_packs()
                     if row.get('status') == 'available' and row.get('kind') == 'terrain'
                     for origin in (row.get('download_origin'), row.get('download_requested_origin')) if origin}
        review = TerrainBatchReview(self, products, installed)
        if review.exec() != QDialog.DialogCode.Accepted:
            return
        self.batch_stop.clear()
        self.batch_cancel.show()
        self.batch_cancel.setEnabled(True)
        self.status.setText('Preparing selected terrain downloads…')
        self.start_job(partial(_batch_job, self.store.root, review.selected_products(),
                               review.datum.text().strip(), review.units.currentText(), self.batch_stop))

    @Slot()
    def cancel_batch(self):
        self.batch_stop.set()
        self.batch_cancel.setEnabled(False)
        self.status.setText('Cancelling the current tile; completed tiles remain installed…')

    @Slot()
    def import_fcc_archive(self):
        from .fcc_asr_ui import FccAsrImportDialog
        FccAsrImportDialog(self, self.store.root).exec()
        self.invalidate_coverage()
        self.refresh()

    @Slot()
    def install_included_structures(self):
        self.status.setText('Preparing included FCC structure references…')
        self.start_job(partial(_bundled_structures_job, self.config))

    def product_installed(self, item):
        from .regional_pack_download import sanitized_source_url
        try:
            origin = sanitized_source_url(item['url'])
        except (ValueError, KeyError):
            return False
        return any(row.get('status') == 'available' and row.get('kind') == 'terrain' and
                   origin in (row.get('download_origin'), row.get('download_requested_origin'))
                   for row in self.store.list_packs())

    @Slot()
    def show_catalog_products(self):
        catalog = self.catalog_result
        if not catalog:
            return
        plan = catalog.get('plan')
        items = plan['products'] if plan and self.catalog_view.currentData() == 'suggested' else catalog['products']
        self.products.clear()
        for item in items:
            text = f"{item['title']} · {item['bytes'] / 1024 / 1024:.0f} MiB · {item['source_date']}"
            if self.product_installed(item):
                text += ' · Installed (size check only)'
            self.products.addItem(text, item)
            self.products.setItemData(self.products.count()-1, f"Reported bounds: {item['reported_bounds_wgs84']}", Qt.ItemDataRole.ToolTipRole)
        self.update_kind()

    def refresh(self, selected_id=None):
        self.rows = self.store.list_packs()
        self.table.setRowCount(len(self.rows))
        for i, row in enumerate(self.rows):
            bounds = row.get('bounds_wgs84')
            values = [row.get('kind', 'Unknown'), row.get('name', 'Unnamed'),
                      ', '.join(f'{v:.4f}' for v in bounds) if bounds else 'Unknown',
                      f"{row.get('source', 'Unknown')} · {row.get('source_date', 'Unknown')}",
                      f"{row.get('bytes', 0) / 1024 / 1024:.1f} MiB", row['status']]
            for column, value in enumerate(values):
                self.table.setItem(i, column, QTableWidgetItem(value))
            if selected_id and row['pack_id'] == selected_id:
                self.table.selectRow(i)
        if not selected_id and self.rows:
            self.table.selectRow(0)
        self.select_pack()

    def selected(self):
        index = self.table.currentRow()
        return self.rows[index] if 0 <= index < len(self.rows) else None

    def select_pack(self):
        row = self.selected()
        self.structures_table.hide()
        if not row:
            self.details.setText('Select a pack for its full provenance and checksum.')
            self.verify_button.setEnabled(False)
            self.remove_button.setEnabled(False)
            self.records_button.setEnabled(False)
            return
        if row.get('kind') == 'unknown':
            self.details.setText('Manifest unavailable. This folder is not usable as a regional pack.')
        else:
            self.details.setText('\n'.join((
                f"{row['name']} · {row['kind']} · {row['status']}",
                f"Source: {row['source']} · source date: {row['source_date']} · terms: {row['license']}",
                f"WGS84 bounds: {row['bounds_wgs84']} · {row['coverage_note']}",
                f"SHA-256: {row['sha256']} · installed: {row['imported_utc']}",
                f"Download origin: {row.get('download_origin', 'Local import')} · {row.get('download_integrity', 'computed SHA-256')}",
                'No serving-cell or carrier identity is inferred from a physical structure.'
                if row['kind'] == 'structures' else
                f"CRS: {row['crs']} · vertical datum: {row['vertical_datum']} · units: {row['units']}")))
        self.verify_button.setEnabled(row.get('kind') in ('terrain', 'structures'))
        self.remove_button.setEnabled(row.get('kind') in ('terrain', 'structures'))
        self.records_button.setEnabled(row.get('kind') == 'structures' and row['status'] == 'available')

    @Slot()
    def import_local(self):
        kind = self.kind.currentData()
        try:
            metadata = self.metadata()
        except ValueError as exc:
            self.status.setText(str(exc))
            return
        chosen, _ = QFileDialog.getOpenFileName(self, 'Import regional data pack', '',
                                               'GeoTIFF (*.tif *.tiff)' if kind == 'terrain' else 'GeoJSON (*.geojson *.json)')
        if chosen:
            self.start_job(partial(_install_job, self.store.root, kind, chosen, metadata))

    @Slot()
    def download(self):
        try:
            metadata = self.metadata()
        except ValueError as exc:
            self.status.setText(str(exc))
            return
        if not self.url.text().strip():
            self.status.setText('Enter an explicit HTTPS pack URL.')
            return
        self.start_job(partial(_download_job, self.store.root, self.kind.currentData(),
                               self.url.text().strip(), metadata, self.checksum.text().strip()))

    @Slot()
    def verify_selected(self):
        if row := self.selected():
            self.start_job(partial(_verify_job, self.store.root, row['pack_id']))

    @Slot()
    def remove_selected(self):
        row = self.selected()
        if not row:
            return
        if QMessageBox.question(self, 'Remove regional pack',
                                f"Delete installed {row['name']} pack data? Existing survey evidence is unchanged.") != QMessageBox.StandardButton.Yes:
            return
        try:
            self.store.remove(row['pack_id'])
            self.invalidate_coverage()
            self.refresh()
            self.status.setText('Installed pack removed. Existing reports and original source files are unchanged.')
        except (OSError, ValueError) as exc:
            self.status.setText(str(exc))

    @Slot()
    def show_structure_records(self):
        row = self.selected()
        if not row or row.get('kind') != 'structures':
            return
        try:
            records = self.store.query_structures(row['pack_id'], row['bounds_wgs84'], limit=200)
        except (OSError, ValueError) as exc:
            self.status.setText(str(exc))
            return
        self.structures_table.setRowCount(len(records))
        for i, record in enumerate(records):
            fields = [record['structure_id'], f"{record['lon']:.6f}", f"{record['lat']:.6f}",
                      f"{record.get('owner') or 'Owner unknown'} · {record.get('height_agl_m', 'height unknown')} m AGL"]
            for j, value in enumerate(fields):
                self.structures_table.setItem(i, j, QTableWidgetItem(value))
        self.structures_table.show()
        self.status.setText(f'Showing {len(records)} structure references (up to 200). No serving-cell association is implied.')

    def show_coverage(self, coverage, *, saved=False):
        self.coverage_result = coverage
        self.coverage_save.setEnabled(self.worker is None)
        self.coverage_notice.setText(
            ('Saved check' if saved else 'Checked') + ' (UTC) ' + str(coverage.get('checked_utc', 'unrecorded')) +
            '. Recheck after changing local data.')
        self.coverage_table.setRowCount(5 if 'integrity' in coverage else 4)
        for index, (key, title) in enumerate((('map','Map'),('terrain','Terrain'),('cell','Cell references'),('structures','Structures'))):
            item = coverage[key]
            summary = item['status']
            if key == 'map' and coverage.get('map_inspection') and not coverage['map_inspection'].get('complete'):
                summary += ' · inspection incomplete'
            if key == 'cell' and item.get('count') is not None:
                summary += f" · {item['count']:,} records"
                if 'cell_integrity' not in coverage:
                    summary += ' · integrity not checked'
            if key == 'terrain' and item.get('gap_count'):
                summary += f" · {item['gap_count']} extent gaps"
            if key == 'terrain' and (sample := item.get('sample')) and sample['status'] == 'sampled':
                summary += f" · {sample['missing']}/{sample['total']} sampled missing"
            if key == 'terrain' and (sample := item.get('sample')) and sample['status'] == 'scanned':
                summary += f" · {sample['nodata']:,} no-data of {sample['pixels']:,} pixels"
            self.coverage_table.setItem(index, 0, QTableWidgetItem(title))
            self.coverage_table.setItem(index, 1, QTableWidgetItem(summary))
        if 'integrity' in coverage:
            integrity = coverage['integrity']
            packs = integrity.get('packs', [])
            verified = sum(row.get('status') == 'verified' for row in packs)
            summary = f"{verified}/{len(packs)} checked packs verified" if packs else 'No intersecting packs checked'
            if not integrity.get('complete'):
                summary += ' · check incomplete'
            self.coverage_table.setItem(4, 0, QTableWidgetItem('Pack integrity'))
            self.coverage_table.setItem(4, 1, QTableWidgetItem(summary))
        self.coverage_table.selectRow(0)
        self.show_coverage_details()

    @Slot(object)
    def job_ready(self, result):
        if self.closing:
            return
        if 'bundled_structures' in result:
            summary = result['bundled_structures']
            self.invalidate_coverage();self.refresh()
            if summary is None:
                self.status.setText('This build does not include a CONUS structure pack. Import an FCC archive to prepare reference data.')
            else:
                self.status.setText(f"Included structures: {summary['installed']} packs installed, {summary['skipped']} already present; {summary['records']:,} reference records. Bounding boxes do not prove completeness or serving-cell identity.")
        elif 'batch' in result:
            rows = result['batch']
            self.invalidate_coverage()
            self.refresh()
            if self.catalog_result:
                self.job_ready({'catalog': self.catalog_result})
            counts = {status: sum(row['status'] == status for row in rows)
                      for status in ('installed', 'skipped', 'failed', 'cancelled', 'not attempted')}
            message = 'Terrain batch: ' + ' · '.join(f'{count} {name}' for name, count in counts.items() if count)
            error = next((row.get('error') for row in rows if row['status'] == 'failed'), None)
            self.status.setText(message + (f'. {error}' if error else '') + '. Completed tiles remain installed.')
        elif coverage := result.get('coverage'):
            if self.worker is not None and self.worker.cancelled.is_set():return
            self.show_coverage(coverage)
            self.status.setText(f"Area {coverage['bounds']} checked. Extents and reference records do not guarantee field coverage.")
        elif row := result.get('installed'):
            self.invalidate_coverage()
            self.refresh(row['pack_id'])
            self.status.setText(f"Installed {row['name']} · {row['bytes'] / 1024 / 1024:.1f} MiB · SHA-256 {row['sha256']}.")
        elif catalog := result.get('catalog'):
            self.catalog_result = catalog
            plan = catalog.get('plan')
            if plan:
                installed = [p for p in plan['products'] if self.product_installed(p)]
                remaining = plan['bytes'] - sum(p['bytes'] for p in installed)
                self.catalog_summary.setText(f"{len(plan['products'])} suggested · {len(installed)} installed (size check only) · {remaining/1024/1024:.0f} MiB remaining if installed checksums match · {plan['gap_count']} extent gaps · {plan['duplicate_count']} older duplicate extents. Reported bounds only; no-data and datum remain unverified." + (' Catalog results are truncated.' if catalog.get('truncated') else ''))
            self.show_catalog_products()
            self.status.setText(f"USGS returned {catalog['total']} products. Select a suggested tile or view all results, then confirm datum and units. Historical products may appear.")
        elif 'verified' in result:
            self.status.setText('Pack SHA-256 matches its recorded bytes.' if result['verified'] else
                                'Pack SHA-256 does not match; do not use it for assessment.')

    @Slot(object)
    def job_progress(self, value):
        if not isinstance(value, dict):
            self.status.setText(str(value));return
        if all(key in value for key in ('completed','total','installed','skipped')):
            self.status.setText(f"Included structures: {value['completed']} / {value['total']} packs checked · "
                                f"{value['installed']} installed · {value['skipped']} already present.")
        elif value.get('event'):
            label = f"Tile {value['index']}/{value['total']} · {value['title']}"
            if value['event'] == 'progress':
                if value.get('phase') == 'verify':
                    label += ' · Verifying installed checksum'
                else:
                    phase = {'download': 'Downloading', 'check': 'Checking raster data ·'}.get(value.get('phase'), 'Installing')
                    label += f" · {phase} {value.get('bytes', 0) / 1024 / 1024:.1f} MiB"
            elif value['event'] == 'result':
                label += f" · {value['status']}"
            self.status.setText(label)
        else:
            phase = 'Checking raster data ·' if value.get('phase') == 'check' else value.get('phase', 'Transferred').capitalize()
            self.status.setText(f"{phase} {value.get('bytes', 0) / 1024 / 1024:.1f} MiB…")

    @Slot()
    def job_finished(self):
        cancelled = bool(self.coverage_running and self.worker and self.worker.cancelled.is_set())
        self.coverage_running = False
        self.batch_cancel.hide()
        super().job_finished()
        if cancelled and not self.closing:
            self.status.setText('Area check cancelled. Inputs remain available to retry.')
