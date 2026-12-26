"""Release licensing pieces that do not depend on the copyright holder (plan Task 8, part a)."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import third_party_notices as notices  # noqa: E402

from test_third_party_notices import WINDOWS  # noqa: E402


class WrittenOfferTests(unittest.TestCase):
    def notice_text(self, bundle):
        notices.write_notices(bundle, libraries=[Path(n) for n in WINDOWS])
        return (bundle / 'THIRD-PARTY-NOTICES.txt').read_text(encoding='utf-8')

    def test_lgpl_written_offer(self):
        with tempfile.TemporaryDirectory() as folder:
            text = self.notice_text(Path(folder))
        self.assertIn('for three years', text)
        offer = text[text.index('Written offer'):]
        for name in ('Qt', 'PySide6', 'Shiboken', 'GEOS', 'libiconv'):
            self.assertIn(name, offer)

    def test_qtwebengine_attribution_is_bundled_and_checked(self):
        manifest = json.loads((notices.QT_WEBENGINE_TEXTS / 'manifest.json').read_text(encoding='utf-8'))
        source = notices.QT_WEBENGINE_TEXTS / manifest['file']
        self.assertEqual(hashlib.sha256(source.read_bytes().replace(b'\r\n', b'\n')).hexdigest(), manifest['sha256'])
        with tempfile.TemporaryDirectory() as folder:
            text = self.notice_text(Path(folder))
            copied = Path(folder) / 'third-party-licenses' / 'QtWebEngine' / manifest['file']
            self.assertTrue(copied.is_file())
            self.assertIn('Chromium', copied.read_text(encoding='utf-8'))
        self.assertIn('third-party-licenses/QtWebEngine/', text)
        with tempfile.TemporaryDirectory() as folder, patch.dict(manifest, sha256='0' * 64), \
                patch.object(notices, 'qtwebengine_manifest', return_value=manifest):
            with self.assertRaisesRegex(ValueError, 'Qt WebEngine'):
                self.notice_text(Path(folder))


class SourceArchiveTests(unittest.TestCase):
    def setUp(self):
        import archive_lgpl_sources
        self.tool = archive_lgpl_sources

    def test_archives_and_manifest(self):
        fetched = []
        fetch = self.publisher(fetched)
        with tempfile.TemporaryDirectory() as folder:
            manifest = self.tool.archive(Path(folder), fetch=fetch, versions={'Qt': '6.11.2', 'GEOS': '3.13.1', 'libiconv': '1.18'})
            written = json.loads((Path(folder) / 'manifest.json').read_text(encoding='utf-8'))
            self.assertEqual(written, manifest)
            self.assertEqual(len([url for url in fetched if not url.endswith('.sha256')]), len(manifest['archives']))
            for entry in manifest['archives']:
                path = Path(folder) / entry['file']
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), entry['sha256'])
                self.assertTrue(entry['url'].startswith('https://'))
            names = {entry['component'] for entry in manifest['archives']}
            self.assertTrue({'Qt for Python (PySide6, Shiboken)', 'Qt', 'GEOS', 'libiconv'} <= names)
            self.assertTrue(any('6.11.2' in entry['url'] for entry in manifest['archives']))

    @staticmethod
    def publisher(fetched, wrong=()):
        """A fake download site: each archive's body is its URL; <archive>.sha256 holds its digest."""
        def fetch(url, destination):
            fetched.append(url)
            if url.endswith('.sha256'):
                archive = url[:-len('.sha256')]
                digest = hashlib.sha256(archive.encode()).hexdigest() if archive not in wrong else '0' * 64
                Path(destination).write_text(f'{digest}  {archive.rsplit("/", 1)[-1]}\n', encoding='utf-8')
            else:
                Path(destination).write_bytes(url.encode())
        return fetch

    def test_qt_and_pyside_versions_are_separate(self):
        rows = {component: url for component, version, url in
                (row[:3] for row in self.tool.sources({'Qt': '6.8.0', 'PySide6': '6.8.0.2'}))}
        self.assertEqual(rows['Qt'], 'https://download.qt.io/official_releases/qt/6.8/6.8.0/single/qt-everywhere-src-6.8.0.tar.xz')
        # A PySide-only patch release keeps the base version in the archive name (download.qt.io listing).
        self.assertEqual(rows['Qt for Python (PySide6, Shiboken)'],
                         'https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.8.0.2-src/'
                         'pyside-setup-everywhere-src-6.8.0.tar.xz')

    def test_published_checksums_are_checked(self):
        versions = {'Qt': '6.11.2', 'PySide6': '6.11.2', 'GEOS': '3.13.1', 'libiconv': '1.18'}
        with tempfile.TemporaryDirectory() as folder:
            manifest = self.tool.archive(Path(folder), fetch=self.publisher([]), versions=versions)
            entries = {entry['component']: entry for entry in manifest['archives']}
            for component in ('Qt', 'Qt for Python (PySide6, Shiboken)'):
                with self.subTest(component=component):
                    self.assertEqual(entries[component]['checked_against'], entries[component]['url'] + '.sha256')
            for component in ('GEOS', 'libiconv'):
                with self.subTest(component=component):
                    self.assertIsNone(entries[component]['checked_against'])
                    self.assertTrue(entries[component]['check_note'])
            self.assertIn('.sig', entries['libiconv']['check_note'])
        qt_url = next(url for component, _, url, *rest in self.tool.sources(versions) if component == 'Qt')
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, 'does not match'):
                self.tool.archive(Path(folder), fetch=self.publisher([], wrong={qt_url}), versions=versions)

    def test_default_versions_come_from_the_installed_runtime(self):
        import importlib.metadata as md
        from unittest.mock import patch
        from PySide6.QtCore import qVersion
        seen = {}
        with patch.object(self.tool, 'archive', lambda folder, versions: seen.update(versions) or {'archives': []}):
            self.tool.main(['unused', '--geos', '3.13.1', '--freexl', '2.0.0', '--spatialite', '5.1.0'])
        self.assertEqual((seen['Qt'], seen['PySide6']), (qVersion(), md.version('PySide6')))

    def test_mpl_components_are_archived_for_the_offer(self):
        """FreeXL and SpatiaLite are used under MPL 1.1, which requires their source to stay available (s.3.2)."""
        rows = {row[0]: row for row in self.tool.sources({'FreeXL': '2.0.0', 'SpatiaLite': '5.1.0'})}
        self.assertEqual(rows['FreeXL'][2], 'https://www.gaia-gis.it/gaia-sins/freexl-sources/freexl-2.0.0.tar.gz')
        self.assertEqual(rows['SpatiaLite'][2],
                         'https://www.gaia-gis.it/gaia-sins/libspatialite-sources/libspatialite-5.1.0.tar.gz')
        for component in ('FreeXL', 'SpatiaLite'):
            with self.subTest(component=component):
                self.assertIsNone(rows[component][3])
                self.assertIn('not checked', rows[component][4])

    def test_the_offer_needs_the_mpl_versions(self):
        with self.assertRaises(SystemExit), patch('sys.stderr'):
            self.tool.main(['unused', '--geos', '3.13.1'])

    def test_refuses_a_folder_inside_the_repository(self):
        with self.assertRaisesRegex(ValueError, 'outside the repository'):
            self.tool.archive(ROOT / 'build' / 'lgpl', fetch=lambda url, destination: None, versions={})


class OpenCellIDAttributionTests(unittest.TestCase):
    def test_context_report_carries_the_dataset_attribution(self):
        from veilbreaker.cell_context import context_html
        attribution = 'OpenCellID — https://opencellid.org — CC BY-SA 4.0 — https://creativecommons.org/licenses/by-sa/4.0/'
        html = context_html({'run_id': 'r', 'dataset': {'attribution': attribution, 'date': '2026-12-01', 'sha256': 'x'}, 'rows': []})
        self.assertIn('CC BY-SA 4.0', html)
        self.assertIn('opencellid.org', html)
        self.assertNotIn('OpenCellID', context_html({'run_id': 'r', 'dataset': None, 'rows': []}))


if __name__ == '__main__':
    unittest.main()


class CopyrightTests(unittest.TestCase):
    LINE = 'Copyright © 2026 Jesse C. Floyd. All rights reserved.'

    def test_holder_and_line(self):
        from veilbreaker import legal
        self.assertEqual(legal.COPYRIGHT_HOLDER, 'Jesse C. Floyd')
        self.assertEqual(legal.copyright_line(), self.LINE)
        self.assertEqual(legal.copyright_line(2027), 'Copyright © 2026–2027 Jesse C. Floyd. All rights reserved.')

    def test_about_text(self):
        from veilbreaker import __version__, legal
        text = legal.about_text()
        for part in (__version__, self.LINE, 'Third-party notices', 'THIRD-PARTY-NOTICES.txt', 'receive-only'):
            self.assertIn(part, text)

    def test_finish_html_adds_one_footer(self):
        from veilbreaker import legal
        page = legal.finish_html('<html><body><p>x</p></body></html>')
        self.assertIn(self.LINE, page)
        self.assertLess(page.index(self.LINE), page.index('</body>'))
        self.assertEqual(legal.finish_html(page).count(self.LINE), 1)
        self.assertTrue(legal.finish_html('<p>fragment</p>').endswith(legal.footer_html()))

    def test_main_reports_carry_the_copyright_line(self):
        from test_report_rendering import sample_report
        from veilbreaker.core import report_to_html
        from veilbreaker.survey_report import report_html as survey_html
        from veilbreaker.cellular_report import build_report, report_html as cellular_html
        from test_android_capture import fixture
        metadata = {'run_id': 'run-1', 'site_id': 'site', 'scenario': 'field', 'timestamp': '2026-12-21T00:00:00Z'}
        pages = {'diagnostic': report_to_html(sample_report(), metadata), 'survey': survey_html({'steps': []}),
                 'cellular': cellular_html(build_report(fixture()))}
        for name, page in pages.items():
            with self.subTest(report=name):
                self.assertIn(self.LINE, page)

    def test_every_report_module_finishes_its_document_with_the_footer(self):
        import re
        modules = ('core', 'survey_report', 'cellular_report', 'sdr_report', 'area_coverage_report',
                   'comparison_report', 'location_report')
        for name in modules:
            with self.subTest(module=name):
                source = (ROOT / 'src' / 'veilbreaker' / f'{name}.py').read_text(encoding='utf-8')
                self.assertIn('finish_html', source)
                self.assertEqual(len(re.findall(r'</body>', source)), len(re.findall(r'finish_html\(', source)),
                                 'each </body> in a report module goes through legal.finish_html')


class LicenceFileTests(unittest.TestCase):
    def test_licence_and_agreement(self):
        licence = (ROOT / 'LICENSE').read_text(encoding='utf-8')
        self.assertIn('Copyright © 2026 Jesse C. Floyd. All rights reserved.', licence)
        self.assertIn('THIRD-PARTY-NOTICES.txt', licence)
        agreement = ' '.join((ROOT / 'installer' / 'LICENSE-AGREEMENT.txt').read_text(encoding='utf-8-sig').split())
        self.assertIn('DRAFT — for attorney review', agreement)
        self.assertIn('Jesse C. Floyd', agreement)
        self.assertIn('Nothing in this agreement limits your rights under the licences of the third-party components', agreement)
        iss = (ROOT / 'installer' / 'Veilbreaker.iss').read_text(encoding='utf-8')
        # Personal-use release (owner decision 2026-12-25): no licence page until attorney review.
        self.assertNotIn('LicenseFile=', iss)
        self.assertIn('AppPublisher=Jesse C. Floyd', iss)
        self.assertIn('AppCopyright=Copyright (C) 2026 Jesse C. Floyd', iss)
        self.assertTrue(iss.isascii(), 'Inno Setup reads a script without a BOM as ANSI')
        self.assertIn('Maintainer: Jesse C. Floyd <', (ROOT / 'tools' / 'build_linux.py').read_text(encoding='utf-8'))

    def test_old_map_catalog_location_is_still_migrated(self):
        # Since 1.0 (review G-9) the catalog lives in the data folder. Releases before that kept it
        # under %LOCALAPPDATA%\\Outpost Relay\\Veilbreaker; that copy must still be found and copied in.
        source = (ROOT / 'src' / 'veilbreaker' / 'map_catalog.py').read_text(encoding='utf-8')
        self.assertIn("LEGACY_ORGANIZATION = 'Outpost Relay'", source)


class AboutBoxTests(unittest.TestCase):
    def test_help_menu_shows_about(self):
        import tempfile
        from PySide6.QtWidgets import QApplication
        from veilbreaker import core, legal
        from veilbreaker.gui import MainWindow
        QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as folder:
            window = MainWindow(core.AppConfig(data_dir=folder))
            try:
                menus = {action.text().replace('&', ''): action.menu() for action in window.menuBar().actions()}
                about = next(a for a in menus['Help'].actions() if a.text().replace('&', '') == 'About Veilbreaker')
                about.trigger()
                self.assertIn(legal.copyright_line(), window.about_box.text() + window.about_box.informativeText())
                self.assertIn('Third-party notices', window.about_box.informativeText())
                window.about_box.close()
            finally:
                window.close()


class ReleaseBundleTests(unittest.TestCase):
    def test_release_build_ships_the_licence(self):
        source = (ROOT / 'tools' / 'build_release.py').read_text(encoding='utf-8')
        self.assertIn('shutil.copy2(ROOT / "LICENSE", bundle / "LICENSE.txt")', source)
