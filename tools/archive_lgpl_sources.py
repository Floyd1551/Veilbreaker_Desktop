"""Download the source archives of the LGPL components a release bundles, for the written offer.

The notices promise the LGPL sources (Qt, Qt for Python, GEOS, libiconv) for three years.
Run this once per release and keep the folder with the release records, outside the
repository: the archives are large and are not source for Veilbreaker itself.

    python tools/archive_lgpl_sources.py <folder outside the repository> --geos 3.13.1

Qt and Qt for Python versions default to the installed PySide6; libiconv defaults to the
version whose licence text is recorded in tools/third_party/native/manifest.json.
"""
import argparse
import hashlib
import importlib.metadata as md
import json
import shutil
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIBICONV_DEFAULT = '1.18'


def sources(versions):
    """(component, version, URL) for every LGPL source archive."""
    rows = []
    qt = versions.get('Qt')
    if qt:
        series = '.'.join(qt.split('.')[:2])
        rows.append(('Qt for Python (PySide6, Shiboken)', qt,
                     f'https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-{qt}-src/pyside-setup-everywhere-src-{qt}.tar.xz'))
        rows.append(('Qt', qt, f'https://download.qt.io/official_releases/qt/{series}/{qt}/single/qt-everywhere-src-{qt}.tar.xz'))
    if versions.get('GEOS'):
        rows.append(('GEOS', versions['GEOS'], f"https://download.osgeo.org/geos/geos-{versions['GEOS']}.tar.bz2"))
    if versions.get('libiconv'):
        rows.append(('libiconv', versions['libiconv'], f"https://ftp.gnu.org/pub/gnu/libiconv/libiconv-{versions['libiconv']}.tar.gz"))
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
    for component, version, url in sources(versions or {}):
        name = url.rsplit('/', 1)[-1]
        fetch(url, folder / name)
        entries.append({'component': component, 'version': version, 'url': url, 'file': name, 'sha256': _sha256(folder / name)})
    manifest = {'purpose': 'LGPL corresponding source for the written offer in THIRD-PARTY-NOTICES.txt', 'archives': entries}
    (folder / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('folder')
    parser.add_argument('--qt', default=None, help='Qt / PySide6 version (default: installed PySide6)')
    parser.add_argument('--geos', required=True, help='GEOS version bundled by the release wheels')
    parser.add_argument('--libiconv', default=LIBICONV_DEFAULT)
    args = parser.parse_args(argv)
    qt = args.qt or md.version('PySide6')
    manifest = archive(Path(args.folder), versions={'Qt': qt, 'GEOS': args.geos, 'libiconv': args.libiconv})
    for entry in manifest['archives']:
        print(f"{entry['file']}  {entry['sha256']}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
