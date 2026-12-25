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

        def fetch(url, destination):
            fetched.append(url)
            Path(destination).write_bytes(url.encode())

        with tempfile.TemporaryDirectory() as folder:
            manifest = self.tool.archive(Path(folder), fetch=fetch, versions={'Qt': '6.11.2', 'GEOS': '3.13.1', 'libiconv': '1.18'})
            written = json.loads((Path(folder) / 'manifest.json').read_text(encoding='utf-8'))
            self.assertEqual(written, manifest)
            self.assertEqual(len(fetched), len(manifest['archives']))
            for entry in manifest['archives']:
                path = Path(folder) / entry['file']
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), entry['sha256'])
                self.assertTrue(entry['url'].startswith('https://'))
            names = {entry['component'] for entry in manifest['archives']}
            self.assertTrue({'Qt for Python (PySide6, Shiboken)', 'Qt', 'GEOS', 'libiconv'} <= names)
            self.assertTrue(any('6.11.2' in entry['url'] for entry in manifest['archives']))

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
