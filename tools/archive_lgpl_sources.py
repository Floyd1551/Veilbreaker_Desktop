"""Download the source archives of the LGPL and MPL components a release bundles, for the written offer.

The notices promise the LGPL sources (Qt, Qt for Python, GEOS, libiconv) and the MPL-1.1 sources
(FreeXL, SpatiaLite, bundled by the Windows rasterio wheel) for three years.
Run this once per release and keep the folder with the release records, outside the
repository: the archives are large and are not source for Veilbreaker itself.

    python tools/archive_lgpl_sources.py <folder outside the repository> --geos 3.13.1 \
        --freexl 2.0.0 --spatialite 5.1.0

Qt defaults to the Qt version the installed PySide6 runs (qVersion), and Qt for Python to the
installed PySide6; they differ after a PySide-only patch release such as 6.8.0.2. libiconv
defaults to the version whose licence text is recorded in tools/third_party/native/manifest.json.

Qt and Qt for Python archives are checked against the SHA-256 that download.qt.io publishes
beside each file; a mismatch stops the run. GEOS and gaia-gis.it (FreeXL, SpatiaLite) publish no
checksum and GNU signs libiconv with GPG (.sig), so the manifest records that those were not checked.
"""
import argparse
import hashlib
import importlib.metadata as md
import json
import re
import shutil
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIBICONV_DEFAULT = '1.18'


def sources(versions):
    """(component, version, URL, checksum URL or None, note) for every LGPL source archive."""
    rows = []
    qt = versions.get('Qt')
    pyside = versions.get('PySide6') or qt
    if pyside:
        # The source folder is named for the PySide release; the archive inside keeps the
        # base Qt version (PySide6-6.8.0.2-src/pyside-setup-everywhere-src-6.8.0.tar.xz).
        base = '.'.join(pyside.split('.')[:3])
        url = (f'https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-{pyside}-src/'
               f'pyside-setup-everywhere-src-{base}.tar.xz')
        rows.append(('Qt for Python (PySide6, Shiboken)', pyside, url, url + '.sha256', None))
    if qt:
        series = '.'.join(qt.split('.')[:2])
        url = f'https://download.qt.io/official_releases/qt/{series}/{qt}/single/qt-everywhere-src-{qt}.tar.xz'
        rows.append(('Qt', qt, url, url + '.sha256', None))
    if versions.get('GEOS'):
        rows.append(('GEOS', versions['GEOS'], f"https://download.osgeo.org/geos/geos-{versions['GEOS']}.tar.bz2", None,
                     'download.osgeo.org publishes no checksum for this archive; not checked.'))
    if versions.get('libiconv'):
        url = f"https://ftp.gnu.org/pub/gnu/libiconv/libiconv-{versions['libiconv']}.tar.gz"
        rows.append(('libiconv', versions['libiconv'], url, None,
                     f'GNU publishes a GPG signature ({url}.sig), not a checksum; not checked here.'))
    for component, folder, stem in (('FreeXL', 'freexl-sources', 'freexl'),
                                    ('SpatiaLite', 'libspatialite-sources', 'libspatialite')):
        if versions.get(component):
            rows.append((component, versions[component],
                         f'https://www.gaia-gis.it/gaia-sins/{folder}/{stem}-{versions[component]}.tar.gz', None,
                         'gaia-gis.it publishes no checksum for this archive; not checked.'))
    return rows


def _download(url, destination):
    with urllib.request.urlopen(url, timeout=120) as response, open(destination, 'wb') as out:
        shutil.copyfileobj(response, out)


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def archive(folder, fetch=_download, versions=None):
    folder = Path(folder).resolve()
    if folder == ROOT or ROOT in folder.parents:
        raise ValueError(f'Choose a folder outside the repository ({ROOT}); the archives are not Veilbreaker source.')
    folder.mkdir(parents=True, exist_ok=True)
    entries = []
    for component, version, url, checksum_url, note in sources(versions or {}):
        name = url.rsplit('/', 1)[-1]
        fetch(url, folder / name)
        digest = _sha256(folder / name)
        if checksum_url:
            fetch(checksum_url, folder / (name + '.sha256'))
            found = re.search(r'\b[0-9a-fA-F]{64}\b', (folder / (name + '.sha256')).read_text(encoding='utf-8', errors='replace'))
            if not found or found.group(0).lower() != digest:
                raise ValueError(f'{name} does not match the SHA-256 published at {checksum_url}; the download is not usable.')
        entries.append({'component': component, 'version': version, 'url': url, 'file': name, 'sha256': digest,
                        'checked_against': checksum_url, 'check_note': note})
    manifest = {'purpose': 'LGPL and MPL corresponding source for the written offer in THIRD-PARTY-NOTICES.txt',
                'archives': entries}
    (folder / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('folder')
    parser.add_argument('--qt', default=None, help='Qt version (default: the Qt the installed PySide6 runs)')
    parser.add_argument('--pyside', default=None, help='Qt for Python version (default: installed PySide6)')
    parser.add_argument('--geos', required=True, help='GEOS version bundled by the release wheels')
    parser.add_argument('--libiconv', default=LIBICONV_DEFAULT)
    parser.add_argument('--freexl', required=True, help='FreeXL version bundled by the Windows rasterio wheel')
    parser.add_argument('--spatialite', required=True, help='SpatiaLite version bundled by the Windows rasterio wheel')
    args = parser.parse_args(argv)
    if args.qt:
        qt = args.qt
    else:
        from PySide6.QtCore import qVersion
        qt = qVersion()
    versions = {'Qt': qt, 'PySide6': args.pyside or md.version('PySide6'), 'GEOS': args.geos, 'libiconv': args.libiconv,
                'FreeXL': args.freexl, 'SpatiaLite': args.spatialite}
    manifest = archive(Path(args.folder), versions=versions)
    for entry in manifest['archives']:
        print(f"{entry['file']}  {entry['sha256']}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
