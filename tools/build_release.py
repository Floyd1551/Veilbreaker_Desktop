"""Build and smoke-test on the target OS. Does not publish releases."""
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT / "src"))
from veilbreaker import __version__


def run(*args, **kwargs):
    return subprocess.run(list(map(str, args)), check=True, **kwargs)


def source_test_modules(test_root):
    """Enumerate the same importable test files as unittest discovery."""
    root = Path(test_root)
    if not root.is_dir():
        raise RuntimeError('Source test directory is missing.')
    names = []
    def raise_walk_error(error):
        raise error
    for folder, directories, files in os.walk(root, onerror=raise_walk_error):
        # unittest recurses only into Python packages.
        directories[:] = sorted(name for name in directories if (Path(folder) / name / '__init__.py').is_file())
        names.extend(name for name in files if name.startswith('test') and name.endswith('.py')
                     and name[:-3].isidentifier())
    if not names:
        raise RuntimeError('No source test modules were discovered.')
    if len(names) != len(set(names)):
        raise RuntimeError('Duplicate source test filenames cannot be isolated safely.')
    return sorted(names)


def source_test_environment(environ=None, windows=None):
    env = dict(os.environ if environ is None else environ)
    if os.name == "nt" if windows is None else windows:
        # Qt's offscreen platform finds no fonts on Windows unless pointed at
        # them, and then measures text about twice its real width.
        root = env.get("SystemRoot", env.get("WINDIR", "C:\\Windows")).rstrip("\\/")
        env.setdefault("QT_QPA_FONTDIR", root + "\\Fonts")
    return env


# The guides an installed copy carries. Planning, handoff, agent and audit material stays in
# the repository: it is internal and can name people, machines and private decisions.
USER_DOCS = (
    "android-companion-install.md", "band-reference.md", "cell-references-and-terrain.md",
    "existing-diagnostics-in-surveys.md", "field-areas.md", "field-planning-tools.md", "field-workflows.md",
    "gps.md", "hardware-roadmap.md", "hardware-support.md", "manual-survey-placement.md",
    "offline-deployment-data.md", "offline-maps.md", "radar-and-instruments.md", "receivers.md",
    "regional-data-packs.md", "rf-field-calculators.md", "survey-calculations.md", "survey-cell-groups.md",
    "survey-observations.md", "wireless-survey.md",
    "qualification/field-acceptance-protocol-1.0.md", "qualification/modem-at-formats-2026-12-25.md",
)


def source_state(root: Path) -> dict:
    """The commit a build came from and whether the checkout had local changes.

    Outside a Git checkout, or without git, both are None: unknown, not assumed clean."""
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, timeout=30)
        status = subprocess.run(["git", "status", "--porcelain"], cwd=root, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return {"commit": None, "clean": None}
    if commit.returncode or status.returncode:
        return {"commit": None, "clean": None}
    return {"commit": commit.stdout.strip(), "clean": not status.stdout.strip()}


def check_version(root: Path, version: str) -> None:
    """Stop the build when pyproject.toml and the package disagree about the version."""
    import tomllib
    declared = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    if declared != version:
        raise RuntimeError(f"pyproject.toml says {declared} but veilbreaker.__version__ is {version}.")


def check_release_tag(tag: str, version: str) -> None:
    """A tagged release build must be tagged v<version>. An untagged build passes."""
    if tag and tag != f"v{version}":
        raise RuntimeError(f"Release tag {tag} does not match version {version} (expected v{version}).")


def _newest_with_sidecar(folder: Path, pattern: str):
    for path in sorted(folder.glob(pattern), reverse=True):
        sidecar = path.with_suffix(".json")
        if sidecar.is_file():
            return path, sidecar
    return None, None


def offline_inputs(root: Path) -> dict:
    """The newest staged CONUS map and FCC archive that each have their JSON sidecar.

    Staged names carry the snapshot date (CONUS-overview-YYYYMMDD.pmtiles,
    fcc-r_tower-YYYYMMDD.zip), so the newest sorts last."""
    map_file, map_sidecar = _newest_with_sidecar(root / "map-packs", "CONUS-overview-*.pmtiles")
    fcc_file, fcc_sidecar = _newest_with_sidecar(root / "offline-input", "fcc-r_tower-*.zip")
    return {"map": map_file, "map_sidecar": map_sidecar, "fcc": fcc_file, "fcc_sidecar": fcc_sidecar}


def copy_user_docs(root: Path, bundle: Path) -> None:
    for name in USER_DOCS:
        source = root / "docs" / name
        if not source.is_file():
            raise RuntimeError(f"User guide missing from docs: {name}")
        target = bundle / "docs" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)


def run_source_tests(test_root):
    """Isolate modules so Qt state cannot leak between independent suites."""
    discover = ("import sys, unittest; "
                "suite = unittest.defaultTestLoader.discover(sys.argv[1], pattern=sys.argv[2]); "
                "count = suite.countTestCases(); "
                "result = unittest.TextTestRunner(verbosity=2).run(suite); "
                "sys.exit(0 if count and result.wasSuccessful() else 1)")
    names = source_test_modules(test_root)
    env = source_test_environment()
    for name in names:
        print(f'Source tests: {name}', flush=True)
        run(sys.executable, '-c', discover, test_root, name, timeout=180, env=env)
    if source_test_modules(test_root) != names:
        raise RuntimeError('Source test modules changed during the release check.')
    return names


def freezer_environment():
    env = os.environ.copy()
    if os.name == "nt":
        # Native dependency discovery must not collect unrelated application DLLs
        # from PATH (for example an incompatible ICU from a PDF tool runtime).
        windows = Path(env.get("SystemRoot", env.get("WINDIR", "C:/Windows")))
        env["PATH"] = os.pathsep.join(str(p) for p in (
            Path(sys.executable).parent, Path(sys.base_prefix), windows / "System32", windows))
        for key in ("QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH"):
            env.pop(key, None)
    return env


def main():
    skip_tests = "--skip-tests" in sys.argv
    check_version(ROOT, __version__)
    check_release_tag(os.environ.get("VEILBREAKER_RELEASE_TAG", ""), __version__)
    source = source_state(ROOT)
    source_modules = []
    if not skip_tests:
        source_modules = run_source_tests(ROOT / 'tests')
    run(sys.executable, "tools/make_icon.py")
    run(sys.executable, "tools/make_version_info.py", ROOT / "build/version-info")
    run(sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "Veilbreaker.spec", env=freezer_environment())
    bundle = ROOT / "dist/Veilbreaker"
    exe = bundle / ("veilbreaker.exe" if os.name == "nt" else "veilbreaker")
    gui = bundle / ("VeilbreakerDesktop.exe" if os.name == "nt" else "VeilbreakerDesktop")
    if not skip_tests:
        run(exe, "--version", timeout=30)
        run(exe, "selftest", timeout=60)
        run(exe, "--terrain-smoke", ROOT / "test-artifacts/packaged-terrain", timeout=90)
        # Test real frozen worker dispatch and Unicode data paths, without contacting hardware.
        with tempfile.TemporaryDirectory(prefix="veilbreaker-frozen-") as temp:
            folder = Path(temp)
            request = folder / "request.json"
            response = folder / "result.json"
            request.write_text(json.dumps({"action": "analyze", "config": {"data_dir": str(folder / "Büro"), "site_id": "東京"},
                                           "input": str(ROOT / "examples/cellular-degraded.json")}), encoding="utf-8")
            worker = run(exe, "--desktop-job", request, response, timeout=60, capture_output=True, text=True)
            result = json.loads(response.read_text(encoding="utf-8"))
            if not result.get("ok") or not Path(result["result"]["evidence_zip"]).exists():
                raise RuntimeError("Frozen analysis worker failed")
            events = [json.loads(line) for line in worker.stdout.splitlines()]
            if [event.get("status") for event in events] != ["running", "collected"]:
                raise RuntimeError("Frozen worker collection progress failed")
            if result["result"]["collection"]["metric_sources"].get("rsrp") != ["imported_metrics"]:
                raise RuntimeError("Frozen worker import provenance failed")
            run(exe, "verify", result["result"]["evidence_zip"], timeout=30)
        run(exe, "--gui-smoke", ROOT / "test-artifacts/packaged-gui-console", timeout=60)
        run(gui, "--smoke-test", ROOT / "test-artifacts/packaged-gui", timeout=60)
        report = json.loads((ROOT / "test-artifacts/packaged-gui/gui-smoke.json").read_text(encoding="utf-8"))
        if not report.get("passed") or report["version"] != __version__:
            raise RuntimeError("Packaged GUI smoke failed")
        try:
            run(gui, "--map-smoke", ROOT / "test-artifacts/packaged-map", timeout=90)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            # The Windows GUI executable has no console. Retain its actual
            # renderer results in CI logs before propagating the failure.
            diagnostic = ROOT / "test-artifacts/packaged-map/map-smoke.json"
            if diagnostic.exists():
                print(diagnostic.read_text(encoding="utf-8"), flush=True)
            raise
        map_report = json.loads((ROOT / "test-artifacts/packaged-map/map-smoke.json").read_text(encoding="utf-8"))
        if not map_report.get("passed"):
            raise RuntimeError("Packaged map rendering/selection/offline checks failed")
    # Notices for every bundled package, the Python runtime, Qt and the wheels' native libraries.
    # Stops the build if a vendored library is not identified.
    from third_party_notices import write_notices
    notice = write_notices(bundle)
    if "PySide6 " not in notice.read_text(encoding="utf-8"):
        raise RuntimeError("Third-party notices are incomplete")
    shutil.copy2(ROOT / "README.md", bundle / "README.md")
    shutil.copy2(ROOT / "LICENSE", bundle / "LICENSE.txt")
    copy_user_docs(ROOT, bundle)
    offline_manifest = None
    staged = offline_inputs(ROOT)
    map_file, map_sidecar = staged["map"], staged["map_sidecar"]
    # Every OpenCellID country export staged as offline-input/<MCC>.csv[.gz] with <MCC>.json.
    from prepare_offline_data import cell_exports
    exports = cell_exports(ROOT / "offline-input")
    fcc_file, fcc_metadata = staged["fcc"], staged["fcc_sidecar"]
    if exports and map_file:
        from prepare_offline_data import combine_cell_exports, prepare
        fcc_options = {}
        if fcc_file:
            fcc_info = json.loads(fcc_metadata.read_text(encoding="utf-8-sig"))
            from prepare_offline_data import _hash
            if fcc_info.get('sha256') != _hash(fcc_file):
                raise ValueError('FCC archive checksum does not match its sidecar.')
            fcc_options = dict(fcc_archive=fcc_file, fcc_date=fcc_info.get('date'))
        elif os.environ.get("VEILBREAKER_OFFLINE_DATA_REQUIRED") == "1":
            raise RuntimeError('FCC archive and checksum/date sidecar must be staged for this build.')
        with tempfile.TemporaryDirectory(prefix="veilbreaker-cells-") as work:
            cell_file, cell_metadata, cell_inputs = combine_cell_exports(exports, work)
            offline_manifest = prepare(map_file, map_sidecar, cell_file, bundle / "offline-data", cell_metadata,
                                       cell_inputs=cell_inputs, **fcc_options)
        if not skip_tests:
            run(gui, "--map-smoke", ROOT / "test-artifacts/packaged-real-map",
                bundle / "offline-data/maps/CONUS-overview.pmtiles", timeout=120)
            real_report = json.loads((ROOT / "test-artifacts/packaged-real-map/map-smoke.json").read_text(encoding="utf-8"))
            if not real_report.get("passed"):
                raise RuntimeError("Packaged CONUS map smoke failed")
    elif os.environ.get("VEILBREAKER_OFFLINE_DATA_REQUIRED") == "1":
        raise RuntimeError("Offline map, sidecar, cell export and metadata must all be staged for this build.")
    else:
        print("Optional offline deployment data not included: stage the map, cell export and metadata.", flush=True)
    if os.name != "nt":
        (bundle / "installer").mkdir(exist_ok=True)
        shutil.copy2(ROOT / "installer/install-linux.sh", bundle / "installer/install-linux.sh")
        shutil.copy2(ROOT / "installer/uninstall-linux.sh", bundle / "installer/uninstall-linux.sh")
    manifest = {"version": __version__, "source": source, "python": platform.python_version(), "platform": platform.platform(),
                "packages": {d.metadata["Name"]: d.version for d in importlib.metadata.distributions()},
                "passed": not skip_tests, "tests_skipped": skip_tests, "offline_data": offline_manifest,
                "source_test_modules": source_modules,
                "checks": [] if skip_tests else ["source tests", "frozen CLI selftest", "frozen Unicode analysis worker", "frozen GUI seven pages", "frozen offline map rendering and selection", "frozen terrain raster projection and profile"] + (["frozen CONUS map rendering"] if offline_manifest else [])}
    (bundle / "build-manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    name = f"Veilbreaker-{__version__}-{platform.system().lower()}-{platform.machine().lower()}"
    archive = Path(shutil.make_archive(str(ROOT / "dist" / name), "zip" if os.name == "nt" else "gztar", ROOT / "dist", "Veilbreaker"))
    archive.with_name(archive.name + ".sha256").write_text(hashlib.sha256(archive.read_bytes()).hexdigest() + "  " + archive.name + "\n", encoding="ascii")
    if sys.platform == "linux":
        from test_linux_install import test_install
        if not skip_tests:
            test_install(ROOT)
        from build_linux import build_deb
        deb = build_deb(ROOT, __version__)
        if deb:
            deb.with_name(deb.name + ".sha256").write_text(hashlib.sha256(deb.read_bytes()).hexdigest() + "  " + deb.name + "\n", encoding="ascii")
    print(f"{'Built (tests skipped)' if skip_tests else 'Verified release'}: {archive}")


if __name__ == "__main__":
    main()
