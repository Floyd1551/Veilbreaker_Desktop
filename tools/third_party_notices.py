"""Third-party notices for the frozen build: what it bundles and under which licence.

Run by build_release.py after PyInstaller. The Python packages come from the installed
dependency closure of veilbreaker-desktop[desktop,terrain,bluetooth]; the native libraries come
from the wheels' vendored ``*.libs`` folders. A library this module cannot identify
stops the build, so a dependency upgrade cannot ship an unlisted component.
"""
import hashlib
import importlib.metadata as md
import json
import re
import shutil
import sys
from pathlib import Path

TEXTS = Path(__file__).parent / 'third_party'
NATIVE = TEXTS / 'native'  # refreshed by fetch_native_licenses.py; never downloaded at build time
ROOT_DISTRIBUTION = 'veilbreaker-desktop'
EXTRAS = ('desktop', 'terrain', 'bluetooth')
FREEZER = 'PyInstaller'  # its bootloader is part of every executable

QT_SOURCES = ('https://download.qt.io/official_releases/QtForPython/',
              'https://download.qt.io/official_releases/qt/')
QT_WEBENGINE = 'https://doc.qt.io/qt-6/qtwebengine-licensing.html'
QT_WEBENGINE_TEXTS = TEXTS / 'qtwebengine'  # Qt's licensing page for the bundled 6.11 series, with its checksum
WRITTEN_OFFER = [
    'Written offer for LGPL and MPL source code',
    '------------------------------------------',
    'This offer is valid for three years from the date you received this copy of Veilbreaker. Jesse C.',
    'Floyd will give anyone who asks the complete corresponding source code of the LGPL-licensed',
    'components it includes - Qt, Qt for Python (PySide6, Shiboken), GEOS and libiconv - and of the',
    'MPL-1.1 components FreeXL and SpatiaLite, in the versions this release bundles, for no more',
    'than the cost of physically performing the distribution. The same sources are published at',
    'the URLs above. To ask, write to',
    'Floyd1551@gmail.com and name the Veilbreaker version you received.',
]

# Component -> (declared upstream licence as SPDX, project home).
COMPONENTS = {
    'c-blosc': ('BSD-3-Clause', 'https://github.com/Blosc/c-blosc'),
    'curl': ('curl', 'https://curl.se'),
    'Expat': ('MIT', 'https://libexpat.github.io'),
    'FreeXL': ('MPL-1.1 OR GPL-2.0-or-later OR LGPL-2.1-or-later', 'https://www.gaia-gis.it/fossil/freexl'),
    'GDAL': ('MIT', 'https://gdal.org'),
    'GEOS': ('LGPL-2.1-only', 'https://libgeos.org'),
    'giflib': ('MIT', 'https://giflib.sourceforge.net'),
    'HDF5': ('BSD-3-Clause (HDF5 licence)', 'https://www.hdfgroup.org'),
    'IJG libjpeg': ('IJG', 'https://ijg.org'),
    'json-c': ('MIT', 'https://github.com/json-c/json-c'),
    'LERC': ('Apache-2.0', 'https://github.com/Esri/lerc'),
    'libaec': ('BSD-2-Clause', 'https://gitlab.dkrz.de/k202009/libaec'),
    'libdeflate': ('MIT', 'https://github.com/ebiggers/libdeflate'),
    'libgeotiff': ('MIT', 'https://github.com/OSGeo/libgeotiff'),
    'libiconv': ('LGPL-2.1-or-later', 'https://www.gnu.org/software/libiconv/'),
    'libjpeg-turbo': ('IJG AND BSD-3-Clause AND Zlib', 'https://libjpeg-turbo.org'),
    'libpng': ('libpng-2.0', 'http://www.libpng.org'),
    'libtiff': ('libtiff', 'https://libtiff.gitlab.io/libtiff/'),
    'libwebp': ('BSD-3-Clause', 'https://chromium.googlesource.com/webm/libwebp'),
    'libxml2': ('MIT', 'https://gitlab.gnome.org/GNOME/libxml2'),
    'Microsoft Visual C++ runtime': ('Microsoft Visual C++ Redistributable licence terms',
                                     'https://visualstudio.microsoft.com/license-terms/'),
    'minizip': ('Zlib', 'https://github.com/madler/zlib/tree/develop/contrib/minizip'),
    'netCDF-C': ('BSD-3-Clause', 'https://github.com/Unidata/netcdf-c'),
    'nghttp2': ('MIT', 'https://nghttp2.org'),
    'OpenBLAS': ('BSD-3-Clause', 'https://www.openblas.net'),
    'OpenJPEG': ('BSD-2-Clause', 'https://www.openjpeg.org'),
    'OpenSSL': ('Apache-2.0', 'https://www.openssl.org'),
    'PCRE2': ('BSD-3-Clause WITH PCRE2-exception', 'https://github.com/PCRE2Project/pcre2'),
    'PostgreSQL libpq': ('PostgreSQL', 'https://www.postgresql.org'),
    'PROJ': ('MIT', 'https://proj.org'),
    'Qhull': ('Qhull', 'http://www.qhull.org'),
    'SpatiaLite': ('MPL-1.1 OR GPL-2.0-or-later OR LGPL-2.1-or-later', 'https://www.gaia-gis.it/fossil/libspatialite'),
    'SQLite': ('blessing (public domain)', 'https://sqlite.org'),
    'XZ Utils (liblzma)': ('0BSD', 'https://tukaani.org/xz/'),
    'zlib': ('Zlib', 'https://zlib.net'),
    'Zstandard': ('BSD-3-Clause OR GPL-2.0-only', 'https://facebook.github.io/zstd/'),
}

# Components whose licence text a bundled package already ships: (package, file name suffix in its copied licences).
TEXT_IN_PACKAGE = {
    'GDAL': ('rasterio', 'gdal_data_LICENSE.TXT'),
    'PROJ': ('pyproj', 'LICENSE_proj'),
    'OpenBLAS': ('numpy', 'LICENSE.txt'),
}
# Components distributed under terms published by their owner rather than a licence file.
LINKED_TERMS = {'Microsoft Visual C++ runtime': 'https://visualstudio.microsoft.com/license-terms/'}
# Statements the licence requires in the documentation of a binary distribution.
STATEMENTS = {
    'IJG libjpeg': 'This software is based in part on the work of the Independent JPEG Group.',
    'libjpeg-turbo': 'This software is based in part on the work of the Independent JPEG Group.',
    # Both are offered under MPL-1.1, GPL-2.0-or-later or LGPL-2.1-or-later. MPL 1.1 is chosen: its
    # copyleft covers only these libraries' own files and puts no terms on Veilbreaker. It asks that
    # the source stay available (s.3.2) and that the notice say where (s.3.6).
    'FreeXL': ('FreeXL is used under the Mozilla Public License 1.1, chosen from the MPL-1.1, GPL-2.0-or-later\n'
               '  and LGPL-2.1-or-later options its authors offer, and is unmodified. Source code:\n'
               '  https://www.gaia-gis.it/fossil/freexl, and from Jesse C. Floyd under the written offer below.'),
    'SpatiaLite': ('SpatiaLite is used under the Mozilla Public License 1.1, chosen from the MPL-1.1,\n'
                   '  GPL-2.0-or-later and LGPL-2.1-or-later options its authors offer, and is unmodified. Source\n'
                   '  code: https://www.gaia-gis.it/fossil/libspatialite, and from Jesse C. Floyd under the\n'
                   '  written offer below.'),
}

# Library stem (file name without "lib", hash and extension, lower case) -> component.
STEMS = {
    'aec': 'libaec', 'sz': 'libaec', 'blosc': 'c-blosc', 'curl': 'curl', 'expat': 'Expat', 'freexl-1': 'FreeXL',
    'gdal': 'GDAL', 'geos': 'GEOS', 'geos_c': 'GEOS', 'gif': 'giflib', 'hdf5': 'HDF5', 'hdf5_hl': 'HDF5',
    'jpeg': 'IJG libjpeg', 'jpeg62': 'libjpeg-turbo', 'json-c': 'json-c', 'lerc': 'LERC', 'deflate': 'libdeflate',
    'geotiff': 'libgeotiff', 'iconv-2': 'libiconv', 'png16': 'libpng', 'tiff': 'libtiff', 'webp': 'libwebp',
    'sharpyuv': 'libwebp', 'xml2': 'libxml2', 'msvcp140': 'Microsoft Visual C++ runtime', 'minizip': 'minizip',
    'netcdf': 'netCDF-C', 'nghttp2': 'nghttp2', 'scipy_openblas64_': 'OpenBLAS', 'openjp2': 'OpenJPEG',
    'crypto': 'OpenSSL', 'ssl': 'OpenSSL', 'crypto-3-x64': 'OpenSSL', 'ssl-3-x64': 'OpenSSL', 'pcre2-8': 'PCRE2',
    'pq': 'PostgreSQL libpq', 'proj': 'PROJ', 'proj_9': 'PROJ', 'qhull_r': 'Qhull', 'spatialite': 'SpatiaLite',
    'sqlite3': 'SQLite', 'lzma': 'XZ Utils (liblzma)', 'zlib1': 'zlib', 'zstd': 'Zstandard',
}
_HASHED = re.compile(r'-[0-9a-f]{8,}(?:\..*)?$', re.I)
_NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]*')
_EXTRA = re.compile(r'''extra\s*==\s*['"]([^'"]+)['"]''')


# Data that a prepared build can include in offline-data/ (docs/offline-deployment-data.md).
DATA_NOTICES = [
    'Included offline data',
    '---------------------',
    'CONUS overview map: a Protomaps basemap built from OpenStreetMap data.',
    '  (c) OpenStreetMap contributors - https://www.openstreetmap.org/copyright',
    '  The data is available under the Open Database License (ODbL 1.0):',
    '  https://opendatacommons.org/licenses/odbl/1-0/. Protomaps describes the basemap as an ODbL',
    '  produced work: https://docs.protomaps.com/basemaps/downloads',
    'Cell reference: contains cell data from OpenCellID (https://opencellid.org), licensed',
    '  CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/). Changes: converted to SQLite;',
    '  unsupported and invalid records removed. Cell positions are community estimates.',
    'Structure snapshot: FCC Antenna Structure Registration (ASR) public data from the U.S. Federal',
    '  Communications Commission, from https://data.fcc.gov/download/pub/uls/complete/r_tower.zip',
    '  Converted into regional packs. Veilbreaker is not affiliated with or endorsed by the FCC.',
    'Each included data set records its source, date and SHA-256 in offline-data/manifest.json.',
]


def identify(filename):
    """The component a vendored library file belongs to, or None."""
    stem = _HASHED.sub('', filename).lower()
    if stem.startswith('lib'):
        stem = stem[3:]
    return STEMS.get(stem)


def _installed(name):
    try:
        return md.distribution(name)
    except md.PackageNotFoundError:
        return None


def runtime_distributions(root=ROOT_DISTRIBUTION, extras=EXTRAS):
    """Installed distributions the application needs at run time, by name.

    Extra-gated requirements count only for the application's own extras. Other markers
    (platform, Python version) count when the requirement is installed, which can list a
    component that is not bundled but never misses one that is.
    """
    found, pending = {}, [(root, True)]
    while pending:
        name, is_root = pending.pop()
        dist = _installed(name)
        if dist is None:
            continue
        key = dist.metadata['Name'].lower().replace('_', '-')
        if key in found:
            continue
        found[key] = dist
        for requirement in dist.requires or []:
            requirement_name, _, marker = requirement.partition(';')
            extra = _EXTRA.search(marker)
            if extra and not (is_root and extra.group(1) in extras):
                continue
            match = _NAME.match(requirement_name.strip())
            if match:
                pending.append((match.group(0), False))
    found.pop(root.lower(), None)
    return sorted(found.values(), key=lambda d: d.metadata['Name'].lower())


def vendored_libraries(distributions=None):
    """Native libraries the wheels vendor in ``<package>.libs`` folders."""
    folders = set()
    for dist in distributions if distributions is not None else runtime_distributions():
        for item in dist.files or []:
            top = item.parts[0] if item.parts else ''
            if top.endswith('.libs'):
                folders.add(Path(dist.locate_file(top)))
    return sorted((path for folder in folders if folder.is_dir() for path in folder.iterdir() if path.is_file()),
                  key=lambda p: p.name.lower())


def _license_files(dist):
    return [item for item in dist.files or []
            if any(term in str(item).lower() for term in ('license', 'copying', 'notice'))
            and Path(dist.locate_file(item)).is_file()]


def _license_name(item):
    """A flat file name for a licence file. The '<package>-<version>.dist-info' folder is dropped: the
    destination folder already names the package, and long names push installed paths past 260
    characters, which makes Windows Setup abort."""
    parts = [part for part in str(item).replace('\\', '/').split('/') if part]
    if len(parts) > 1 and parts[0].endswith('.dist-info'):
        parts = parts[1:]
    return '_'.join(parts)


def _python_license():
    base = Path(sys.base_prefix)
    for candidate in (base / 'LICENSE.txt', base / 'lib' / f'python{sys.version_info[0]}.{sys.version_info[1]}' / 'LICENSE.txt'):
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f'Python LICENSE.txt not found under {base}')


def native_manifest():
    return json.loads((NATIVE / 'manifest.json').read_text(encoding='utf-8'))


def _native_text(component, manifest):
    entry = manifest.get(component)
    if entry is None:
        raise ValueError(f'No licence text for bundled component {component}; run tools/fetch_native_licenses.py')
    source = NATIVE / entry['file']
    digest = hashlib.sha256(source.read_bytes().replace(b'\r\n', b'\n')).hexdigest()
    if digest != entry['sha256']:
        raise ValueError(f'Licence text checksum mismatch for {component}: {source.name}')
    return source


def qtwebengine_manifest():
    return json.loads((QT_WEBENGINE_TEXTS / 'manifest.json').read_text(encoding='utf-8'))


def _qtwebengine_text():
    manifest = qtwebengine_manifest()
    source = QT_WEBENGINE_TEXTS / manifest['file']
    if hashlib.sha256(source.read_bytes().replace(b'\r\n', b'\n')).hexdigest() != manifest['sha256']:
        raise ValueError(f'Qt WebEngine attribution checksum mismatch: {source.name}')
    return source, manifest


def _copy(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def write_notices(bundle, distributions=None, libraries=None):
    """Write THIRD-PARTY-NOTICES.txt and third-party-licenses/ into ``bundle``."""
    bundle = Path(bundle)
    distributions = runtime_distributions() if distributions is None else distributions
    freezer = _installed(FREEZER)
    if freezer is not None and freezer not in distributions:
        distributions = [*distributions, freezer]
    libraries = vendored_libraries(distributions) if libraries is None else libraries
    unknown = sorted(path.name for path in libraries if identify(path.name) is None)
    if unknown:
        raise ValueError('Unidentified vendored libraries; add them to third_party_notices.STEMS: ' + ', '.join(unknown))
    licenses = bundle / 'third-party-licenses'
    licenses.mkdir(parents=True, exist_ok=True)

    lines = ['Veilbreaker third-party notices', '=' * 31, '',
             'This application includes the components below. Licence texts are in the',
             'third-party-licenses folder beside this file. Licence identifiers are the ones',
             'each project declares; the texts are authoritative.', '',
             'Python packages', '---------------']
    for dist in distributions:
        name = dist.metadata['Name']
        declared = dist.metadata.get('License-Expression') or (dist.metadata.get('License') or '').splitlines()
        declared = declared if isinstance(declared, str) else (declared[0] if declared else 'see licence files')
        files = _license_files(dist)
        for item in files:
            _copy(dist.locate_file(item), licenses / name / _license_name(item))
        if name == 'pyserial' and not files:
            _copy(TEXTS / 'pyserial-3.5-LICENSE.txt', licenses / name / 'LICENSE.txt')
        lines.append(f'{name} {dist.version} - {declared} - third-party-licenses/{name}/')
    python_version = sys.version.split()[0]
    _copy(_python_license(), licenses / 'python' / 'LICENSE.txt')
    lines.append(f'Python {python_version} runtime - PSF-2.0 - third-party-licenses/python/')

    _copy(TEXTS / 'LGPL-3.0.txt', licenses / 'Qt' / 'LGPL-3.0.txt')
    _copy(TEXTS / 'GPL-3.0.txt', licenses / 'Qt' / 'GPL-3.0.txt')
    pyside = next((d.version for d in distributions if d.metadata['Name'] == 'PySide6'), 'unknown')
    try:  # the Qt runtime version, which can differ from the PySide6 package version
        from PySide6.QtCore import qVersion
        qt = qVersion()
    except ImportError:
        qt = pyside
    lines += ['', 'Qt and Qt for Python', '--------------------',
              f'Qt for Python (PySide6, shiboken6) {pyside} and the Qt {qt} libraries it contains are used under',
              'the GNU Lesser General Public License version 3 (third-party-licenses/Qt/). They are',
              'shipped as separate shared libraries in the application folder and can be replaced',
              'with compatible builds. Their source code is available from:']
    lines += [f'  {url}' for url in QT_SOURCES]
    webengine, webengine_manifest = _qtwebengine_text()
    _copy(webengine, licenses / 'QtWebEngine' / webengine.name)
    lines += [f'Qt WebEngine contains Chromium and its third-party components; see {QT_WEBENGINE}.',
              f'Their licences, from {webengine_manifest["url"]}: third-party-licenses/QtWebEngine/{webengine.name}']

    lines += ['', 'Native libraries vendored by the Python packages', '-' * 48]
    used = {}
    for path in libraries:
        used.setdefault(identify(path.name), []).append(path.name)
    manifest = native_manifest()
    for component in sorted(used, key=str.lower):
        declared, home = COMPONENTS[component]
        lines.append(f'{component} - {declared} - {home}')
        lines.append('  files: ' + ', '.join(sorted(used[component], key=str.lower)))
        if component in TEXT_IN_PACKAGE:
            package, suffix = TEXT_IN_PACKAGE[component]
            folder = licenses / package
            if not folder.is_dir() or not any(path.name.endswith(suffix) for path in folder.iterdir()):
                raise ValueError(f'Licence text for {component} missing from third-party-licenses/{package}/')
            lines.append(f'  licence text: third-party-licenses/{package}/ (*{suffix})')
        elif component in LINKED_TERMS:
            lines.append(f'  terms: {LINKED_TERMS[component]}')
        else:
            source = _native_text(component, manifest)
            _copy(source, licenses / 'native' / source.name)
            lines.append(f'  licence text: third-party-licenses/native/{source.name}')
        if component in STATEMENTS:
            lines.append('  ' + STATEMENTS[component])

    lines += ['', *WRITTEN_OFFER]
    lines += ['', 'Map display assets', '------------------',
              'MapLibre GL JS, PMTiles and Protomaps basemaps (BSD-3-Clause) and Noto Sans (OFL-1.1):',
              'licence files are in veilbreaker/assets/maps/ inside the application folder.']
    lines += ['', *DATA_NOTICES, '']
    (bundle / 'THIRD-PARTY-NOTICES.txt').write_text('\n'.join(lines), encoding='utf-8')
    return bundle / 'THIRD-PARTY-NOTICES.txt'
