"""Third-party notices written into the frozen build."""
import hashlib
import importlib.metadata as md
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / 'tools'))
import third_party_notices as notices  # noqa: E402

LGPL_SHA256 = 'e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118'
GPL_SHA256 = '3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986'
BUNDLED = {'PySide6', 'PySide6_Essentials', 'PySide6_Addons', 'shiboken6', 'pyserial', 'rasterio', 'pyproj',
           'numpy', 'affine', 'attrs', 'click', 'cligj', 'click-plugins', 'pyparsing', 'certifi'}

# Vendored library file names from the pinned wheels: rasterio 1.4.4, pyproj 3.7.2, numpy 2.5.5.
WINDOWS = ['Lerc-820443abc419a69ceb3a3ff484acd7ae.dll', 'freexl-1-49432087f24fea272bc3e200936a0af5.dll',
           'gdal-06c8a783fc258d4e4739c3a67902a55f.dll', 'geos_c-1d7a44a8853c530cf8a4ee657a8a54c2.dll',
           'iconv-2-066f2f0c7579bc0f7027b4898014e239.dll', 'jpeg62-607a6fbae8bd0ffe37687a6a7090d6d4.dll',
           'libcrypto-3-x64-b41a9ee5911a26d694ac012f549c6e18.dll', 'libpq-526c100e0d6250613fb7d2e0faf3eefb.dll',
           'msvcp140-975ec633d307f20c7b156c1f18deb92c.dll', 'pcre2-8-5d59ef6f5139cbd5fbe135f87007038e.dll',
           'proj_9-ca80ab05fc4bd797757ac1e7be7bbe64.dll', 'spatialite-b3739558c1ebb9bab6f07ffc6e36493d.dll',
           'zlib1-fba5cd74fc7e185691361abdfc2c3984.dll', 'libscipy_openblas64_-4e39871015dc1470c682dc512497ee22.dll']
LINUX = ['libgdal-c8c9c467.so.36.3.10.3', 'libgeos_c-23da760b.so.1.20.5', 'libjpeg-799ada35.so.9.6.0',
         'libpcre2-8-34bef8fb.so.0.15.0', 'libjson-c-20af2e5b.so.5.4.0', 'libsz-582805cb.so.2.0.1',
         'libssl-c190842d.so.3', 'libscipy_openblas64_-4b78795a.so', 'libproj-1eb8c554.so.25.9.5.1']


def sha256(path):
    """Hash with LF line endings: a Windows checkout may convert the texts to CRLF."""
    return hashlib.sha256(Path(path).read_bytes().replace(b'\r\n', b'\n')).hexdigest()


class ThirdPartyNoticeTests(unittest.TestCase):
    def test_gnu_texts_are_the_published_ones(self):
        self.assertEqual(sha256(notices.TEXTS / 'LGPL-3.0.txt'), LGPL_SHA256)
        self.assertEqual(sha256(notices.TEXTS / 'GPL-3.0.txt'), GPL_SHA256)

    def test_runtime_closure_covers_bundled_packages_only(self):
        names = {d.metadata['Name'] for d in notices.runtime_distributions()}
        self.assertTrue(BUNDLED <= names, BUNDLED - names)
        self.assertFalse(names & {'coverage', 'pip', 'py-spy', 'veilbreaker-desktop', 'setuptools'})

    def test_library_names_from_both_platforms_are_identified(self):
        expected = {'Lerc-820443abc419a69ceb3a3ff484acd7ae.dll': 'LERC', 'freexl-1-49432087f24fea272bc3e200936a0af5.dll': 'FreeXL',
                    'iconv-2-066f2f0c7579bc0f7027b4898014e239.dll': 'libiconv', 'geos_c-1d7a44a8853c530cf8a4ee657a8a54c2.dll': 'GEOS',
                    'jpeg62-607a6fbae8bd0ffe37687a6a7090d6d4.dll': 'libjpeg-turbo', 'libjpeg-799ada35.so.9.6.0': 'IJG libjpeg',
                    'libcrypto-3-x64-b41a9ee5911a26d694ac012f549c6e18.dll': 'OpenSSL', 'libssl-c190842d.so.3': 'OpenSSL',
                    'libsz-582805cb.so.2.0.1': 'libaec', 'libscipy_openblas64_-4b78795a.so': 'OpenBLAS'}
        for name in WINDOWS + LINUX:
            with self.subTest(name=name):
                component = notices.identify(name)
                self.assertIsNotNone(component)
                self.assertIn(component, notices.COMPONENTS)
                if name in expected:
                    self.assertEqual(component, expected[name])

    def test_every_installed_vendored_library_is_identified(self):
        libraries = notices.vendored_libraries()
        if not libraries:
            self.skipTest('No vendored native libraries installed')
        self.assertEqual([path.name for path in libraries if notices.identify(path.name) is None], [])

    def test_unknown_library_stops_the_notice(self):
        with tempfile.TemporaryDirectory() as folder, self.assertRaisesRegex(ValueError, 'mystery'):
            notices.write_notices(Path(folder), libraries=[Path('libmystery-0123abcd.so.1')])

    def test_written_notices(self):
        with tempfile.TemporaryDirectory() as folder:
            bundle = Path(folder)
            notices.write_notices(bundle, libraries=[Path(n) for n in WINDOWS])
            text = (bundle / 'THIRD-PARTY-NOTICES.txt').read_text(encoding='utf-8')
            licenses = bundle / 'third-party-licenses'
            for dist in notices.runtime_distributions():
                with self.subTest(dist=dist.metadata['Name']):
                    self.assertIn(f"{dist.metadata['Name']} {dist.version}", text)
            for component in ('GEOS', 'libiconv', 'FreeXL', 'SpatiaLite', 'OpenSSL', 'Microsoft Visual C++ runtime'):
                self.assertIn(component, text)
            self.assertIn('LGPL-2.1-only', text)
            self.assertIn('https://download.qt.io/official_releases/QtForPython/', text)
            self.assertIn('https://doc.qt.io/qt-6/qtwebengine-licensing.html', text)
            self.assertIn(f'Python {sys.version.split()[0]}', text)
            self.assertEqual(sha256(licenses / 'Qt' / 'LGPL-3.0.txt'), LGPL_SHA256)
            self.assertEqual(sha256(licenses / 'Qt' / 'GPL-3.0.txt'), GPL_SHA256)
            self.assertIn('Chris Liechti', (licenses / 'pyserial' / 'LICENSE.txt').read_text(encoding='utf-8'))
            self.assertIn('PYTHON SOFTWARE FOUNDATION LICENSE', (licenses / 'python' / 'LICENSE.txt').read_text(encoding='utf-8'))
            self.assertTrue(any((licenses / 'certifi').iterdir()))
            self.assertTrue((licenses / 'PyInstaller').is_dir() or 'PyInstaller' not in {d.metadata['Name'] for d in md.distributions()})


class MplElectionTests(unittest.TestCase):
    """FreeXL and SpatiaLite are offered under MPL-1.1, GPL-2.0+ or LGPL-2.1+; Veilbreaker uses MPL-1.1."""

    def test_notice_records_the_chosen_licence_and_source(self):
        with tempfile.TemporaryDirectory() as folder:
            bundle = Path(folder)
            notices.write_notices(bundle, libraries=[Path(n) for n in WINDOWS])
            text = (bundle / 'THIRD-PARTY-NOTICES.txt').read_text(encoding='utf-8')
        for component in ('FreeXL', 'SpatiaLite'):
            with self.subTest(component=component):
                lines = text.split(f'\n{component} - ', 1)[1].split('\n')
                block = []
                for line in lines[1:]:
                    if not line.startswith('  '):
                        break
                    block.append(line.strip())
                statement = ' '.join(block)
                self.assertIn('used under the Mozilla Public License 1.1', statement)
                self.assertIn('unmodified', statement)
                self.assertIn(notices.COMPONENTS[component][1], statement)

    def test_written_offer_covers_the_mpl_components(self):
        offer = ' '.join(notices.WRITTEN_OFFER)
        for component in ('FreeXL', 'SpatiaLite', 'Qt', 'GEOS', 'libiconv'):
            self.assertIn(component, offer)
        self.assertNotIn('versions listed in this file', offer)


class NativeLicenceTextTests(unittest.TestCase):
    """Licensing item 1: every vendored native component ships its licence text."""

    def test_licence_paths_stay_short_for_long_package_names(self):
        """Windows Setup aborts on paths past 260 characters; installs can sit 100 characters deep."""
        name = 'winrt-Windows.Devices.Bluetooth.GenericAttributeProfile'
        item = 'winrt_windows_devices_bluetooth_genericattributeprofile-4!10.0.28000.3231.dist-info/licenses/LICENSE'
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'source' / 'LICENSE'
            source.parent.mkdir()
            source.write_text('MIT License', encoding='utf-8')

            class Dist:
                metadata = {'Name': name, 'License-Expression': 'MIT'}
                version = '4!10.0.28000.3231'
                files = [item]

                @staticmethod
                def locate_file(_):
                    return source

            bundle = Path(folder) / 'bundle'
            notices.write_notices(bundle, distributions=[Dist], libraries=[])
            copied = [path.relative_to(bundle) for path in (bundle / 'third-party-licenses' / name).iterdir()]
            self.assertEqual([path.name for path in copied], ['licenses_LICENSE'])
            self.assertLessEqual(max(len(str(path)) for path in copied), 100)

    def test_every_component_has_a_text_or_a_recorded_alternative(self):
        manifest = notices.native_manifest()
        for component in notices.COMPONENTS:
            with self.subTest(component=component):
                if component in notices.TEXT_IN_PACKAGE:
                    self.assertNotIn(component, manifest)
                elif component in notices.LINKED_TERMS:
                    self.assertTrue(notices.LINKED_TERMS[component].startswith('https://'))
                else:
                    entry = manifest[component]
                    self.assertTrue(entry['source'].startswith('https://'))
                    self.assertEqual(sha256(notices.NATIVE / entry['file']), entry['sha256'])
        self.assertEqual(set(manifest) - set(notices.COMPONENTS), set())

    def test_texts_carry_their_projects_terms(self):
        expectations = {'zlib': 'Jean-loup Gailly', 'libpng': 'PNG Reference Library', 'curl': 'Daniel Stenberg',
                        'OpenSSL': 'Apache License', 'IJG libjpeg': 'Independent JPEG Group',
                        'libiconv': 'LESSER GENERAL PUBLIC LICENSE', 'GEOS': 'LESSER GENERAL PUBLIC LICENSE',
                        'FreeXL': 'MOZILLA PUBLIC LICENSE', 'minizip': 'Gilles Vollant', 'SQLite': 'public domain'}
        manifest = notices.native_manifest()
        for component, phrase in expectations.items():
            with self.subTest(component=component):
                text = (notices.NATIVE / manifest[component]['file']).read_text(encoding='utf-8')
                self.assertIn(phrase.casefold(), text.casefold())

    def test_notices_copy_and_reference_each_text(self):
        with tempfile.TemporaryDirectory() as folder:
            bundle = Path(folder)
            notices.write_notices(bundle, libraries=[Path(n) for n in WINDOWS + LINUX])
            text = (bundle / 'THIRD-PARTY-NOTICES.txt').read_text(encoding='utf-8')
            native = bundle / 'third-party-licenses' / 'native'
            manifest = notices.native_manifest()
            for component in ('GEOS', 'libiconv', 'FreeXL', 'SpatiaLite', 'OpenSSL', 'zlib', 'PCRE2', 'LERC'):
                with self.subTest(component=component):
                    name = manifest[component]['file']
                    self.assertEqual(sha256(native / name), manifest[component]['sha256'])
                    self.assertIn(f'licence text: third-party-licenses/native/{name}', text)
            self.assertIn('licence text: third-party-licenses/rasterio/ (*gdal_data_LICENSE.TXT)', text)
            self.assertIn('licence text: third-party-licenses/pyproj/ (*LICENSE_proj)', text)
            self.assertIn('terms: https://visualstudio.microsoft.com/license-terms/', text)
            self.assertIn('based in part on the work of the Independent JPEG Group', text)

    def test_missing_text_stops_the_notice(self):
        manifest = {key: value for key, value in notices.native_manifest().items() if key != 'zlib'}
        with tempfile.TemporaryDirectory() as folder, \
                unittest.mock.patch.object(notices, 'native_manifest', return_value=manifest), \
                self.assertRaisesRegex(ValueError, 'zlib'):
            notices.write_notices(Path(folder), libraries=[Path('zlib1-fba5cd74fc7e185691361abdfc2c3984.dll')])

    def test_altered_text_stops_the_notice(self):
        manifest = dict(notices.native_manifest())
        manifest['zlib'] = dict(manifest['zlib'], sha256='0' * 64)
        with tempfile.TemporaryDirectory() as folder, \
                unittest.mock.patch.object(notices, 'native_manifest', return_value=manifest), \
                self.assertRaisesRegex(ValueError, 'checksum'):
            notices.write_notices(Path(folder), libraries=[Path('zlib1-fba5cd74fc7e185691361abdfc2c3984.dll')])


if __name__ == '__main__':
    unittest.main()
