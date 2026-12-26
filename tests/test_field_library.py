"""Offline field library: article structure, in-app links, search and routing."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import tempfile
import unittest
from unittest import mock

from PySide6.QtCore import QEvent, QUrl
from PySide6.QtWidgets import QApplication

from veilbreaker import field_tools, references, tool_registry
from veilbreaker.gui import CONFIGURATION_GROUPS, RESULT_GROUPS, WORKSPACES
from veilbreaker.references import ARTICLES, GROUPS, GROUP_CATEGORY, Article, by_slug, plain_text
from veilbreaker.references.links import internal_links, parse_link

TOOL_TARGETS = set(field_tools.REGISTRY) | {'subnet', 'cell_channel', 'signal_guide', 'wifi_channels'}
RESULTS = {name for _group, names in RESULT_GROUPS for name in names}
CONFIGURATION = {name for _group, names in CONFIGURATION_GROUPS for name in names}


class ArticleStructureTests(unittest.TestCase):
    def test_article_structure(self):
        slugs = [article.slug for article in ARTICLES]
        self.assertEqual(len(slugs), len(set(slugs)))
        self.assertEqual(len({article.title for article in ARTICLES}), len(ARTICLES))
        self.assertEqual(tuple(GROUP_CATEGORY), GROUPS)
        order = [GROUPS.index(article.group) for article in ARTICLES]
        self.assertEqual(order, sorted(order))
        for article in ARTICLES:
            with self.subTest(article=article.slug):
                self.assertEqual(article.slug, tool_registry._slug(article.title))
                self.assertIn(article.group, GROUPS)
                # 2026-12-26: SDR not found revised for every receiver type (1.0 review R-4).
                self.assertIn(article.reviewed, ('2026-10-30', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-26'))
                self.assertIn('https://', article.body)
                self.assertTrue(any(word in article.body for word in ('Source', 'Reference')))
                if article.reviewed != '2026-10-30':
                    self.assertIn(f'Reviewed {article.reviewed}', article.body)
                    self.assertIn('Limitations', article.body)
                    self.assertIn('Sources', article.body)
                if article.slug.startswith('troubleshooting-'):
                    positions = [article.body.find(f'<h3>{heading}</h3>') for heading in
                                 ('Symptom', 'Checks', 'What it means', 'In Veilbreaker', 'Escalate')]
                    self.assertNotIn(-1, positions)
                    self.assertEqual(positions, sorted(positions))
                    self.assertIn("follow your organisation's escalation process", article.body.casefold())

    def test_existing_titles_are_kept(self):
        from veilbreaker.toolbox_reference import REFERENCES
        titles = [title for title, _body in REFERENCES]
        for title in ('Cellular channel numbering', 'RF power and decibels', 'Fiber optics loss and power budget',
                      'Ethernet frame, MTU and wire time', 'PoE power: source and powered device'):
            self.assertIn(title, titles)
        self.assertEqual(len(REFERENCES), len(ARTICLES))

    def test_internal_links_resolve(self):
        slugs = {article.slug for article in ARTICLES}
        targets = {'tool': TOOL_TARGETS, 'reference': slugs, 'workspace': set(WORKSPACES),
                   'result': RESULTS, 'configuration': CONFIGURATION}
        for article in ARTICLES:
            for link in internal_links(article.body):
                with self.subTest(article=article.slug, link=link):
                    kind, target = parse_link(link)
                    self.assertIn(target, targets[kind])
            for tool in article.related_tools:
                with self.subTest(article=article.slug, tool=tool):
                    self.assertIn(tool, TOOL_TARGETS)

    def test_parse_link_percent_encoding(self):
        self.assertEqual(parse_link('veilbreaker://result/SDR%20report'), ('result', 'SDR report'))
        self.assertEqual(parse_link('veilbreaker://configuration/RF%20receiver'), ('configuration', 'RF receiver'))
        self.assertEqual(parse_link('veilbreaker://tool/fspl'), ('tool', 'fspl'))
        self.assertEqual(parse_link('https://x'), ('external', 'https://x'))
        for bad in ('ftp://x', 'veilbreaker://bogus/x', 'veilbreaker://tool/', 'javascript:alert(1)'):
            with self.subTest(link=bad), self.assertRaises(ValueError):
                parse_link(bad)

    def test_internal_links_lists_only_app_links(self):
        body = ('<a href="veilbreaker://tool/fspl">x</a> <a href="https://example.org">y</a> '
                '<a href="veilbreaker://result/SDR%20report">z</a>')
        self.assertEqual(internal_links(body), ['veilbreaker://tool/fspl', 'veilbreaker://result/SDR%20report'])

    def test_plain_text_and_lookup(self):
        article = by_slug('ethernet-frame-mtu-and-wire-time')
        self.assertNotIn('<', plain_text(article))
        self.assertIn('interframe gap', plain_text(article))
        with self.assertRaises(KeyError):
            by_slug('no-such-article')

    def test_registry_categories_follow_groups(self):
        self.assertEqual(tool_registry.CATEGORIES, ('RF', 'Cellular', 'Wi-Fi', 'Satellite & GNSS', 'SDR', 'Networking',
                                                    'Fiber & Power', 'Field procedures', 'References'))
        records = {record.record_id: record for record in tool_registry.build_registry()}
        for article in ARTICLES:
            with self.subTest(article=article.slug):
                record = records['reference:' + article.slug]
                self.assertEqual(record.category, GROUP_CATEGORY[article.group])


class LibraryPageBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from veilbreaker.toolbox_ui import ToolboxPage
        self.page = ToolboxPage()

    def tearDown(self):
        self.page.close()
        self.page.deleteLater()
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def article_rows(self):
        rows = []
        for row in range(self.page.reference_list.count()):
            slug = self.page.reference_list.item(row).data(references_role())
            if slug:
                rows.append(slug)
        return rows

    def heading_rows(self):
        return [self.page.reference_list.item(row).text() for row in range(self.page.reference_list.count())
                if not self.page.reference_list.item(row).data(references_role())]


def references_role():
    from veilbreaker.toolbox_ui import ARTICLE_ROLE
    return ARTICLE_ROLE


class LibrarySearchTests(LibraryPageBase):
    def test_markup_only_terms_do_not_match(self):
        for term in ('href', 'cellpadding'):
            with self.subTest(term=term):
                self.page.reference_search.setText(term)
                self.assertEqual(self.article_rows(), [])
                self.assertEqual(self.page.reference_list.count(), 0)
                self.assertEqual(self.page.reference_body.toPlainText(), '')
        self.page.reference_search.setText('splice optical wavelength')
        self.assertIn('fiber-optics-loss-and-power-budget', self.article_rows())

    def test_library_lists_groups_and_scrolls_to_match(self):
        present = [group for group in GROUPS if any(article.group == group for article in ARTICLES)]
        self.assertEqual(self.heading_rows(), present)
        self.assertEqual(self.article_rows(), [article.slug for article in ARTICLES])
        self.page.reference_search.setText('interframe gap')
        self.assertEqual(self.page.reference_list.currentText(), 'Ethernet frame, MTU and wire time')
        cursor = self.page.reference_body.textCursor()
        self.assertTrue(cursor.hasSelection())
        self.assertEqual(cursor.selectedText().casefold(), 'interframe gap')
        for heading in self.heading_rows():
            self.assertIn(heading, GROUPS)


class LinkRoutingTests(LibraryPageBase):
    def test_links_route(self):
        page = self.page
        page.open_link('veilbreaker://tool/fspl')
        self.assertIs(page.workspace_tabs.currentWidget(), page.calculators)
        self.assertEqual(page.calculators.selector.currentData(), 'fspl')
        page.open_link('veilbreaker://tool/subnet')
        self.assertIs(page.workspace_tabs.currentWidget(), page.network_panel)
        page.open_link('veilbreaker://reference/fiber-optics-loss-and-power-budget')
        self.assertIs(page.workspace_tabs.currentWidget(), page.reference_panel)
        self.assertEqual(page.reference_list.currentText(), 'Fiber optics loss and power budget')
        self.assertIn('splice', page.reference_body.toPlainText())
        received = []
        page.navigate_requested.connect(lambda kind, name: received.append((kind, name)))
        page.open_link('veilbreaker://configuration/Readiness')
        page.open_link('veilbreaker://workspace/Evidence')
        page.reference_body.anchorClicked.emit(QUrl('veilbreaker://result/SDR%20report'))
        self.assertEqual(received, [('configuration', 'Readiness'), ('workspace', 'Evidence'), ('result', 'SDR report')])

    def test_unknown_links_are_ignored(self):
        page = self.page
        current = page.workspace_tabs.currentWidget()
        with mock.patch('veilbreaker.toolbox_ui.QDesktopServices.openUrl') as opened:
            page.open_link('veilbreaker://bogus/x')
            page.open_link('ftp://x')
            page.open_link('veilbreaker://tool/not-a-tool')
            page.open_link('veilbreaker://reference/not-an-article')
            opened.assert_not_called()
            page.open_link('https://www.rfc-editor.org/rfc/rfc894')
            opened.assert_called_once()
        self.assertIs(page.workspace_tabs.currentWidget(), current)

    def test_article_links_use_theme_accent(self):
        self.assertIn('#72e2ed', self.page.reference_body.document().defaultStyleSheet())
        self.page.open_record_tab('reference:ethernet-frame-mtu-and-wire-time')
        article = self.page.workspace_tabs.currentWidget()
        self.assertIn('#72e2ed', article.body.document().defaultStyleSheet())

    def test_article_tabs_route_links(self):
        page = self.page
        page.open_record_tab('reference:ethernet-frame-mtu-and-wire-time')
        article = page.workspace_tabs.currentWidget()
        article.body.anchorClicked.emit(QUrl('veilbreaker://tool/mtu_mss'))
        self.assertIs(page.workspace_tabs.currentWidget(), page.calculators)
        self.assertEqual(page.calculators.selector.currentData(), 'mtu_mss')

    def test_related_references_on_calculator(self):
        from veilbreaker.rf_tools_ui import RFToolsDialog
        fixture = Article('fixture-article', 'Fixture article', 'RF fundamentals', '2026-12-21',
                          '<p>Reviewed 2026-12-21</p>', related_tools=('fspl',))
        with mock.patch.object(references, 'ARTICLES', ARTICLES + (fixture,)):
            dialog = RFToolsDialog(embedded=True)
            try:
                dialog.selector.setCurrentIndex(dialog.selector.findData('fspl'))
                self.assertIn('veilbreaker://reference/fixture-article', dialog.related_references.text())
                self.assertFalse(dialog.related_references.isHidden())
                self.assertIn('style="color: #72e2ed"', dialog.related_references.text())
                received = []
                dialog.link_requested.connect(received.append)
                dialog.related_references.linkActivated.emit('veilbreaker://reference/fixture-article')
                self.assertEqual(received, ['veilbreaker://reference/fixture-article'])
                dialog.selector.setCurrentIndex(dialog.selector.findData('cascade_nf'))
                self.assertNotIn('fixture-article', dialog.related_references.text())
            finally:
                dialog.deleteLater()

    def test_calculator_reference_link_opens_article(self):
        page = self.page
        page.activate_record('calculator:fiber_budget')
        page.calculators.link_requested.emit('veilbreaker://reference/fiber-optics-loss-and-power-budget')
        self.assertIs(page.workspace_tabs.currentWidget(), page.reference_panel)
        self.assertEqual(page.reference_list.currentText(), 'Fiber optics loss and power budget')


class MainWindowNavigationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_navigate_to_workspace_result_and_configuration(self):
        from veilbreaker import core
        from veilbreaker.gui import MainWindow
        with tempfile.TemporaryDirectory() as folder:
            window = MainWindow(core.AppConfig(data_dir=folder))
            try:
                window.navigate_to('result', 'SDR report')
                self.assertEqual(window.current_workspace(), 'Investigate')
                self.assertEqual(window.tabs.tabText(window.tabs.currentIndex()), 'SDR report')
                window.navigate_to('configuration', 'RF receiver')
                self.assertEqual(window.current_workspace(), 'Configuration')
                tabs = window.configuration_tabs
                self.assertEqual(tabs.tabText(tabs.currentIndex()), 'RF receiver')
                window.toolbox_page.open_link('veilbreaker://workspace/Evidence')
                self.assertEqual(window.current_workspace(), 'Evidence')
                window.navigate_to('workspace', 'No such workspace')
                self.assertEqual(window.current_workspace(), 'Evidence')
            finally:
                window.close()
                window.deleteLater()
                QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


if __name__ == '__main__':
    unittest.main()
