# Third-party licensing in the build — 2026-12-22

Scope: what the frozen Windows and Linux builds bundle, what notices ship with them, and what is still open for the owner. This is an engineering inventory, not legal advice; the licensing decisions below are the owner's.

## What ships now

`tools/build_release.py` calls `tools/third_party_notices.py` after PyInstaller. It writes, at the root of the application folder:

- `THIRD-PARTY-NOTICES.txt`: every bundled Python package with version and declared licence, the Python runtime, Qt, the native libraries the wheels vendor, and the map display assets.
- `third-party-licenses/`: each package's own licence files. It also holds the licence texts that the packages don't ship themselves:
  - the GNU LGPL 3.0 and GPL 3.0 texts for Qt (SHA-256 checked against gnu.org);
  - pyserial 3.5's licence, taken from its source release;
  - the Python runtime licence, taken from the build interpreter.

Both installers copy the whole application folder, so the notices are installed too.

The package list is now the installed dependency closure of `veilbreaker-desktop[desktop,terrain]`, not a hand-kept list. This adds `colorama` on Windows, which `click` needs there and which the old list missed. Every native library in the wheels' `*.libs` folders must map to a named component, or the build stops. `tests/test_third_party_notices.py` checks this on both CI platforms.

## Bundled native libraries (pinned wheels: rasterio 1.4.4, pyproj 3.7.2, numpy 2.5.5)

Windows: 44 DLLs, all identified. Linux: 34 shared libraries, all identified. Components with obligations beyond attribution:

| Component | Declared licence | Where | Note for the owner |
|---|---|---|---|
| Qt 6.11.2 / PySide6 / shiboken6 | LGPL-3.0-only (or GPL) | Both | Shipped as separate replaceable libraries (one-folder build). The notice links Qt's source downloads. LGPL 3 §4 expects the terms to permit modifying the library and reverse engineering to debug such changes. |
| GEOS | LGPL-2.1-only | Both (rasterio) | Same handling as Qt. The source for the exact version is not linked yet. |
| libiconv | LGPL-2.1-or-later | Windows (rasterio) | Same as GEOS. |
| FreeXL, SpatiaLite | MPL-1.1 / GPL-2.0+ / LGPL-2.1+ (choice) | Windows (rasterio) | Choose a licence option (MPL-1.1 is the usual one) and record it. |
| certifi | MPL-2.0 | Both | Unmodified; the notice names it. |
| Microsoft Visual C++ runtime (msvcp140) | Microsoft redistributable terms | Windows | Redistributed inside the wheels. |
| OpenSSL 3 | Apache-2.0 | Both | Attribution; NOTICE handling. |

## Open items

1. **Native licence texts.** The notice gives each native library's licence identifier and project home. BSD, MIT, zlib-style and Apache licences ask binary distributions to reproduce copyright notices; only GDAL's (`rasterio/gdal_data/LICENSE.TXT`), PROJ's and numpy's (OpenBLAS) texts ship today. Collecting the texts for the exact versions is the next step.
2. **LGPL source availability.** The notice links Qt's source downloads. Decide whether links are enough or whether to keep the exact source archives (Qt, GEOS, libiconv) with each release.
3. **Veilbreaker's own terms.** The installer shows no licence or terms page, and the repository has no licence file for Veilbreaker itself. Any terms added must be compatible with the LGPL point in the table above.
4. **Data licences** are handled in the application where data is imported or installed (source, licence and date are required for cell references; OpenCellID is CC BY-SA 4.0). Whether exported reports that include such data need a ShareAlike statement is the owner's decision.
5. **Qt WebEngine** contains Chromium; its third-party list is linked, not bundled.
