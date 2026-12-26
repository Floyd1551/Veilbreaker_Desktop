"""Write the Windows version resources PyInstaller embeds in both executables.

    python tools/make_version_info.py <folder>

Writes <folder>/veilbreaker.txt and <folder>/VeilbreakerDesktop.txt. Explorer's
Properties > Details tab, and installers and security tools, read these fields.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMPANY = 'Jesse C. Floyd'
PRODUCT = 'Veilbreaker'
COPYRIGHT = 'Copyright (C) 2026 Jesse C. Floyd. All rights reserved.'
DESCRIPTIONS = {
    'veilbreaker.exe': 'Veilbreaker command line',
    'VeilbreakerDesktop.exe': 'Veilbreaker Desktop',
}


def numeric_version(version):
    """The four-part number Windows needs. A pre-release suffix (0.77.0rc1) is dropped."""
    match = re.match(r'^(\d+)\.(\d+)\.(\d+)', version)
    if not match:
        raise ValueError(f'Not a release version: {version!r}')
    return tuple(int(part) for part in match.groups()) + (0,)


def version_info_text(version, filename):
    """PyInstaller's version-file format, with the full version string in the text fields."""
    numbers = numeric_version(version)
    strings = [
        ('CompanyName', COMPANY),
        ('FileDescription', DESCRIPTIONS.get(filename, PRODUCT)),
        ('FileVersion', version),
        ('InternalName', Path(filename).stem),
        ('LegalCopyright', COPYRIGHT),
        ('OriginalFilename', filename),
        ('ProductName', PRODUCT),
        ('ProductVersion', version),
    ]
    rows = ',\n          '.join(f'StringStruct({key!r}, {value!r})' for key, value in strings)
    return f'''VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={numbers},
    prodvers={numbers},
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable(
        '040904B0',
        [{rows}])
    ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
'''


def main(argv):
    folder = Path(argv[1]) if len(argv) > 1 else ROOT / 'build' / 'version-info'
    sys.path.insert(0, str(ROOT / 'src'))
    from veilbreaker import __version__
    folder.mkdir(parents=True, exist_ok=True)
    for filename in DESCRIPTIONS:
        (folder / f'{Path(filename).stem}.txt').write_text(version_info_text(__version__, filename), encoding='utf-8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
