"""Offline keyboard navigation to existing workspaces, tools and references."""
from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QDialog, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout, QLabel

from .tool_registry import search_registry

# Connection sections keep their "… connection settings" titles in search results.
CONNECTION_SECTIONS = ('Network', 'Cellular', 'Starlink', 'Spectrum receivers', 'GPS', 'Instruments')


CONFIGURATION_KEYWORDS = {
    'Network': 'targets iperf iperf3 throughput server ping dns',
    'Cellular': 'serial modem port baud adapter',
    'Starlink': 'dish endpoint satellite grpcurl',
    'GPS': 'gps gnss nmea gpsd location position usb serial u-blox',
    'Spectrum receivers': ('hackrf sdr device serial executable sweep path receiver soapy soapysdr soapy_power uhd usrp '
                           'b200 b210 ettus limesdr bladerf airspy sdrplay rtl-sdr rtl_sdr rtl_power rtl_test spectrum'),
    'RF receiver': 'hackrf sdr discover receivers sweep preset capture gain bin width',
    'Readiness': 'diagnostic prerequisites doctor serial ports drivers self-test',
    'Offline data': 'regional terrain structure tower packs',
    'Instruments': 'instruments radar mmwave serial jsonl json lines device reader capture sensor',
    'Wireless survey': 'wireless survey band profiles survey length busy threshold bluetooth ble listening time',
    'Hardware catalog': ('hardware catalog roadmap supported devices planned qualified kraken krakensdr ekahau sidekick '
                         'ibwave netally aircheck etherscope signal hound tinysa rf explorer scpi analyzer f9p router'),
}

# Investigate result sections, with extra words people search for.
RESULT_KEYWORDS = {
    'Summary': 'assessment overview health', 'Hypotheses': 'heuristic score causes explanation',
    'Findings': 'issues problems', 'Next tests': 'follow-up next steps',
    'Metrics': 'measurements values units sources', 'Collection': 'collectors coverage status partial',
    'Collection notes': 'notes log', 'Nearby Wi-Fi': 'wifi wlan access points ssid channels',
    'Path trace': 'traceroute hops route latency', 'Spectrum': 'sweep sdr waterfall trace markers',
    'SDR report': 'receiver sweep report', 'Cellular': 'modem rsrp rsrq sinr serving cell',
    'Location': 'gps position fix', 'Band activity': 'band survey occupancy busy wireless',
    'Nearby Bluetooth': 'ble bluetooth devices passive scan', 'Radar and instruments': 'radar instruments capture',
}


class CommandPalette(QDialog):
    """Search only actions that are available locally; opening does not collect data."""

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        sections = window.configuration_tabs
        self.sections = {sections.tabText(i): sections.widget(i) for i in range(sections.count())}
        self.setWindowTitle('Search Veilbreaker')
        self.resize(640, 480)
        layout = QVBoxLayout(self)
        heading = QLabel('Search workspaces, configuration, tools and references')
        heading.setWordWrap(True)
        layout.addWidget(heading)
        self.search = QLineEdit()
        self.search.setAccessibleName(heading.text())
        self.search.setPlaceholderText('Try evidence, iperf, terrain packs, n77 or Fresnel')
        self.search.setClearButtonEnabled(True)
        self.search.installEventFilter(self)
        layout.addWidget(self.search)
        self.results = QListWidget()
        self.results.setAccessibleName('Search results')
        layout.addWidget(self.results, 1)
        self.notice = QLabel()
        self.notice.setObjectName('muted')
        self.notice.setWordWrap(True)
        layout.addWidget(self.notice)
        self.search.textChanged.connect(self.refresh)
        self.search.returnPressed.connect(self.activate_current)
        self.results.itemActivated.connect(lambda *_: self.activate_current())
        self.refresh()

    def eventFilter(self, obj, event):
        if obj is self.search and event.type() == QEvent.Type.KeyPress and event.key() == Qt.Key.Key_Down and self.results.count():
            self.results.setFocus()
            return True
        return super().eventFilter(obj, event)

    def refresh(self, *_):
        query = self.search.text().strip()
        tokens = tuple(query.casefold().split())
        self.results.clear()
        for index in range(self.window.nav.count()):
            title = self.window.nav.item(index).text()
            if all(token in title.casefold() for token in tokens):
                item = QListWidgetItem(f'{title}  ·  Workspace')
                item.setIcon(self.window.nav.item(index).icon())
                item.setData(Qt.ItemDataRole.UserRole, ('workspace', title))
                self.results.addItem(item)
        for name, keywords in CONFIGURATION_KEYWORDS.items():
            if name not in self.sections:
                continue
            is_connection = name in CONNECTION_SECTIONS
            title = f'{name} connection settings' if is_connection else name
            terms = f'{title} configuration {keywords}'.casefold()
            if all(token in terms for token in tokens):
                item = QListWidgetItem(f'{title}  ·  Configuration')
                item.setData(Qt.ItemDataRole.UserRole, ('configuration', name))
                self.results.addItem(item)
        results = self.window.tabs
        for index in range(results.count()):
            name = results.tabText(index)
            terms = f'{name} investigate result {RESULT_KEYWORDS.get(name, "")}'.casefold()
            if tokens and all(token in terms for token in tokens):
                item = QListWidgetItem(f'{name}  ·  Investigate result')
                item.setData(Qt.ItemDataRole.UserRole, ('result', name))
                self.results.addItem(item)
        matches = search_registry(self.window.toolbox_page.records, query)
        if tokens:
            # Direct names and keywords rank above mentions buried in a reference article.
            matches = sorted(matches, key=lambda record: (
                record.title.casefold() != query.casefold(),
                not all(token in record.title.casefold() for token in tokens),
                query.casefold() not in (keyword.casefold() for keyword in record.keywords),
            ))
        for record in matches[:60]:
            item = QListWidgetItem(f'{record.title}  ·  {record.category} {record.kind}')
            item.setToolTip(record.description)
            item.setData(Qt.ItemDataRole.UserRole, ('tool', record.record_id))
            self.results.addItem(item)
        if self.results.count():
            self.results.setCurrentRow(0)
            self.notice.setText('Enter opens the selected result. Use the down arrow to browse.' +
                                (' Refine your search to see more results.' if len(matches) > 60 else ''))
        else:
            self.notice.setText('No matching results.')

    def activate_current(self):
        item = self.results.currentItem()
        if item is None:
            return
        kind, target = item.data(Qt.ItemDataRole.UserRole)
        self.accept()
        if kind == 'workspace':
            self.window.show_workspace(target)
        elif kind == 'configuration':
            self.window.show_configuration(target)
            self.window.pages.currentWidget().verticalScrollBar().setValue(0)
        elif kind == 'result':
            self.window.show_workspace('Investigate')
            self.window.show_result(target)
        elif kind == 'tool':
            self.window.show_workspace("Tools")
            self.window.toolbox_page.open_record_tab(target)
