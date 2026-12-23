"""Refresh the licence texts of the native libraries that the Python wheels vendor.

Maintainer tool, run by hand with network access. It writes tools/third_party/native/<component>.txt and
tools/third_party/native/manifest.json (source URL, SHA-256, retrieval date). The release build never
downloads: third_party_notices.py copies the committed texts and refuses to build when one is missing.

    python tools/fetch_native_licenses.py [component ...]
"""
import datetime
import gzip
import hashlib
import io
import json
import re
import sys
import tarfile
import time
import urllib.request
from pathlib import Path

NATIVE = Path(__file__).parent / 'third_party' / 'native'
MANIFEST = NATIVE / 'manifest.json'

# Component (as in third_party_notices.COMPONENTS) -> (URL, extractor). Upstream project sources only.
SOURCES = {
    'c-blosc': ('https://raw.githubusercontent.com/Blosc/c-blosc/main/LICENSE.txt', None),
    'curl': ('https://raw.githubusercontent.com/curl/curl/master/COPYING', None),
    'Expat': ('https://raw.githubusercontent.com/libexpat/libexpat/master/expat/COPYING', None),
    'FreeXL': ('https://www.gaia-gis.it/fossil/freexl/raw/COPYING?ci=trunk', None),
    'GEOS': ('https://raw.githubusercontent.com/libgeos/geos/main/COPYING', None),
    'giflib': ('https://sourceforge.net/p/giflib/code/ci/master/tree/COPYING?format=raw', None),
    'HDF5': ('https://raw.githubusercontent.com/HDFGroup/hdf5/develop/LICENSE', None),
    'IJG libjpeg': ('https://ijg.org/files/jpegsrc.v9f.tar.gz', 'ijg_readme'),
    'json-c': ('https://raw.githubusercontent.com/json-c/json-c/master/COPYING', None),
    'LERC': ('https://raw.githubusercontent.com/Esri/lerc/master/LICENSE', None),
    'libaec': ('https://gitlab.dkrz.de/k202009/libaec/-/raw/main/LICENSE.txt', None),
    'libdeflate': ('https://raw.githubusercontent.com/ebiggers/libdeflate/master/COPYING', None),
    'libgeotiff': ('https://raw.githubusercontent.com/OSGeo/libgeotiff/master/libgeotiff/LICENSE', None),
    'libiconv': ('https://ftp.gnu.org/gnu/libiconv/libiconv-1.18.tar.gz', 'iconv_copying_lib'),
    'libjpeg-turbo': ('https://raw.githubusercontent.com/libjpeg-turbo/libjpeg-turbo/main/LICENSE.md', None),
    'libpng': ('https://raw.githubusercontent.com/pnggroup/libpng/libpng16/LICENSE', None),
    'libtiff': ('https://gitlab.com/libtiff/libtiff/-/raw/master/LICENSE.md', None),
    'libwebp': ('https://raw.githubusercontent.com/webmproject/libwebp/main/COPYING', None),
    'libxml2': ('https://gitlab.gnome.org/GNOME/libxml2/-/raw/master/Copyright', None),
    'minizip': ('https://raw.githubusercontent.com/madler/zlib/develop/contrib/minizip/unzip.h', 'leading_comment'),
    'netCDF-C': ('https://raw.githubusercontent.com/Unidata/netcdf-c/main/COPYRIGHT', None),
    'nghttp2': ('https://raw.githubusercontent.com/nghttp2/nghttp2/master/COPYING', None),
    'OpenJPEG': ('https://raw.githubusercontent.com/uclouvain/openjpeg/master/LICENSE', None),
    'OpenSSL': ('https://raw.githubusercontent.com/openssl/openssl/master/LICENSE.txt', None),
    'PCRE2': ('https://raw.githubusercontent.com/PCRE2Project/pcre2/master/LICENCE.md', None),
    'PostgreSQL libpq': ('https://raw.githubusercontent.com/postgres/postgres/master/COPYRIGHT', None),
    'Qhull': ('https://raw.githubusercontent.com/qhull/qhull/master/COPYING.txt', None),
    'SpatiaLite': ('https://www.gaia-gis.it/fossil/libspatialite/raw/COPYING?ci=trunk', None),
    'SQLite': ('https://raw.githubusercontent.com/sqlite/sqlite/master/LICENSE.md', None),
    'XZ Utils (liblzma)': ('https://raw.githubusercontent.com/tukaani-project/xz/master/COPYING', None),
    'zlib': ('https://raw.githubusercontent.com/madler/zlib/develop/LICENSE', None),
    'Zstandard': ('https://raw.githubusercontent.com/facebook/zstd/dev/LICENSE', None),
}


def file_name(component):
    return re.sub(r'[^A-Za-z0-9._-]+', '-', component).strip('-') + '.txt'


def _member(data, pattern):
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
        for member in archive.getmembers():
            if member.isfile() and re.fullmatch(pattern, member.name):
                return archive.extractfile(member).read().decode('utf-8')
    raise ValueError(f'{pattern} not found in archive')


def _ijg_readme(data):
    readme = _member(data, r'jpeg-[^/]+/README')
    start = re.search(r'^LEGAL ISSUES\n=+\n', readme, re.M)
    end = re.search(r'^REFERENCES\n=+\n', readme[start.end():], re.M) if start else None
    if not (start and end):
        raise ValueError('IJG README has no LEGAL ISSUES section')
    return readme[start.start():start.end() + end.start()].rstrip() + '\n'


def _iconv_copying_lib(data):
    return _member(data, r'libiconv-[^/]+/COPYING\.LIB')


def _leading_comment(data):
    text = data.decode('utf-8')
    match = re.match(r'\s*/\*(.*?)\*/', text, re.S)
    if not match:
        raise ValueError('No leading comment')
    return '\n'.join(line.strip() for line in match.group(1).splitlines()).strip() + '\n'


EXTRACT = {'ijg_readme': _ijg_readme, 'iconv_copying_lib': _iconv_copying_lib, 'leading_comment': _leading_comment}


def fetch(url, attempts=4):
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'licence-refresh'}), timeout=60) as reply:
                return reply.read()
        except OSError:
            if attempt == attempts - 1:
                raise
            time.sleep(5 * (attempt + 1))


def main(names):
    NATIVE.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST.read_text(encoding='utf-8')) if MANIFEST.exists() else {}
    for component in names or SOURCES:
        url, extractor = SOURCES[component]
        data = fetch(url)
        if data[:2] == b'\x1f\x8b' and extractor is None:
            data = gzip.decompress(data)
        text = EXTRACT[extractor](data) if extractor else data.decode('utf-8')
        text = text.replace('\r\n', '\n')
        if len(text.strip()) < 200:
            raise ValueError(f'{component}: licence text too short; check {url}')
        target = NATIVE / file_name(component)
        target.write_text(text, encoding='utf-8', newline='\n')
        manifest[component] = dict(file=target.name, source=url, extracted=extractor or 'whole file',
                                   sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
                                   retrieved=datetime.date.today().isoformat())
        print(f'{component}: {target.name} ({len(text)} characters)')
    MANIFEST.write_text(json.dumps(dict(sorted(manifest.items(), key=lambda item: item[0].lower())), indent=2) + '\n',
                        encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main(sys.argv[1:])
