"""Offline map window with native evidence fallback."""
import json
from pathlib import Path
from PySide6.QtCore import QObject,Signal,Slot,Qt,QUrl,QSettings,QTimer
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QCheckBox,QComboBox,QSplitter,QTableWidget,QTableWidgetItem,QHeaderView,QFileDialog,QMessageBox,QWidget)
from .map_data import map_bounds
from .map_server import MapServer
from .survey_metrics import (METRICS, UNATTRIBUTED, available_metrics, clean_metrics,
    metric_scale, point_metric, provenance_label, source_options, source_matches, cell_group_options, select_cell_group)
from .display_labels import source_label
from .mobile_observation_metrics import (available_observation_metrics, observation_cell_groups,
    observation_metric_series)

MOBILE_OBSERVATION_PREFIX = 'mobile_observation:'

class MapBridge(QObject):
    refresh=Signal()
    highlight=Signal(str)
    fit=Signal()
    def __init__(self,window):super().__init__(window);self.window=window
    @Slot(str)
    def selectFeature(self,feature_id):
        if feature_id in {r['id'] for r in self.window.visible_rows}:self.window.select_feature(feature_id)
    @Slot(float,float)
    def pickCoordinate(self, longitude, latitude):
        if self.window.pick_callback is not None:
            from .survey_spatial import _number
            try:
                longitude = _number(longitude, -180, 180)
                latitude = _number(latitude, -85.05112878, 85.05112878)
            except ValueError:
                return
            self.window.pick_callback(longitude, latitude)
    @Slot()
    def ready(self):
        self.window.ready=True;self.window.renderer_status.setText('Offline map ready · receiver positions, not tower locations')
    @Slot(str)
    def failed(self,message):
        self.window.renderer_status.setText('Map unavailable: '+message[:240]+'. Evidence remains available below.')

def _data_root(config):
    if config is not None:
        return config.root
    from . import core
    try:
        return core.load_config(None).root
    except (OSError, ValueError, TypeError):
        return core.AppConfig().root


class MapWindow(QDialog):
    def __init__(self,parent,model,open_run,enable_web=True,restore_pack=True,config=None,pick_callback=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle('Veilbreaker · Survey map')
        from .widgets import FlowLayout, fit_to_screen, scroll_body
        fit_to_screen(self,1200,850)
        self.config=config;self.cell_overlay=None
        self.pick_callback=pick_callback
        self.base_model=model;self.model=model;self.open_run_callback=open_run;self.selected=None;self.ready=False;self.web=None
        self.bridge=MapBridge(self);self.settings=QSettings('Veilbreaker','Maps')
        from .map_catalog import PackCatalog, catalog_path
        self.catalog=PackCatalog(catalog_path(_data_root(config)))
        self.server=MapServer(Path(__file__).parent/'assets/maps');self.server.start()
        # Scrolls on small screens (1280x720 at 125%); on larger ones it lays out as before.
        outer=scroll_body(self,(12,12,12,12))
        title=QLabel('Survey map');title.setObjectName('title');outer.addWidget(title)
        if pick_callback:
            hint=QLabel('Placement mode: click the map to choose coordinates, then review and save in the placement editor.')
            hint.setWordWrap(True);outer.addWidget(hint)
        self.summary=QLabel();self.summary.setWordWrap(True);outer.addWidget(self.summary)
        action_row=QWidget();actions=FlowLayout(action_row)
        def action(text,callback):
            b=QPushButton(text);b.clicked.connect(callback);actions.addWidget(b);return b
        action('Fit measurements',lambda:self.bridge.fit.emit())
        action('Import offline map…',self.import_pack)
        action('Clear basemap',self.clear_pack)
        action('Export map data…',self.export)
        if config:action('Cell references / assess path…',self.cell_references)
        self.questionable=QCheckBox('Show questionable fixes');actions.addWidget(self.questionable)
        outer.addWidget(action_row)
        packs=QHBoxLayout()
        self.pack_selector=QComboBox();self.pack_selector.setAccessibleName('Saved offline maps');packs.addWidget(self.pack_selector,1)
        use_pack=QPushButton('Use selected map');use_pack.clicked.connect(self.use_saved_pack);packs.addWidget(use_pack)
        remove_pack=QPushButton('Remove registration');remove_pack.clicked.connect(self.remove_saved_pack);packs.addWidget(remove_pack)
        outer.addLayout(packs);self.refresh_catalog()
        self.run_filter=QComboBox();self.run_filter.addItem('Survey overview · walk fixes and first qualified fix per run' if any(r.get('source_kind') == 'mobile_walk' for r in model['rows']) else ('Survey overview · first qualified fix per point' if model.get('mobile_survey_preview') else 'Survey overview · first qualified fix per run'),None)
        seen=set()
        for row in model['rows']:
            if row['run_id'] not in seen:
                seen.add(row['run_id']);self.run_filter.addItem(row['label']+' · all observations',row['run_id'])
        outer.addWidget(self.run_filter)
        metric_row=QHBoxLayout()
        metric_row.addWidget(QLabel('Measured metric'))
        self.metric_selector=QComboBox();self.metric_selector.setAccessibleName('Survey measured metric')
        self.metric_selector.addItem('Location provenance',None)
        for key in available_metrics(model):
            title,unit=METRICS[key]
            self.metric_selector.addItem(f'{title} ({unit})',key)
        mobile_keys=set()
        for run_id in {row['run_id'] for row in model['rows'] if row.get('source_kind') == 'mobile_survey_capture'}:
            mobile_keys.update(available_observation_metrics(model,run_id))
        self.mobile_unfilterable = any(row.get('mobile_aligned') for row in model['rows']) and not mobile_keys
        for key in METRICS:
            if key in mobile_keys:
                title,unit=METRICS[key]
                self.metric_selector.addItem(f'Mobile observation · {title} ({unit})',MOBILE_OBSERVATION_PREFIX+key)
        metric_row.addWidget(self.metric_selector,1)
        outer.addLayout(metric_row)
        self.cell_row=QWidget();cell_layout=QHBoxLayout(self.cell_row);cell_layout.setContentsMargins(0,0,0,0)
        cell_layout.addWidget(QLabel('Reported cell group'))
        self.cell_selector=QComboBox();self.cell_selector.setAccessibleName('Filter live cellular measurements by reported cell group')
        self.cell_selector.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.cell_selector.setMinimumContentsLength(12)
        self.cell_selector.addItem('Automatic · single group only',None)
        cell_layout.addWidget(self.cell_selector,1);outer.addWidget(self.cell_row);self.cell_row.hide()
        source_row=QHBoxLayout()
        source_row.addWidget(QLabel('Metric source'))
        self.source_filter=QComboBox();self.source_filter.setAccessibleName('Filter survey metrics by recorded source')
        self.source_filter.addItem('All recorded sources',None)
        source_row.addWidget(self.source_filter,1)
        outer.addLayout(source_row)
        if model.get('mobile_survey_preview'):
            self.metric_selector.setEnabled(bool(mobile_keys)); self.source_filter.setEnabled(False)
        self.metric_legend=QLabel()
        self.metric_legend.setWordWrap(True)
        self.metric_legend.setTextFormat(Qt.TextFormat.PlainText)
        outer.addWidget(self.metric_legend)
        self.metric_ramp=QWidget()
        self.metric_ramp.setFixedHeight(8)
        self.metric_ramp.setAccessibleName('Relative measured-value color scale: blue low, amber high')
        self.metric_ramp.setStyleSheet('background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #4877ca,stop:1 #f5bf5d); border-radius: 4px;')
        outer.addWidget(self.metric_ramp)
        self.pack_status=QLabel('Basemap unavailable · Import a Protomaps .pmtiles regional map. Points work without a basemap.')
        self.pack_status.setTextFormat(Qt.TextFormat.PlainText);self.pack_status.setWordWrap(True);outer.addWidget(self.pack_status)
        self.renderer_status=QLabel('Loading offline map…');self.renderer_status.setWordWrap(True);self.renderer_status.setTextFormat(Qt.TextFormat.PlainText);outer.addWidget(self.renderer_status)
        self.splitter=QSplitter(Qt.Orientation.Vertical);self.splitter.setMinimumHeight(320);outer.addWidget(self.splitter,1)
        self.map_container=QWidget();self.map_layout=QVBoxLayout(self.map_container);self.map_layout.setContentsMargins(0,0,0,0);self.splitter.addWidget(self.map_container)
        self.table=QTableWidget(0,6);self.table.setHorizontalHeaderLabels(['Run / point','Observation','GPS quality','Accuracy (m)','Age (ms)','Selected run metric'])
        if model.get('mobile_survey_preview'): self.table.setHorizontalHeaderLabels(['Mobile point','Observation','GPS quality','Accuracy (m)','Age (ms)','Metric'])
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows);self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection);self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch);self.splitter.addWidget(self.table);self.splitter.setSizes([460,180])
        self.details=QLabel('Select a measurement to inspect its location evidence.');self.details.setWordWrap(True);self.details.setTextFormat(Qt.TextFormat.PlainText);outer.addWidget(self.details)
        point_actions=QHBoxLayout();outer.addLayout(point_actions)
        self.open_button=QPushButton('Open diagnostic');self.open_button.setEnabled(False);self.open_button.clicked.connect(self.open_diagnostic);point_actions.addWidget(self.open_button)
        self.structures_button=QPushButton('Nearby structures / assess path…');self.structures_button.setEnabled(False)
        self.structures_button.clicked.connect(self.nearby_structures);point_actions.addWidget(self.structures_button)
        if not config or pick_callback:self.structures_button.hide()
        if open_run is None: self.open_button.hide()
        self.run_filter.currentIndexChanged.connect(self.change_run);self.questionable.toggled.connect(self.update_view)
        self.metric_selector.currentIndexChanged.connect(self.change_metric)
        self.cell_selector.currentIndexChanged.connect(self.change_cell)
        self.source_filter.currentIndexChanged.connect(self.update_view)
        self.table.itemSelectionChanged.connect(self.table_selected)
        self.update_view()
        if restore_pack:
            path=self.settings.value('pack_path','')
            if path:
                try:self.load_pack(path,persist=False)
                except (OSError,ValueError) as exc:self.pack_status.setText('Basemap unavailable · '+str(exc))
            cleared = str(self.settings.value('pack_cleared', False)).lower() in ('true', '1')
            if self.server.pack is None and not cleared:
                from .deployment_data import bundled_map
                included = bundled_map()
                if included:
                    try:self.load_pack(included)
                    except (OSError,ValueError) as exc:self.pack_status.setText('Included basemap unavailable · '+str(exc))
        if enable_web:
            try:self.create_web()
            except (ImportError,RuntimeError,OSError) as exc:self.bridge.failed(str(exc))
        else:self.bridge.failed('renderer unavailable')
        if not self.web:self.map_container.hide()
        QTimer.singleShot(20000,self.check_ready)
    def check_ready(self):
        if self.web and not self.ready:self.bridge.failed('renderer did not initialize')
    def visible_features(self):
        run=self.run_filter.currentData();questionable=self.questionable.isChecked()
        key=self.metric_selector.currentData();source=self.source_filter.currentData()
        mobile=isinstance(key,str) and key.startswith(MOBILE_OBSERVATION_PREFIX)
        return [f for f in self.model['features']['features'] if (run is None or f['properties']['run_id']==run) and
                (mobile or source is None or (key in clean_metrics(self.model.get('run_metrics',{}).get(f['properties']['run_id'],{})) and
                                    source_matches(self.model,f['properties']['run_id'],key,source))) and
                (f['properties'].get('manual') or (f['properties']['quality']['qualified'] and (run is not None or f['id'] in self.model['representatives'] or f['properties'].get('source_kind') == 'mobile_walk')) or (questionable and not f['properties']['quality']['qualified']))]
    def change_metric(self):
        key=self.metric_selector.currentData()
        mobile=isinstance(key,str) and key.startswith(MOBILE_OBSERVATION_PREFIX)
        selected_cell=self.cell_selector.currentData()
        choices=(observation_cell_groups(self.base_model,self.run_filter.currentData(),key[len(MOBILE_OBSERVATION_PREFIX):])
                 if mobile else cell_group_options(self.base_model,key))
        self.cell_selector.blockSignals(True);self.cell_selector.clear()
        self.cell_selector.addItem('Select reported cell' if mobile else 'Automatic · single group only',None)
        for cell_key,label in choices:self.cell_selector.addItem(label,cell_key)
        self.cell_selector.setCurrentIndex(max(0,self.cell_selector.findData(selected_cell)))
        self.cell_selector.blockSignals(False);self.cell_row.setVisible(bool(choices) or mobile)
        self.source_filter.setEnabled(not mobile and not self.base_model.get('mobile_survey_preview'))
        self.change_cell()
    def change_cell(self):
        key=self.metric_selector.currentData()
        mobile=isinstance(key,str) and key.startswith(MOBILE_OBSERVATION_PREFIX)
        self.model=self.base_model if mobile else select_cell_group(self.base_model,self.cell_selector.currentData())
        selected=self.source_filter.currentData()
        self.source_filter.blockSignals(True)
        self.source_filter.clear()
        self.source_filter.addItem('All recorded sources',None)
        for source in source_options(self.model,key) if key and not mobile else []:
            self.source_filter.addItem('Source unrecorded' if source==UNATTRIBUTED else source_label(source),source)
        index=self.source_filter.findData(selected)
        self.source_filter.setCurrentIndex(max(0,index))
        self.source_filter.blockSignals(False)
        self.update_view()
    def update_view(self):
        features=self.visible_features();ids={f['id'] for f in features};run=self.run_filter.currentData()
        metric_key=self.metric_selector.currentData()
        mobile=isinstance(metric_key,str) and metric_key.startswith(MOBILE_OBSERVATION_PREFIX)
        source=self.source_filter.currentData()
        metric_model=dict(self.model,run_metrics={run_id:values for run_id,values in self.model.get('run_metrics',{}).items()
            if source_matches(self.model,run_id,metric_key,source)})
        series=(observation_metric_series(self.model,run,metric_key[len(MOBILE_OBSERVATION_PREFIX):],
                 self.cell_selector.currentData(),visible_ids=ids) if mobile else None)
        scale=series['scale'] if mobile else (metric_scale(metric_model,metric_key) if metric_key else None)
        self.metric_ramp.setVisible(bool(scale))
        if scale:
            single=scale['minimum']==scale['maximum']
            self.metric_ramp.setStyleSheet('background: #52b7ca; border-radius: 4px;' if single else
                'background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #4877ca,stop:1 #f5bf5d); border-radius: 4px;')
            range_text=(f"single value {scale['minimum']:g} {scale['unit']}" if single else
                        f"{scale['minimum']:g} to {scale['maximum']:g} {scale['unit']}")
            count_text=f"{scale['count']} observations" if mobile else f"{scale['count']} saved {'run' if scale['count']==1 else 'runs'}"
            suffix=('One capture and reported cell; each colored fix has a time-checked sample. No interpolation; different times or movement can affect comparison.' if mobile else 'Run metrics are not per-fix readings.')
            self.metric_legend.setText(f"{scale['label']} · {range_text} across {count_text}. Colors show relative measured values, not a quality verdict. {suffix} Purple outline = operator placement; teal = qualified location; amber = questionable location; gray fill = value unavailable.")
        elif mobile:
            self.metric_legend.setText('Select one mobile capture and a reported cell to show its eligible observations. Other captures and operator placements are not colored.')
        elif metric_key and metric_key.startswith('live_phone_') and self.model.get('auto_live_suppressed'):
            action = 'Select a reported cell group to view one run.' if self.cell_selector.count()>1 else 'No complete cell groups are selectable; review the Cellular report.'
            self.metric_legend.setText(action+' Automatic comparison is unavailable because receiver identity is not verified across runs.')
        elif metric_key and metric_key.startswith('live_phone_') and self.cell_selector.count()>1:
            self.metric_legend.setText('Select a reported cell group to view one run. Each value summarizes fresh samples from that run, not an individual position.')
        else:
            self.metric_legend.setText('Mobile survey preview · teal = qualified recorded location; amber = questionable location. Select an observation metric, capture and cell for eligible values.' if self.model.get('mobile_survey_preview') else 'Location provenance · teal = qualified recorded location; purple = operator placement; amber = questionable location. Choose a saved run metric to color positioned scans.')
            if self.mobile_unfilterable:
                self.metric_legend.setText(self.metric_legend.text() + ' Mobile readings remain in point details; coloring needs a qualified fix and complete reported cell identity and channel.')
        coordinate_ids={f['id'] for f in self.model['features']['features']}
        self.visible_rows=[r for r in self.model['rows'] if (run is None or r['run_id']==run) and (r['id'] in ids or r['id'] not in coordinate_ids)]
        self.table.blockSignals(True);self.table.clearContents();self.table.setRowCount(len(self.visible_rows))
        for i,row in enumerate(self.visible_rows):
            metric=series['points'].get(row['id']) if mobile else (point_metric(self.model,row['run_id'],metric_key,scale) if metric_key else None)
            metric_text=f"{metric['label']} {metric['value']:g} {metric['unit']}" if metric else '—'
            for j,value in enumerate([row['label'],row['observation_id'],row['quality']['label'],row.get('horizontal_accuracy_m'),row.get('fix_age_ms'),metric_text]):
                self.table.setItem(i,j,QTableWidgetItem('Not exposed' if value is None else str(value)))
        self.table.blockSignals(False);self.selected=None;self.open_button.setEnabled(False);self.structures_button.setEnabled(False)
        counts=self.model['counts'];unit='points' if self.model.get('mobile_survey_preview') else 'runs'
        self.summary.setText(f"{counts['mapped']} qualified plottable observations · {counts['questionable']} questionable fixes · {counts['unpositioned_runs']} {unit} without a qualified position" + (' · '+ ' '.join(self.model['warnings'][:3]) if self.model['warnings'] else ''))
        if counts.get('manual'):
            self.summary.setText(self.summary.text()+f" · {counts['manual']} manual placements (purple; not GPS)")
        if source is not None:
            self.summary.setText(self.summary.text()+f' · {len(features)} positioned observations shown for selected metric source')
        self.summary.setTextFormat(Qt.TextFormat.PlainText)
        if not self.model['rows']:self.details.setText('No GPS evidence. Enable phone location during capture, then open the saved diagnostic or survey here.')
        else:self.details.setText('Select a measurement. Questionable fixes are hidden until enabled.')
        pack=self.server.pack
        rendered=[]
        for feature in features:
            if not feature['properties']['renderable']:
                continue
            properties=dict(feature['properties'])
            if metric_key and (mobile or properties.get('manual') or feature['id'] in self.model['representatives']):
                metric=series['points'].get(feature['id']) if mobile else point_metric(self.model,properties['run_id'],metric_key,scale)
                if metric:
                    properties['metric_color']=metric['color']
                    properties['metric_value']=metric['value']
            rendered.append(dict(feature,properties=properties))
        self.server.set_model(dict(features=dict(type='FeatureCollection',features=rendered),metric_mode=bool(metric_key),bounds=self.cell_overlay['bounds'] if self.cell_overlay else map_bounds(features),cell_overlay=self.cell_overlay,pack={k:pack[k] for k in ('name','attribution','minzoom','maxzoom','resource')} if pack else None))
        self.bridge.refresh.emit()
    def change_run(self):
        self.cell_overlay=None
        key=self.metric_selector.currentData()
        if isinstance(key,str) and key.startswith(MOBILE_OBSERVATION_PREFIX):self.change_metric()
        else:self.update_view()
    def cell_references(self):
        from .cell_reference_ui import CellReferenceDialog
        self.reference_dialog=CellReferenceDialog(self,self.config,[r['run_id'] for r in self.model['rows'] if r.get('source_kind') not in ('mobile_survey_capture', 'mobile_walk')],self.model.get('survey_path'),self.show_cell_candidate)
        self.reference_dialog.show()
    def show_cell_candidate(self,row,candidate):
        location=row['location']
        a=[location['longitude_deg'],location['latitude_deg']];b=[candidate['lon'],candidate['lat']]
        if abs(a[1])>85.05112878 or abs(b[1])>85.05112878:
            self.details.setText('Selected path is outside the map projection. Numerical context remains available.');return
        features=[dict(geometry=dict(coordinates=c),properties=dict(renderable=True)) for c in (a,b)]
        self.cell_overlay=dict(receiver=a,candidate=b,bounds=map_bounds(features))
        self.update_view()
        self.details.setText('Selected receiver-to-reference bearing; this line does not establish LOS or a physical tower identity.')
    def nearby_structures(self):
        if not self.config or not self._structure_receiver_allowed(self.selected):return
        from .nearby_structures_ui import NearbyStructuresDialog
        callback=self.save_structure_assessment if self.model.get('survey_path') else None
        self.structure_dialog=NearbyStructuresDialog(self,self.config,dict(self.selected),self.show_structure_candidate,callback)
        self.structure_dialog.show()
    @staticmethod
    def _structure_receiver_allowed(row):
        return bool(isinstance(row,dict) and row.get('source_kind') != 'mobile_walk' and row.get('renderable') and
                    (row.get('manual') is True or row.get('quality',{}).get('qualified') is True))
    def show_structure_candidate(self,receiver,candidate):
        from .map_data import finite
        if not self._structure_receiver_allowed(receiver):return
        a=[receiver.get('longitude_deg'),receiver.get('latitude_deg')];b=[candidate.get('lon'),candidate.get('lat')]
        if not all(finite(value) for value in a+b) or any(abs(point[0])>180 or abs(point[1])>85.05112878 for point in (a,b)):
            self.details.setText('Selected path is outside the map projection. Numerical context remains available.');return
        features=[dict(geometry=dict(coordinates=c),properties=dict(renderable=True)) for c in (a,b)]
        self.cell_overlay=dict(receiver=a,candidate=b,bounds=map_bounds(features),kind='physical_structure',receiver_manual=receiver.get('manual') is True)
        self.update_view()
        source='operator placement' if receiver.get('manual') is True else 'qualified recorded receiver position'
        self.details.setText('Selected '+source+' to physical-structure reference. The dashed line is a bearing, not LOS or a verified serving relationship.')
    def save_structure_assessment(self,assessment):
        from .cell_context import append_structure_assessment
        append_structure_assessment(self.config,self.model['survey_path'],assessment)
        return 'Physical-structure assessment saved to this survey. Original evidence is unchanged.'
    def select_feature(self,feature_id):
        for i,row in enumerate(self.visible_rows):
            if row['id']==feature_id:
                self.table.blockSignals(True);self.table.selectRow(i);self.table.blockSignals(False)
                self.selected=row;self.open_button.setEnabled(self.open_run_callback is not None and row.get('source_kind') not in ('mobile_survey_capture', 'mobile_walk'))
                self.structures_button.setEnabled(bool(self.config and not self.pick_callback and self._structure_receiver_allowed(row)))
                def val(key):return str(row[key]) if row.get(key) is not None else 'Not exposed'
                metric_key=self.metric_selector.currentData()
                mobile=isinstance(metric_key,str) and metric_key.startswith(MOBILE_OBSERVATION_PREFIX)
                if mobile:
                    visible={f['id'] for f in self.visible_features()}
                    series=observation_metric_series(self.model,self.run_filter.currentData(),metric_key[len(MOBILE_OBSERVATION_PREFIX):],self.cell_selector.currentData(),visible_ids=visible)
                    metric=series['points'].get(row['id'])
                else:
                    scale=metric_scale(self.model,metric_key) if metric_key else None
                    metric=point_metric(self.model,row['run_id'],metric_key,scale) if metric_key else None
                metric_note=(f"\n{metric['label']} {metric['value']:g} {metric['unit']} · "
                             + ('time-checked observation' if mobile else ('derived live-session value' if metric_key.startswith('live_phone_') else 'saved run metric'))
                             + ('.' if mobile else ', not an individual fix reading.')
                             if metric else ('\nSelected run metric unavailable.' if metric_key else ''))
                context=self.model.get('run_context',{}).get(row['run_id'],{}).get(metric_key,{}) if metric_key else {}
                source_note='\n'+provenance_label(context) if metric_key and not mobile else ''
                mobile_note = ('\nCapture ' + row['mobile_capture_id'] + ('\nOperator observation (not measured): ' + row['operator_note'] if row.get('operator_note') else '')) if row.get('mobile_capture_id') else ''
                aligned=row.get('mobile_aligned') or {}
                values=aligned.get('metrics', {})
                contexts=aligned.get('context', {})
                observation_note=''
                if values:
                    context=next(iter(contexts.values()), {})
                    quantities=', '.join(f"{METRICS[key][0]} {value:g} {METRICS[key][1]}" for key,value in values.items() if key in METRICS)
                    identity=context.get('cell_identity') or {}
                    cell=', '.join(f'{k} {identity[k]}' for k in ('mcc','mnc','cell_id','pci','earfcn','nrarfcn') if k in identity) or 'not reported'
                    observation_note=(f"\nSame-observation cellular: {quantities} · {context.get('radio','Unknown')} · SIM {context.get('subscription','unknown')} · cell {cell}"
                        f"\nCell age {context.get('age_ms','?')} ms · fix age {context.get('fix_age_ms','?')} ms · reported difference {context.get('location_after_modem_ms','?')} ms."
                        ' Reported times are close, but movement can separate the measurements; cell identity does not locate a tower.')
                self.details.setText(f"{row['label']} · {row['observation_id']}\nLatitude {val('latitude_deg')} · Longitude {val('longitude_deg')} · Accuracy {val('horizontal_accuracy_m')} m · Age {val('fix_age_ms')} ms\n{row['quality']['label']} · {val('source')} / {val('provider')} · Fix {val('fix_utc')}" + mobile_note + observation_note + metric_note + source_note + ('\nPosition cannot be plotted in Web Mercator.' if not row['renderable'] else ''))
                self.bridge.highlight.emit(feature_id);return
    def table_selected(self):
        i=self.table.currentRow()
        if 0<=i<len(self.visible_rows):self.select_feature(self.visible_rows[i]['id'])
    def open_diagnostic(self):
        if self.selected and self.selected.get('source_kind') not in ('mobile_survey_capture', 'mobile_walk') and self.open_run_callback is not None:self.open_run_callback(self.selected['run_id'])
    def load_pack(self,path,persist=True):
        pack=self.server.set_pack(Path(path))
        self.pack_status.setText(f"{pack['name']} · {pack['size']/1024/1024:.1f} MiB · {pack['attribution']}")
        if persist:
            self.catalog.register(path);self.refresh_catalog()
            self.settings.setValue('pack_path',str(Path(path).resolve()))
            self.settings.setValue('pack_cleared',False)
        self.update_view()
    def refresh_catalog(self):
        self.pack_selector.clear()
        try:
            for row in self.catalog.entries():
                text=f"{Path(row['path']).name} · z{row.get('minzoom')}–{row.get('maxzoom')} · {row.get('size',0)/1024/1024:.0f} MiB · source {row.get('source_date') or 'date unknown'}"
                if not row['available']:text+=' · file missing — import its new location'
                self.pack_selector.addItem(text,row['path'])
                self.pack_selector.setItemData(self.pack_selector.count()-1,str(row.get('bounds'))+' · '+row['path'],Qt.ItemDataRole.ToolTipRole)
        except (OSError,ValueError,TypeError) as exc:
            self.pack_selector.addItem('Catalog unavailable: '+str(exc),None)
    def use_saved_pack(self):
        path=self.pack_selector.currentData()
        if path:
            try:self.load_pack(path)
            except (OSError,ValueError) as exc:QMessageBox.warning(self,'Cannot load map',str(exc))
    def remove_saved_pack(self):
        path=self.pack_selector.currentData()
        if path:
            try:
                self.catalog.remove(path)
                if self.settings.value('pack_path','')==path:self.clear_pack()
                self.refresh_catalog()
            except (OSError,ValueError) as exc:QMessageBox.warning(self,'Cannot update map list',str(exc))
    def clear_pack(self):
        self.server.set_pack(None);self.settings.remove('pack_path');self.settings.setValue('pack_cleared',True);self.pack_status.setText('Basemap unavailable · Coordinate-only view. Import a Protomaps regional map.');self.update_view()
    def import_pack(self):
        path,_=QFileDialog.getOpenFileName(self,'Import offline Protomaps map','','PMTiles map (*.pmtiles)')
        if path:
            try:self.load_pack(path)
            except (OSError,ValueError) as exc:QMessageBox.warning(self,'Cannot load map',str(exc))
    EXPORT_FILTERS=('GeoJSON (*.geojson)','KML for Google Earth (*.kml)','CSV for QGIS or spreadsheets (*.csv)')
    def export(self):
        from . import map_export
        path,chosen=QFileDialog.getSaveFileName(self,'Export visible map data','survey-locations.geojson',';;'.join(self.EXPORT_FILTERS))
        if not path:return
        ids=[f['id'] for f in self.visible_features()]
        suffix=Path(path).suffix.lower()
        kind='kml' if chosen.startswith('KML') or suffix=='.kml' else 'csv' if chosen.startswith('CSV') or suffix=='.csv' else 'geojson'
        if kind=='kml':
            metric=self.metric_selector.currentData()
            metric=metric if metric in map_export.METRICS else None
            text=map_export.to_kml(map_export.export_rows(self.model,ids),metric,self.model)
        elif kind=='csv':text=map_export.to_csv(map_export.export_rows(self.model,ids))
        else:text=map_export.to_geojson(self.model,ids)
        try:Path(path).write_text(text,encoding='utf-8',newline='')
        except OSError as exc:QMessageBox.warning(self,'Cannot export',str(exc))
    def create_web(self):
        from .map_web import create_view
        self.web,self.profile,self.interceptor=create_view(self,self.server.url,self.bridge)
        self.map_layout.addWidget(self.web);self.web.load(QUrl(self.server.url+'index.html'))
    def closeEvent(self,event):
        from .background_dialog import defer_background_close
        if defer_background_close(self,event):return
        if self.web:self.web.stop();self.web.setUrl(QUrl('about:blank'))
        self.server.close();super().closeEvent(event)
