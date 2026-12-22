"""Reinstalling over an older version must not keep its bundled data.

Both installers copy the new release over the old program folder, which
keeps files the new release no longer contains. Older bundled snapshots then
sit beside the current one (seen on a real 0.68.0rc1 -> 0.77.0rc1 upgrade).
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).parents[1]


class WindowsInstallerTests(unittest.TestCase):
    def test_setup_removes_previous_bundled_data_before_copying(self):
        script = (ROOT / 'installer/Veilbreaker.iss').read_text(encoding='utf-8')
        section = re.search(r'^\[InstallDelete\]\s*\n(.*?)(?=^\[|\Z)', script, re.M | re.S)
        self.assertIsNotNone(section, 'installer has no [InstallDelete] section')
        entries = [line.strip() for line in section.group(1).splitlines() if line.strip() and not line.startswith(';')]
        self.assertEqual(entries, ['Type: filesandordirs; Name: "{app}\\offline-data"'])


@unittest.skipIf(os.name == 'nt' or shutil.which('sh') is None, 'needs a POSIX shell')
class LinuxArchiveInstallerTests(unittest.TestCase):
    def make_release(self, folder, snapshot):
        bundle = folder / 'release'
        (bundle / 'installer').mkdir(parents=True)
        shutil.copy2(ROOT / 'installer/install-linux.sh', bundle / 'installer/install-linux.sh')
        for name in ('VeilbreakerDesktop', 'veilbreaker'):
            (bundle / name).write_text('#!/bin/sh\n', encoding='utf-8')
            (bundle / name).chmod(0o755)
        (bundle / 'build-manifest.json').write_text('{}', encoding='utf-8')
        current = bundle / 'offline-data/cell-reference' / snapshot
        current.mkdir(parents=True)
        (current / 'cells.sqlite').write_bytes(b'current')
        return bundle

    def test_reinstall_replaces_bundled_data_and_keeps_other_files(self):
        with tempfile.TemporaryDirectory() as name:
            home = Path(name)
            env = dict(os.environ, HOME=str(home), XDG_DATA_HOME=str(home / 'data'))
            prefix = home / 'data/veilbreaker-app'
            stale = prefix / 'offline-data/cell-reference' / ('a' * 32)
            stale.mkdir(parents=True)
            (stale / 'cells.sqlite').write_bytes(b'old build')
            (prefix / 'build-manifest.json').write_text('{}', encoding='utf-8')
            (prefix / 'my-export.zip').write_bytes(b'operator file')
            bundle = self.make_release(home, 'b' * 32)
            subprocess.run(['sh', str(bundle / 'installer/install-linux.sh')], env=env, check=True,
                           capture_output=True)
            snapshots = sorted(p.name for p in (prefix / 'offline-data/cell-reference').iterdir())
            self.assertEqual(snapshots, ['b' * 32])
            self.assertEqual((prefix / 'my-export.zip').read_bytes(), b'operator file')

    def test_unrecognized_folder_is_still_refused_untouched(self):
        with tempfile.TemporaryDirectory() as name:
            home = Path(name)
            env = dict(os.environ, HOME=str(home), XDG_DATA_HOME=str(home / 'data'))
            prefix = home / 'data/veilbreaker-app'
            keep = prefix / 'offline-data/keep.txt'
            keep.parent.mkdir(parents=True)
            keep.write_text('not ours', encoding='utf-8')
            bundle = self.make_release(home, 'b' * 32)
            result = subprocess.run(['sh', str(bundle / 'installer/install-linux.sh')], env=env,
                                    capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(keep.read_text(encoding='utf-8'), 'not ours')


if __name__ == '__main__':
    unittest.main()
