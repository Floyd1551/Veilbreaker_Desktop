import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from veilbreaker import core

PLANNED_QUEUE = ('USRP B210 field qualification', 'KrakenSDR', 'Signal Hound', 'tinySA', 'RF Explorer',
                 'SCPI spectrum analyzers', 'Ekahau project import', 'Ekahau Sidekick', 'iBwave export import',
                 'NetAlly AirCheck/EtherScope', 'u-blox F9P', 'Windows Location API', 'Cellular routers')


class CatalogTests(unittest.TestCase):
    def setUp(self):
        from veilbreaker import hardware_catalog
        self.catalog = hardware_catalog

    def test_statuses_and_notes(self):
        for entry in self.catalog.CATALOG:
            with self.subTest(family=entry.family):
                self.assertIn(entry.status, self.catalog.STATUSES)
                self.assertIn(entry.category, self.catalog.CATEGORIES)
                if entry.status in ('Planned', 'Not planned'):
                    self.assertTrue(entry.note.strip())

    def test_nothing_claims_field_qualification(self):
        self.assertFalse([e.family for e in self.catalog.CATALOG if e.status == 'Field-qualified'])

    def test_supported_receivers_and_drivers_are_fixture_tested(self):
        from veilbreaker.receivers import RECEIVER_TYPES
        tested = {e.key for e in self.catalog.CATALOG if e.status == 'Fixture-tested'}
        for key in list(RECEIVER_TYPES) + list(core.MODEM_DRIVERS):
            with self.subTest(key=key):
                self.assertIn(key, tested)

    def test_planned_queue(self):
        planned = {e.family for e in self.catalog.CATALOG if e.status == 'Planned'}
        for family in PLANNED_QUEUE:
            with self.subTest(family=family):
                self.assertIn(family, planned)
        kraken = next(e for e in self.catalog.CATALOG if e.family == 'KrakenSDR')
        self.assertIn('not people', kraken.note)

    def test_owner_routers_are_queued(self):
        routers = {e.family: e for e in self.catalog.catalog_rows('Cellular routers')}
        self.assertEqual(routers['Cradlepoint W1850'].status, 'Planned')
        sierra = routers['Sierra Wireless AirLink RV50 / RV50X / RV55']
        self.assertEqual(sierra.status, 'Planned')
        self.assertNotIn('owner', sierra.note.lower())
        planning = (Path(__file__).resolve().parents[1] / 'docs' / 'planning' / 'OWNER_HARDWARE.md').read_text(encoding='utf-8')
        self.assertIn('AV50', planning)
        for entry in routers.values():
            with self.subTest(family=entry.family):
                self.assertIn('read-only', entry.interface)

    def test_category_filter(self):
        rows = self.catalog.catalog_rows('Location')
        self.assertTrue(rows)
        self.assertTrue(all(e.category == 'Location' for e in rows))
        self.assertEqual(len(self.catalog.catalog_rows()), len(self.catalog.CATALOG))

    def test_roadmap_lists_every_family(self):
        text = (Path(__file__).resolve().parents[1] / 'docs' / 'hardware-roadmap.md').read_text(encoding='utf-8')
        for entry in self.catalog.CATALOG:
            with self.subTest(family=entry.family):
                self.assertIn(entry.family, text)


class CatalogSectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_section_table_and_filter(self):
        from veilbreaker.gui import CONFIGURATION_GROUPS, MainWindow
        from veilbreaker.hardware_catalog import CATALOG
        self.assertIn('Hardware catalog', dict(CONFIGURATION_GROUPS)['Field readiness'])
        with tempfile.TemporaryDirectory() as folder:
            window = MainWindow(core.AppConfig(data_dir=folder))
            try:
                panel = window.hardware_catalog
                self.assertEqual(panel.table.rowCount(), len(CATALOG))
                panel.category.setCurrentIndex(panel.category.findText('Spectrum receivers'))
                shown = [panel.table.item(r, 1).text() for r in range(panel.table.rowCount())]
                self.assertTrue(shown)
                self.assertEqual(set(shown), {'Spectrum receivers'})
                window.show_configuration('Hardware catalog')
                tabs = window.configuration_tabs
                self.assertEqual(tabs.tabText(tabs.currentIndex()), 'Hardware catalog')
            finally:
                window.close()

    def test_selected_row_shows_its_note_on_one_line_rows(self):
        from veilbreaker.hardware_catalog_ui import HardwareCatalogPanel
        panel = HardwareCatalogPanel()
        panel.category.setCurrentIndex(panel.category.findText('Spectrum receivers'))
        families = [panel.table.item(r, 0).text() for r in range(panel.table.rowCount())]
        row = families.index('KrakenSDR')
        panel.table.selectRow(row)
        self.assertIn('not people', panel.detail.text())
        self.assertIn('KrakenSDR', panel.detail.text())
        self.assertNotIn('Note', [panel.table.horizontalHeaderItem(c).text() for c in range(panel.table.columnCount())])
        self.assertFalse(panel.table.wordWrap())

    def test_command_palette_finds_the_catalog(self):
        from veilbreaker.gui import MainWindow
        from veilbreaker.command_palette import CommandPalette
        with tempfile.TemporaryDirectory() as folder:
            window = MainWindow(core.AppConfig(data_dir=folder))
            palette = CommandPalette(window)
            try:
                for query in ('kraken', 'ekahau', 'roadmap'):
                    palette.search.setText(query)
                    found = [palette.results.item(i).text() for i in range(palette.results.count())]
                    self.assertTrue(any('Hardware catalog' in text for text in found), (query, found))
            finally:
                palette.close()
                window.close()


if __name__ == '__main__':
    unittest.main()
