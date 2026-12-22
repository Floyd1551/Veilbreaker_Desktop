import hashlib
import io
import tempfile
import unittest
from pathlib import Path

from tests.test_regional_packs import structures
from veilbreaker.regional_packs import RegionalPackStore
from veilbreaker.regional_pack_download import download_and_install, sanitized_source_url


class Response(io.BytesIO):
    def __init__(self, data, url):
        super().__init__(data)
        self.url = url
        self.headers = {'Content-Length': str(len(data))}

    def geturl(self):
        return self.url


class ShortResponse(Response):
    """Server closed early: Content-Length promises more bytes than arrive."""
    def __init__(self, data, url, promised):
        super().__init__(data, url)
        self.headers = {'Content-Length': str(promised)}


class BrokenResponse(Response):
    """Connection drops after the first chunk."""
    def read(self, size=-1):
        if self.tell():
            raise ConnectionResetError('connection reset by peer')
        return super().read(16)


META = dict(name='Structures', source='Example', license='Test only', source_date='2026-10-27',
            bounds_wgs84=[-97.1, 32.8, -96.8, 33.1])


class InterruptedDownloadTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        source = root / 'input.geojson'
        structures(source)
        self.data = source.read_bytes()
        self.store = RegionalPackStore(root / 'packs')
        self.existing = self.store.install_local('structures', source, META, lambda: False)

    def tearDown(self):
        self.temp.cleanup()

    def assert_unchanged(self):
        self.assertEqual([row['pack_id'] for row in self.store.list_packs()], [self.existing['pack_id']])
        self.assertTrue(self.store.verify(self.existing['pack_id']))
        self.assertEqual(list(self.store.root.glob('.download-*')), [])
        self.assertEqual(list(self.store.root.glob('.staging-*')), [])

    def test_early_close_is_reported_without_a_checksum(self):
        # http.client returns no more data when a server closes early; without an
        # expected SHA-256 nothing else would notice the missing bytes.
        url = 'https://example.org/structures.geojson'
        cut = self.data[:len(self.data) // 2]
        with self.assertRaisesRegex(ValueError, 'ended early'):
            download_and_install(self.store, 'structures', url, META, lambda: False,
                                 opener=lambda request, timeout: ShortResponse(cut, url, len(self.data)))
        self.assert_unchanged()

    def test_dropped_connection_keeps_existing_pack(self):
        url = 'https://example.org/structures.geojson'
        with self.assertRaises(OSError):
            download_and_install(self.store, 'structures', url, META, lambda: False,
                                 opener=lambda request, timeout: BrokenResponse(self.data, url))
        self.assert_unchanged()

    def test_redirect_to_plain_http_is_refused(self):
        from veilbreaker.regional_pack_download import _HttpsRedirect
        import urllib.request
        handler = _HttpsRedirect()
        request = urllib.request.Request('https://example.org/structures.geojson')
        with self.assertRaisesRegex(ValueError, 'HTTPS'):
            handler.redirect_request(request, None, 302, 'Found', {}, 'http://example.org/structures.geojson')
        with self.assertRaisesRegex(ValueError, 'credentials'):
            handler.redirect_request(request, None, 302, 'Found', {}, 'https://user:pw@example.org/x.geojson')

    def test_install_check_phase_reaches_progress(self):
        # The raster read check must not be relabelled as copying.
        from veilbreaker import regional_pack_download as download
        seen = []
        class Store:
            root = self.store.root
            def install_local(self, kind, path, details, cancelled, progress):
                progress({'bytes': 5, 'phase': 'check'})
                progress({'bytes': 5})
                return {'pack_id': 'x'}
        url = 'https://example.org/structures.geojson'
        download.download_and_install(Store(), 'structures', url, META, lambda: False, seen.append,
                                      opener=lambda request, timeout: Response(self.data, url))
        self.assertEqual([value['phase'] for value in seen][-2:], ['check', 'install'])


class RegionalDownloadTests(unittest.TestCase):
    def test_https_download_installs_and_scrubs_query(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'input.geojson'
            structures(source)
            data = source.read_bytes()
            store = RegionalPackStore(root / 'packs')
            url = 'https://example.org/structures.geojson?access_token=secret'
            meta = dict(name='Structures', source='Example', license='Test only', source_date='2026-10-27',
                        bounds_wgs84=[-97.1, 32.8, -96.8, 33.1])
            row = download_and_install(store, 'structures', url, meta, lambda: False,
                                       expected_sha256=hashlib.sha256(data).hexdigest(),
                                       opener=lambda request, timeout: Response(data, url))
            self.assertEqual(row['download_origin'], 'https://example.org/structures.geojson')
            self.assertNotIn('secret', (store.root / row['pack_id'] / 'manifest.json').read_text(encoding='utf-8'))
            self.assertEqual(len(store.list_packs()), 1)
            self.assertEqual(list(store.root.glob('.download-*')), [])

    def test_bad_scheme_hash_size_and_cancel_leave_no_pack(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'input.geojson'
            structures(source)
            data = source.read_bytes()
            store = RegionalPackStore(root / 'packs')
            meta = dict(name='Structures', source='Example', license='Test only', source_date='2026-10-27',
                        bounds_wgs84=[-97.1, 32.8, -96.8, 33.1])
            with self.assertRaises(ValueError):
                sanitized_source_url('http://example.org/file.geojson')
            with self.assertRaisesRegex(ValueError, 'checksum'):
                download_and_install(store, 'structures', 'https://example.org/file.geojson', meta, lambda: False,
                                     expected_sha256='0' * 64,
                                     opener=lambda request, timeout: Response(data, 'https://example.org/file.geojson'))
            with self.assertRaisesRegex(ValueError, 'size'):
                download_and_install(store, 'structures', 'https://example.org/file.geojson', meta, lambda: False,
                                     max_bytes=10, opener=lambda request, timeout: Response(data, 'https://example.org/file.geojson'))
            with self.assertRaisesRegex(ValueError, 'cancelled'):
                download_and_install(store, 'structures', 'https://example.org/file.geojson', meta, lambda: True,
                                     opener=lambda request, timeout: Response(data, 'https://example.org/file.geojson'))
            self.assertEqual(store.list_packs(), [])
            self.assertEqual(list(store.root.glob('.download-*')), [])


if __name__ == '__main__':
    unittest.main()
