"""Offline toolbox workspace: calculations, address planning and field references."""
from uuid import uuid4
from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QTextCursor
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTabWidget, QLabel, QLineEdit,
                              QPushButton, QTextBrowser, QComboBox, QApplication, QScrollArea, QTabBar,
                              QListWidget, QListWidgetItem)
from .rf_tools_ui import RFToolsDialog
from .network_tools import inspect_subnet
from . import references
from .references.links import parse_link
from .tool_registry import CATEGORIES, build_registry, search_registry
from .tool_cards import ToolCard
from .wifi_channels_ui import WifiChannelsPanel
from .cell_channel_ui import CellChannelPanel
from .cell_signal_ui import CellSignalPanel
from .tool_workspace_ui import ReferenceArticle
from .tool_handoff import fspl_to_link_budget
from .paths import data_root
from .widgets import FlowLayout


ARTICLE_ROLE = Qt.ItemDataRole.UserRole
# Link targets that open a pinned inspector or planner instead of a calculator.
_TOOL_RECORDS = {'subnet': 'inspector:subnet', 'cell_channel': 'inspector:cell_channel',
                 'signal_guide': 'inspector:signal_guide', 'wifi_channels': 'planner:wifi_channels'}


# Article links in the theme's accent colour; the default dark blue is unreadable on charcoal.
ARTICLE_STYLE = 'a { color: #72e2ed; } th { color: #dce8ed; }'


def link_text(url):
    """A QUrl as the percent-encoded text parse_link expects."""
    return bytes(url.toEncoded()).decode() if isinstance(url, QUrl) else str(url)


class ArticleList(QListWidget):
    """Grouped article list: disabled group headings, one row per article."""

    def currentText(self):
        item = self.currentItem()
        return item.text() if item is not None else ''


class ToolboxPage(QWidget):
    # (kind, name) for links that leave the Tools workspace: workspace, result or configuration.
    navigate_requested = Signal(str, str)

    # Browse plus six built-in tools; tabs opened from cards follow and can be closed.
    PINNED_TAB_COUNT = 7

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        # Same title edge and header rhythm as gui.page(). No bottom margin: the page
        # scrolls and the tab pane draws its own border, so a tall calculator still
        # fits a 900 px laptop screen.
        layout.setContentsMargins(28, 24, 28, 0)
        layout.setSpacing(16)
        heading = QLabel('Tools')
        heading.setObjectName('title')
        layout.addWidget(heading)
        caption = QLabel('Offline calculations and field references. Equipment controls are under Configuration.')
        caption.setWordWrap(True)
        layout.addWidget(caption)
        self.records = build_registry()
        config = getattr(parent, 'config', None)
        self.preset_path = (config.root if config is not None else data_root()) / 'tool-presets.json'
        filters = QHBoxLayout()
        self.global_search = QLineEdit()
        self.global_search.setPlaceholderText('Search tools and references: RSRP, Fresnel, dBm, subnet…')
        self.global_search.setAccessibleName('Search all tools and references')
        self.global_search.setClearButtonEnabled(True)
        filters.addWidget(self.global_search, 1)
        self.category_filter = QComboBox()
        self.category_filter.addItems(('All', *CATEGORIES))
        self.category_filter.setAccessibleName('Tool category')
        filters.addWidget(self.category_filter)
        self.clear_filters_button = QPushButton('Clear filters')
        self.clear_filters_button.setToolTip('Show all tools and references; open tabs are kept.')
        self.clear_filters_button.clicked.connect(self.clear_discovery_filters)
        filters.addWidget(self.clear_filters_button)
        # Search and the tabs it drives sit together.
        browser = QVBoxLayout()
        browser.setSpacing(4)
        browser.addLayout(filters)
        layout.addLayout(browser, 1)
        self.workspace_tabs = QTabWidget()
        self.workspace_tabs.setAccessibleName('Open Tools workspace tabs')
        self.workspace_tabs.setTabsClosable(True)
        # Keep labels whole; a full bar scrolls rather than cutting every label short.
        self.workspace_tabs.setElideMode(Qt.TextElideMode.ElideNone)
        self.workspace_tabs.setUsesScrollButtons(True)
        browser.addWidget(self.workspace_tabs, 1)
        self.browse = QWidget()
        browse_layout = QVBoxLayout(self.browse)
        browse_layout.setContentsMargins(0, 10, 0, 0)
        self.result_count = QLabel()
        browse_layout.addWidget(self.result_count)
        self.discovery = QScrollArea()
        self.discovery.setWidgetResizable(True)
        self.discovery.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.discovery.setMinimumHeight(170)
        self.discovery_widget = QWidget()
        self.discovery_layout = FlowLayout(self.discovery_widget)
        self.discovery.setWidget(self.discovery_widget)
        browse_layout.addWidget(self.discovery, 1)
        self.empty_state = QLabel('No matching tools or references. Try a broader term or choose All categories.')
        self.empty_state.setWordWrap(True)
        browse_layout.addWidget(self.empty_state)
        self.result_cards = []
        self.workspace_tabs.addTab(self.browse, 'Browse')
        self.opened_tabs = {}
        self.calculators = RFToolsDialog(self, embedded=True, preset_path=self.preset_path)
        self.calculators.handoff_requested.connect(self.open_link_budget_from_fspl)
        self.calculators.link_requested.connect(self.open_link)
        self.workspace_tabs.addTab(self.calculators, 'Calculators')
        network = QWidget()
        self.network_panel = network
        form = QVBoxLayout(network)
        title = QLabel('IPv4 / IPv6 subnet inspector')
        title.setObjectName('section')
        form.addWidget(title)
        help_text = QLabel('Enter an address with its prefix. This performs address arithmetic only; it does not scan the network.')
        help_text.setWordWrap(True)
        form.addWidget(help_text)
        self.address = QLineEdit('192.168.1.20/24')
        self.address.setAccessibleName('IP address and prefix')
        form.addWidget(self.address)
        inspect = QPushButton('Inspect subnet')
        inspect.clicked.connect(self.inspect)
        self.address.returnPressed.connect(self.inspect)
        form.addWidget(inspect)
        self.subnet_output = QTextBrowser()
        form.addWidget(self.subnet_output)
        self.copy_subnet = QPushButton('Copy subnet details')
        self.copy_subnet.setEnabled(False)
        self.copy_subnet.clicked.connect(lambda: QApplication.clipboard().setText(self.subnet_output.toPlainText()))
        form.addWidget(self.copy_subnet)
        self.address.textChanged.connect(self.clear_subnet)
        self.workspace_tabs.addTab(network, 'Networking')
        self.wifi_planner = WifiChannelsPanel(self)
        self.workspace_tabs.addTab(self.wifi_planner, 'Wi-Fi channels')
        self.cell_channel = CellChannelPanel(self)
        self.workspace_tabs.addTab(self.cell_channel, 'Cellular channels')
        self.signal_guide = CellSignalPanel(self)
        self.workspace_tabs.addTab(self.signal_guide, 'Signal guide')
        reference = QWidget()
        self.reference_panel = reference
        ref_layout = QVBoxLayout(reference)
        self.reference_search = QLineEdit()
        self.reference_search.setPlaceholderText('Search the field library: symptoms, terms, units…')
        self.reference_search.setAccessibleName('Find field reference')
        self.reference_search.setClearButtonEnabled(True)
        ref_layout.addWidget(self.reference_search)
        library = QHBoxLayout()
        library.setSpacing(14)
        self.reference_list = ArticleList()
        self.reference_list.setObjectName('sectionList')
        self.reference_list.setAccessibleName('Field reference article')
        self.reference_list.setFixedWidth(240)
        self.reference_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.reference_list.setTextElideMode(Qt.TextElideMode.ElideRight)
        library.addWidget(self.reference_list)
        self.reference_body = QTextBrowser()
        self.reference_body.setAccessibleName('Field reference article text')
        self.reference_body.document().setDefaultStyleSheet(ARTICLE_STYLE)
        # Links route through open_link: app links open tools and sections, web links the browser.
        self.reference_body.setOpenLinks(False)
        self.reference_body.anchorClicked.connect(self.open_link)
        library.addWidget(self.reference_body, 1)
        ref_layout.addLayout(library, 1)
        footer = QLabel('Offline field notes · review each entry’s source and version before operational use · web links require internet')
        footer.setWordWrap(True)
        ref_layout.addWidget(footer)
        self.reference_list.currentItemChanged.connect(self.show_reference)
        self.reference_search.textChanged.connect(self.filter_references)
        self.workspace_tabs.addTab(reference, 'References && charts')
        for index in range(self.PINNED_TAB_COUNT):
            self.workspace_tabs.tabBar().setTabButton(index, QTabBar.ButtonPosition.LeftSide, None)
            self.workspace_tabs.tabBar().setTabButton(index, QTabBar.ButtonPosition.RightSide, None)
        self.workspace_tabs.tabCloseRequested.connect(self.close_workspace_tab)
        self.workspace_tabs.currentChanged.connect(self._workspace_tab_changed)
        self.filter_references('')
        self.global_search.textChanged.connect(self.refresh_discovery)
        self.global_search.textChanged.connect(self._show_browse_for_search)
        self.category_filter.currentTextChanged.connect(self.refresh_discovery)
        self.category_filter.currentTextChanged.connect(self._show_browse_for_search)
        self.refresh_discovery()

    def _workspace_tab_changed(self, index):
        self.empty_state.setVisible(not self.result_cards)

    def _show_browse_for_search(self, *_):
        if self.workspace_tabs.currentIndex() != 0:
            self.workspace_tabs.setCurrentIndex(0)

    def clear_discovery_filters(self):
        self.global_search.clear()
        self.category_filter.setCurrentIndex(0)
        self._show_browse_for_search()

    def refresh_discovery(self, *_):
        while self.discovery_layout.count():
            item = self.discovery_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        matches = search_registry(self.records, self.global_search.text(), self.category_filter.currentText())
        self.result_cards = []
        for record in matches:
            card = ToolCard(record, self.discovery_widget)
            card.activated.connect(self.open_record_tab)
            self.discovery_layout.addWidget(card)
            self.result_cards.append(card)
        category = self.category_filter.currentText()
        scope = '' if category == 'All' else f' · {category}'
        self.result_count.setText(f'{len(matches)} result' + ('' if len(matches) == 1 else 's') + scope)
        self.clear_filters_button.setEnabled(bool(self.global_search.text()) or category != 'All')
        self.empty_state.setVisible(not matches)
        self.discovery_widget.updateGeometry()

    def open_record_tab(self, record_id):
        record = next((item for item in self.records if item.record_id == record_id), None)
        if record is None:
            return
        if record.kind not in ('calculator', 'reference'):
            self.activate_record(record_id)
            return
        existing = self.opened_tabs.get(record_id)
        if existing is not None:
            self.workspace_tabs.setCurrentWidget(existing)
            return
        if record.kind == 'calculator':
            widget = RFToolsDialog(self.workspace_tabs, embedded=True, preset_path=self.preset_path)
            widget.handoff_requested.connect(self.open_link_budget_from_fspl)
            widget.link_requested.connect(self.open_link)
            widget.search.setText(record.title)
            if widget.selector.currentData() != record.target_id:
                widget.deleteLater()
                return
            widget.search.hide()
            widget.selector.hide()
        else:
            article = next((item for item in references.ARTICLES if item.title == record.target_id), None)
            if article is None:
                return
            widget = ReferenceArticle(record.title, article.body, self.workspace_tabs)
            widget.link_requested.connect(self.open_link)
        index = self.workspace_tabs.addTab(widget, record.title)
        self.workspace_tabs.setTabToolTip(index, record.title)
        self.opened_tabs[record_id] = widget
        self.workspace_tabs.setCurrentIndex(index)

    def open_link_budget_from_fspl(self, snapshot):
        try:
            handoff = fspl_to_link_budget(snapshot)
        except ValueError:
            return False
        widget = RFToolsDialog(self.workspace_tabs, embedded=True, preset_path=self.preset_path)
        widget.link_requested.connect(self.open_link)
        widget.search.setText('Link budget / fade margin')
        if widget.selector.currentData() != 'link_budget':
            widget.deleteLater()
            return False
        widget.search.hide()
        widget.selector.hide()
        widget.apply_handoff(handoff)
        title = 'Link budget · from FSPL'
        index = self.workspace_tabs.addTab(widget, title)
        self.workspace_tabs.setTabToolTip(index, title)
        self.opened_tabs['handoff:' + uuid4().hex] = widget
        self.workspace_tabs.setCurrentIndex(index)
        return True

    def close_workspace_tab(self, index):
        if index < self.PINNED_TAB_COUNT or index >= self.workspace_tabs.count():
            return
        widget = self.workspace_tabs.widget(index)
        self.opened_tabs = {key: value for key, value in self.opened_tabs.items() if value is not widget}
        self.workspace_tabs.removeTab(index)
        widget.deleteLater()

    def activate_record(self, record_id):
        record = next((record for record in self.records if record.record_id == record_id), None)
        if record is None:
            return
        if record.kind == 'calculator':
            self.workspace_tabs.setCurrentWidget(self.calculators)
            self.calculators.search.clear()
            index = self.calculators.selector.findData(record.target_id)
            if index >= 0:
                self.calculators.selector.setCurrentIndex(index)
        elif record.kind == 'inspector':
            if record.target_id == 'cell_channel':
                self.workspace_tabs.setCurrentWidget(self.cell_channel)
                self.cell_channel.channel.setFocus()
            elif record.target_id == 'signal_guide':
                self.workspace_tabs.setCurrentWidget(self.signal_guide)
                self.signal_guide.inputs['rsrp'].setFocus()
            else:
                self.workspace_tabs.setCurrentWidget(self.network_panel)
                self.address.setFocus()
        elif record.kind == 'planner':
            self.workspace_tabs.setCurrentWidget(self.wifi_planner)
        elif record.kind == 'reference':
            article = next((item for item in references.ARTICLES if item.title == record.target_id), None)
            if article is not None:
                self.show_article(article.slug)

    def show_article(self, slug):
        """Open the library tab at an article; return False if there is no such article."""
        if not any(article.slug == slug for article in references.ARTICLES):
            return False
        self.workspace_tabs.setCurrentWidget(self.reference_panel)
        self.reference_search.clear()
        for row in range(self.reference_list.count()):
            if self.reference_list.item(row).data(ARTICLE_ROLE) == slug:
                self.reference_list.setCurrentRow(row)
                break
        return True

    def open_link(self, url):
        """Follow a library link. Unknown or malformed links do nothing."""
        try:
            kind, target = parse_link(link_text(url))
        except ValueError:
            return False
        if kind == 'external':
            return QDesktopServices.openUrl(QUrl(target))
        if kind == 'reference':
            return self.show_article(target)
        if kind == 'tool':
            record_id = _TOOL_RECORDS.get(target, 'calculator:' + target)
            if not any(record.record_id == record_id for record in self.records):
                return False
            self.activate_record(record_id)
            return True
        self.navigate_requested.emit(kind, target)
        return True

    def clear_subnet(self):
        self.subnet_output.clear()
        self.copy_subnet.setEnabled(False)

    def inspect(self):
        self.clear_subnet()
        try:
            result = inspect_subnet(self.address.text())
        except ValueError as exc:
            self.subnet_output.setPlainText(str(exc))
            return
        self.subnet_output.setPlainText('\n\n'.join(f'{key}: {value}' for key, value in result.items()))
        self.copy_subnet.setEnabled(True)

    def filter_references(self, query):
        matches = references.search(query)
        self.reference_list.blockSignals(True)
        self.reference_list.clear()
        first = None
        for group in references.GROUPS:
            in_group = [article for article in matches if article.group == group]
            if not in_group:
                continue
            heading = QListWidgetItem(group)
            heading.setFlags(Qt.ItemFlag.NoItemFlags)
            font = heading.font()
            font.setBold(True)
            heading.setFont(font)
            self.reference_list.addItem(heading)
            for article in in_group:
                item = QListWidgetItem(article.title)
                item.setData(ARTICLE_ROLE, article.slug)
                item.setToolTip(article.title)
                self.reference_list.addItem(item)
                first = first or item
        if first is not None:
            self.reference_list.setCurrentItem(first)
        self.reference_list.blockSignals(False)
        self.show_reference()
        self._find_in_article(query)

    def show_reference(self, *_):
        item = self.reference_list.currentItem()
        slug = item.data(ARTICLE_ROLE) if item is not None else None
        self.reference_body.setHtml(references.by_slug(slug).body if slug else '')

    def _find_in_article(self, query):
        """Scroll the article to the search phrase (or its first word) and select it."""
        words = query.split()
        if not words or not self.reference_body.toPlainText():
            return
        for needle in (' '.join(words), words[0]):
            self.reference_body.moveCursor(QTextCursor.MoveOperation.Start)
            if self.reference_body.find(needle):
                return
