"""Wave 4 of the 1.0 review: documentation and release (R-1 to R-10)."""
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load_tool(name):
    sys.path.insert(0, str(ROOT / 'tools'))
    spec = importlib.util.spec_from_file_location(f'wave4_{name}', ROOT / 'tools' / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def text(path):
    return (ROOT / path).read_text(encoding='utf-8')


def markdown_files():
    """The repository's tracked Markdown, so local scratch folders are never scanned."""
    try:
        listed = subprocess.run(['git', 'ls-files', '-z', '--', '*.md'], cwd=ROOT, capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        listed = None
    if listed is not None and listed.returncode == 0:
        names = [n for n in listed.stdout.decode('utf-8').split('\0') if n]
        yield from (ROOT / n for n in sorted(names) if (ROOT / n).is_file())
        return
    skip = {'.git', '.venv', 'build', 'dist', 'test-artifacts', 'node_modules', '.gradle'}
    for path in sorted(ROOT.rglob('*.md')):
        if not skip.intersection(path.relative_to(ROOT).parts):
            yield path


class ReadmeForOnePointZero(unittest.TestCase):
    """R-1: the README describes the current app and how to install it."""

    def setUp(self):
        self.readme = text('README.md')

    def test_names_the_seven_current_workspaces(self):
        for name in ('Overview', 'Investigate', 'Evidence', 'Surveys', 'Configuration', 'Tools', 'Settings'):
            self.assertIn(f'**{name}**', self.readme)

    def test_does_not_name_pages_that_no_longer_exist(self):
        for old in ('Tools & readiness', '**Diagnostics', 'Diagnostics →', 'In Desktop Diagnostics', 'Site surveys page'):
            self.assertNotIn(old, self.readme)

    def test_release_history_moved_to_the_changelog(self):
        self.assertIsNone(re.search(r'^#+ .*\b0\.(1\d|2\d)\.\d+rc\d', self.readme, re.M))
        changelog = text('docs/history/CHANGELOG.md')
        for version in ('0.10.1rc1', '0.19.0rc1', '0.29.0rc1'):
            self.assertIn(version, changelog)
        self.assertIn('docs/history/CHANGELOG.md', self.readme)

    def test_has_end_user_install_and_uninstall_steps(self):
        for phrase in ('SmartScreen', 'More info', 'Run anyway', 'Installed apps',
                       'sudo apt install ./', 'sudo apt remove veilbreaker-desktop', 'uninstall-linux.sh'):
            self.assertIn(phrase, self.readme)

    def test_has_a_licence_section(self):
        self.assertRegex(self.readme, r'(?m)^## Licen[cs]e')
        section = self.readme.split('## Licence', 1)[1]
        self.assertIn('Jesse C. Floyd', section)
        self.assertIn('LICENSE', section)
        self.assertIn('THIRD-PARTY-NOTICES.txt', section)

    def test_version_lines_follow_the_package_version(self):
        from veilbreaker import __version__
        for version in re.findall(r'\b\d+\.\d+\.\d+(?:rc\d+)?\b', self.readme.split('\n## ', 1)[0]):
            self.assertEqual(version, __version__)


class RootDocumentsAreCurrent(unittest.TestCase):
    """R-2: the root snapshots carry today's counts, not the 2026-12-20 ones."""

    def test_counts_match_the_code(self):
        from veilbreaker.references import ARTICLES
        state = text('PROJECT_STATE.md')
        self.assertIn(f'{len(ARTICLES)} articles', state)
        for stale in ('794', '831', '1,518'):
            self.assertNotIn(f'{stale} tests', state)

    def test_root_documents_name_this_branch_state_not_the_old_snapshot(self):
        self.assertNotIn('2026-12-20 handoff task is documentation and verification only', text('PROJECT_STATE.md'))


class ReleaseBuildRecordsItsSource(unittest.TestCase):
    """R-3: the manifest names its commit, versions must agree, and tags make draft releases."""

    def setUp(self):
        self.builder = load_tool('build_release')

    def test_source_state_names_the_commit_and_whether_it_was_clean(self):
        state = self.builder.source_state(ROOT)
        head = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        self.assertEqual(state['commit'], head)
        self.assertIsInstance(state['clean'], bool)

    def test_source_state_outside_git_is_unknown_not_invented(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(self.builder.source_state(Path(folder)), {'commit': None, 'clean': None})

    def test_version_mismatch_stops_the_build(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'pyproject.toml').write_text('[project]\nversion = "9.9.9"\n', encoding='utf-8')
            with self.assertRaisesRegex(RuntimeError, '9.9.9'):
                self.builder.check_version(root, '0.77.0rc1')
        self.builder.check_version(ROOT, self.builder.__version__)

    def test_release_tag_must_match_the_version(self):
        self.builder.check_release_tag('v1.0.0', '1.0.0')
        self.builder.check_release_tag('', '1.0.0')
        with self.assertRaisesRegex(RuntimeError, 'v1.0.1'):
            self.builder.check_release_tag('v1.0.1', '1.0.0')

    def test_tag_builds_make_a_draft_release_with_hashes(self):
        workflow = text('.github/workflows/build.yml')
        self.assertIn("tags: ['v*']", workflow)
        self.assertIn('gh release create', workflow)
        self.assertIn('--draft', workflow)
        self.assertIn('SHA256SUMS', workflow)
        self.assertIn('VEILBREAKER_RELEASE_TAG', workflow)

    def test_lock_files_pin_every_declared_dependency(self):
        project = tomllib.loads(text('pyproject.toml'))['project']
        declared = list(project['dependencies'])
        for extra in project['optional-dependencies'].values():
            declared += extra
        for name in ('windows', 'linux'):
            with self.subTest(lock=name):
                lines = [line for line in text(f'requirements/lock-{name}.txt').splitlines()
                         if line and not line.startswith('#')]
                pins = {}
                for line in lines:
                    self.assertRegex(line, r'^[A-Za-z0-9_.-]+==\S+$')
                    package, version = line.split('==')
                    pins[re.sub(r'[-_.]+', '-', package).lower()] = version
                for requirement in declared:
                    package, version = requirement.split('==')
                    self.assertEqual(pins.get(re.sub(r'[-_.]+', '-', package).lower()), version, requirement)
        self.assertIn('winrt-runtime', text('requirements/lock-windows.txt'))
        self.assertIn('dbus-fast', text('requirements/lock-linux.txt'))
        self.assertFalse((ROOT / 'requirements-build-windows.txt').exists())

    def test_ci_and_setup_install_against_the_locks(self):
        self.assertIn('-c requirements/lock-windows.txt', text('setup.ps1'))
        workflow = text('.github/workflows/build.yml')
        self.assertIn('requirements/lock-', workflow)


class HackrfWordingIsGeneric(unittest.TestCase):
    """R-4: guides and articles cover every supported receiver."""

    def test_wireless_survey_guide_names_all_receivers(self):
        guide = text('docs/wireless-survey.md')
        self.assertNotIn('receive-only HackRF sweeps', guide)
        self.assertNotIn('needs a HackRF and its host tools', guide)
        for tool in ('hackrf_sweep', 'soapy_power', 'rtl_power'):
            self.assertIn(tool, guide)

    def test_sdr_not_found_article_covers_every_receiver(self):
        from veilbreaker.references import ARTICLES
        article = next(a for a in ARTICLES if a.slug == 'troubleshooting-sdr-not-found')
        for word in ('SoapySDR', 'RTL-SDR', 'soapy_power', 'rtl_test'):
            self.assertIn(word, article.body)

    def test_site_checklist_names_spectrum_receivers(self):
        from veilbreaker.references import ARTICLES
        for article in ARTICLES:
            self.assertNotIn('(Network, Cellular, Starlink, HackRF)', article.body, article.slug)


class QualificationIndex(unittest.TestCase):
    """R-5: the index counts the real steps and the sections are numbered in order."""

    def test_index_step_count_matches_the_protocol(self):
        protocol = text('docs/qualification/field-acceptance-protocol-1.0.md')
        steps = len(re.findall(r'^\| ([A-Z]{2,3}-\d+) \|', protocol, re.M))
        self.assertIn(f'with {steps} numbered steps', text('docs/qualification/README.md'))

    def test_protocol_sections_are_numbered_without_gaps(self):
        protocol = text('docs/qualification/field-acceptance-protocol-1.0.md')
        numbers = [int(n) for n in re.findall(r'^## (\d+)\. ', protocol, re.M)]
        self.assertEqual(numbers, list(range(len(numbers))))


class EveryRelativeLinkResolves(unittest.TestCase):
    """R-5, R-8: moving the history must not leave broken links."""

    def test_markdown_links(self):
        broken = []
        for path in markdown_files():
            body = re.sub(r'```.*?```', '', path.read_text(encoding='utf-8', errors='replace'), flags=re.S)
            body = re.sub(r'`[^`\n]*`', '', body)
            for link in re.findall(r'\]\(([^)\s]+)\)', body):
                target = link.split('#', 1)[0]
                if not target or re.match(r'[a-z][a-z0-9+.-]*:', target):
                    continue
                if not (path.parent / target).exists():
                    broken.append(f'{path.relative_to(ROOT)} -> {link}')
        self.assertEqual(broken, [])


class LicensingRecord(unittest.TestCase):
    """R-6: closed items read as closed, and the notices docstring lists every extra."""

    def test_done_items_are_marked_done(self):
        record = text('docs/qualification/third-party-licensing-2026-12-22.md')
        self.assertNotIn('the repository has no licence file for Veilbreaker itself', record)
        self.assertIn('FreeXL', record)
        self.assertIn('owner decision', record.lower())

    def test_notices_docstring_names_the_bluetooth_extra(self):
        notices = load_tool('third_party_notices')
        self.assertIn('desktop,terrain,bluetooth', notices.__doc__)


def can_create_symlinks():
    with tempfile.TemporaryDirectory() as folder:
        try:
            (Path(folder) / 'link').symlink_to(Path(folder) / 'target')
        except OSError:
            return False
    return True


class WindowsAndDebianMetadata(unittest.TestCase):
    """R-7: the EXEs carry a version resource and the .deb has a copyright file."""

    def test_numeric_windows_version(self):
        info = load_tool('make_version_info')
        self.assertEqual(info.numeric_version('0.77.0rc1'), (0, 77, 0, 0))
        self.assertEqual(info.numeric_version('1.0.0'), (1, 0, 0, 0))
        with self.assertRaises(ValueError):
            info.numeric_version('one')

    def test_version_resource_text(self):
        info = load_tool('make_version_info')
        resource = info.version_info_text('1.0.0', 'VeilbreakerDesktop.exe')
        for part in ("filevers=(1, 0, 0, 0)", "StringStruct('ProductVersion', '1.0.0')",
                     "StringStruct('CompanyName', 'Jesse C. Floyd')", "StringStruct('OriginalFilename', 'VeilbreakerDesktop.exe')",
                     'LegalCopyright', "StringStruct('ProductName', 'Veilbreaker')"):
            self.assertIn(part, resource)

    def test_spec_uses_the_version_resource_on_windows(self):
        spec = text('Veilbreaker.spec')
        self.assertIn('version=', spec)
        self.assertIn('make_version_info', text('tools/build_release.py'))
        self.assertIn('VersionInfo', text('tools/test-installer.ps1'))

    def test_debian_package_has_a_copyright_file(self):
        if not can_create_symlinks():
            # The .deb is staged on Linux; Windows needs Developer Mode or administrator
            # rights to create the /usr/bin links. Both CI runners can, so it still runs there.
            self.skipTest('This account cannot create symbolic links, which the .deb staging needs.')
        linux = load_tool('build_linux')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / 'repo'
            (root / 'dist/Veilbreaker').mkdir(parents=True)
            (root / 'dist/Veilbreaker/veilbreaker').write_text('', encoding='utf-8')
            (root / 'LICENSE').write_text((ROOT / 'LICENSE').read_text(encoding='utf-8'), encoding='utf-8')
            stage = Path(folder) / 'stage'
            linux.stage_deb(root, '1.0.0', stage, 'amd64')
            copyright_file = stage / 'usr/share/doc/veilbreaker-desktop/copyright'
            body = copyright_file.read_text(encoding='utf-8')
            self.assertTrue(body.startswith('Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/'))
            self.assertIn('Copyright: 2026 Jesse C. Floyd', body)
            self.assertIn('License: proprietary', body)
            self.assertIn('THIRD-PARTY-NOTICES.txt', body)
            self.assertIn('Version: 1.0.0', (stage / 'DEBIAN/control').read_text(encoding='utf-8'))


class OldDocumentsMoved(unittest.TestCase):
    """R-8: release notes and dated audits live in docs/history."""

    def test_old_release_notes_and_audits_moved(self):
        for name in ('RELEASE_NOTES_0.19.0rc1.md', 'release-0.35.0rc1.md', 'release-0.43.0rc1.md',
                     'GUI_POLISH_AUDIT.md', 'PROJECT_RECONSTRUCTION.md', 'PROJECT_INVENTORY.md'):
            with self.subTest(name=name):
                self.assertFalse((ROOT / 'docs' / name).exists())
                self.assertTrue((ROOT / 'docs/history' / name).exists())

    def test_android_guide_names_current_pages(self):
        guide = text('docs/android-companion-install.md')
        self.assertNotIn('Desktop Diagnostics', guide)
        self.assertIn('Investigate', guide)

    def test_android_readme_names_the_built_version(self):
        gradle = text('android-companion/app/build.gradle.kts')
        version = re.search(r'versionName = "([^"]+)"', gradle).group(1)
        self.assertIn(version, text('android-companion/README.md').splitlines()[0])


class RepositoryHygiene(unittest.TestCase):
    """R-9: ignore local tool state and give CI least privilege."""

    def test_gitignore_covers_local_state(self):
        ignored = text('.gitignore').splitlines()
        for entry in ('.idea/', '.vscode/', 'venv/', '*.log', 'installer/.validation.iss'):
            self.assertIn(entry, ignored)

    def test_ci_defaults_to_read_only_permissions(self):
        workflow = text('.github/workflows/build.yml')
        self.assertRegex(workflow, r'(?m)^permissions:\n  contents: read$')
        # Only the release job may write, and only to create a draft release.
        self.assertEqual(workflow.count('contents: write'), 1)


class OnePointZeroNotesAndInputs(unittest.TestCase):
    """R-10: draft 1.0.0 notes exist, and offline inputs are found, not hard-coded."""

    def test_release_notes_draft(self):
        notes = text('docs/release-notes-1.0.0.md')
        for phrase in ('field-qualified', 'Veilbreaker Mobile', 'OpenCellID', '310', 'Known limits'):
            self.assertIn(phrase, notes)

    def test_offline_inputs_choose_the_newest_staged_set(self):
        builder = load_tool('build_release')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'map-packs').mkdir()
            (root / 'offline-input').mkdir()
            self.assertEqual(builder.offline_inputs(root), {'map': None, 'map_sidecar': None, 'fcc': None, 'fcc_sidecar': None})
            for stamp in ('20261019', '20270301'):
                (root / f'map-packs/CONUS-overview-{stamp}.pmtiles').write_bytes(b'x')
            (root / 'map-packs/CONUS-overview-20261019.json').write_text('{}', encoding='utf-8')
            (root / 'offline-input/fcc-r_tower-20261025.zip').write_bytes(b'x')
            (root / 'offline-input/fcc-r_tower-20261025.json').write_text('{}', encoding='utf-8')
            found = builder.offline_inputs(root)
            # The 2027 map has no sidecar, so the newest complete pair is used.
            self.assertEqual(found['map'].name, 'CONUS-overview-20261019.pmtiles')
            self.assertEqual(found['map_sidecar'].name, 'CONUS-overview-20261019.json')
            self.assertEqual(found['fcc'].name, 'fcc-r_tower-20261025.zip')
        self.assertNotIn('20261019', text('tools/build_release.py'))
        self.assertNotIn('20261025', text('tools/build_release.py'))


if __name__ == '__main__':
    unittest.main()
