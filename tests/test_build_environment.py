import importlib.util
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


class BuildEnvironmentTests(unittest.TestCase):
    def load_builder(self):
        spec = importlib.util.spec_from_file_location("release_builder", Path(__file__).parents[1] / "tools" / "build_release.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_source_modules_are_isolated_and_failures_stop_the_build(self):
        module = self.load_builder()
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / 'test_a.py').touch()
            (folder / 'test_b.py').touch()
            (folder / 'notes.py').touch()
            with patch.object(module, 'run') as runner:
                names = module.run_source_tests(folder)
            self.assertEqual(names, ['test_a.py', 'test_b.py'])
            self.assertEqual(runner.call_count, 2)
            self.assertEqual([call.args[-1] for call in runner.call_args_list], names)
            self.assertTrue(all(call.kwargs['timeout'] == 180 for call in runner.call_args_list))
            with patch.object(module, 'run', side_effect=RuntimeError('failed')):
                with self.assertRaisesRegex(RuntimeError, 'failed'):
                    module.run_source_tests(folder)

    def test_windows_source_tests_measure_text_with_system_fonts(self):
        # Qt's offscreen platform finds no fonts on Windows unless pointed at them,
        # and then measures every label about twice its real width.
        module = self.load_builder()
        env = module.source_test_environment({'WINDIR': 'C:\\Windows', 'PATH': 'kept'}, windows=True)
        self.assertEqual(env['QT_QPA_FONTDIR'], 'C:\\Windows\\Fonts')
        self.assertEqual(env['PATH'], 'kept')
        env = module.source_test_environment({'SystemRoot': 'D:\\Win\\', 'WINDIR': 'C:\\Windows'}, windows=True)
        self.assertEqual(env['QT_QPA_FONTDIR'], 'D:\\Win\\Fonts')
        chosen = {'WINDIR': 'C:\\Windows', 'QT_QPA_FONTDIR': 'D:\\fonts'}
        self.assertEqual(module.source_test_environment(chosen, windows=True)['QT_QPA_FONTDIR'], 'D:\\fonts')
        self.assertNotIn('QT_QPA_FONTDIR', module.source_test_environment({'PATH': 'kept'}, windows=False))
        # Every isolated module run receives that environment.
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / 'test_a.py').touch()
            (folder / 'test_b.py').touch()
            marker = {'QT_QPA_FONTDIR': 'marker'}
            with patch.object(module, 'source_test_environment', return_value=marker), \
                    patch.object(module, 'run') as runner:
                module.run_source_tests(folder)
            self.assertEqual([call.kwargs['env'] for call in runner.call_args_list], [marker, marker])

    def test_documented_setup_installs_the_extras_ci_builds_with(self):
        # Veilbreaker.spec collects rasterio unconditionally and the release
        # build runs a terrain smoke test, so setup must install the terrain extra.
        import re
        root = Path(__file__).parents[1]
        workflow = (root / '.github/workflows/build.yml').read_text(encoding='utf-8')
        ci = set(re.search(r'pip install -e "\.\[([a-z,]+)\]"', workflow).group(1).split(','))
        self.assertIn('terrain', ci)
        for name, pattern in (('setup.ps1', r"pip install -e '\.\[([a-z,]+)\]'"),
                              ('README.md', r"pip install -e '\.\[([a-z,]+)\]'")):
            with self.subTest(file=name):
                text = (root / name).read_text(encoding='utf-8')
                for match in re.finditer(pattern, text):
                    self.assertEqual(set(match.group(1).split(',')), ci)

    def test_source_discovery_rejects_duplicate_names_and_empty_suite(self):
        module = self.load_builder()
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            with self.assertRaisesRegex(RuntimeError, 'No source test'):
                module.run_source_tests(folder)
            (folder / 'test_a.py').touch()
            nested = folder / 'nested'
            nested.mkdir()
            (nested / '__init__.py').touch()
            (nested / 'test_a.py').touch()
            with self.assertRaisesRegex(RuntimeError, 'Duplicate'):
                module.run_source_tests(folder)

    @unittest.skipUnless(os.name == "nt", "Windows dependency search")
    def test_freezer_ignores_foreign_native_runtime_paths(self):
        spec = importlib.util.spec_from_file_location("release_builder", Path(__file__).parents[1] / "tools" / "build_release.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with patch.dict(os.environ, {"PATH": "C:/foreign/bin", "QT_PLUGIN_PATH": "C:/foreign/plugins", "QT_QPA_PLATFORM_PLUGIN_PATH": "C:/foreign/qt"}):
            env = module.freezer_environment()
            self.assertNotIn("foreign", env["PATH"])
            self.assertIn(str(Path(sys.executable).parent), env["PATH"])
            self.assertNotIn("QT_PLUGIN_PATH", env)
            self.assertEqual(os.environ["PATH"], "C:/foreign/bin")
