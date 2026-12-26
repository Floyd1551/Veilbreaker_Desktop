"""Build a Debian package from the verified native Linux folder bundle."""
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile


COPYRIGHT_HEADER = """Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: Veilbreaker Desktop
Source: not published; proprietary software

Files: *
Copyright: 2026 Jesse C. Floyd
License: proprietary
"""

COPYRIGHT_FOOTER = """
Files: opt/veilbreaker/_internal/*
Copyright: see /opt/veilbreaker/THIRD-PARTY-NOTICES.txt
License: various
 The bundled third-party components (Qt, Python and the other libraries) keep
 their own licences. Each one, and its licence text, is listed in
 /opt/veilbreaker/THIRD-PARTY-NOTICES.txt and /opt/veilbreaker/third-party-licenses/.
"""


def debian_copyright(licence_text):
    """debian/copyright in the machine-readable format, with Veilbreaker's own terms indented."""
    body = "\n".join(" " + line if line.strip() else " ." for line in licence_text.strip().splitlines())
    return COPYRIGHT_HEADER + body + "\n" + COPYRIGHT_FOOTER


def stage_deb(root, version, stage, arch):
    """Lay out the package tree in stage: the application, control file, copyright, launchers."""
    root, stage = Path(root), Path(stage)
    shutil.copytree(root / "dist/Veilbreaker", stage / "opt/veilbreaker")
    control = stage / "DEBIAN"
    control.mkdir()
    (control / "control").write_text(
        f"Package: veilbreaker-desktop\nVersion: {version.replace('rc', '~rc')}\nArchitecture: {arch}\n"
        "Maintainer: Jesse C. Floyd <Floyd1551@gmail.com>\nSection: net\nPriority: optional\n"
        "Depends: libc6 (>= 2.39), libegl1, libopengl0, libxkbcommon0, libxkbcommon-x11-0, libxcb-xkb1, libxcb-cursor0, libxcb-icccm4, libxcb-keysyms1, libxcb-shape0, libxcb-xinerama0\n"
        "Description: Explainable field network diagnostics and evidence\n", encoding="utf-8")
    docs = stage / "usr/share/doc/veilbreaker-desktop"
    docs.mkdir(parents=True)
    (docs / "copyright").write_text(debian_copyright((root / "LICENSE").read_text(encoding="utf-8")), encoding="utf-8")
    binaries = stage / "usr/bin"
    binaries.mkdir(parents=True)
    (binaries / "veilbreaker").symlink_to("/opt/veilbreaker/veilbreaker")
    (binaries / "veilbreaker-desktop").symlink_to("/opt/veilbreaker/VeilbreakerDesktop")
    desktop = stage / "usr/share/applications"
    desktop.mkdir(parents=True)
    (desktop / "veilbreaker.desktop").write_text(
        "[Desktop Entry]\nType=Application\nName=Veilbreaker\nExec=/opt/veilbreaker/VeilbreakerDesktop\n"
        "Icon=/opt/veilbreaker/_internal/veilbreaker/assets/app.png\nTerminal=false\nCategories=Network;Utility;\n", encoding="utf-8")
    return stage


def build_deb(root, version):
    machine = platform.machine().lower()
    arch = {"x86_64": "amd64", "aarch64": "arm64"}.get(machine)
    if not arch or not shutil.which("dpkg-deb"):
        print("Debian packaging skipped: dpkg-deb or supported architecture unavailable.")
        return None
    with tempfile.TemporaryDirectory(prefix="veilbreaker-deb-") as folder:
        stage = stage_deb(root, version, Path(folder), arch)
        target = root / "dist" / f"Veilbreaker-{version}-{arch}.deb"
        subprocess.run(["dpkg-deb", "--root-owner-group", "--build", str(stage), str(target)], check=True)
        return target
