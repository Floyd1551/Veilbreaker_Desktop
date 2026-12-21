"""Repository text files must stay valid UTF-8 (two docs once contained Windows-1252 bytes)."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATTERNS = ('*.md', '*.py', '*.json', '*.yml', '*.ps1', '*.sh', '*.toml', '*.spec', '*.txt')
SKIP = {'.git', '.venv', 'build', 'dist', 'test-artifacts', '__pycache__', 'node_modules', '.gradle'}


class RepositoryTextTests(unittest.TestCase):
    def test_text_files_are_utf8(self):
        invalid, checked = [], 0
        for pattern in PATTERNS:
            for path in ROOT.rglob(pattern):
                if SKIP.intersection(path.relative_to(ROOT).parts):
                    continue
                checked += 1
                try:
                    path.read_bytes().decode('utf-8')
                except UnicodeDecodeError as exc:
                    invalid.append(f'{path.relative_to(ROOT)}: {exc}')
        self.assertGreater(checked, 100)
        self.assertEqual(invalid, [])

    def test_application_text_has_no_double_encoding(self):
        # UTF-8 read as Windows-1252, e.g. an em dash shown as "\u00e2\u20ac\u201d".
        markers = ('\u00e2\u20ac', '\u00c3\u00a2', '\u00c3\u00a9', '\u00c2\u00b0')
        found = []
        for path in (ROOT / 'src').rglob('*.py'):
            for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
                if any(marker in line for marker in markers):
                    found.append(f'{path.relative_to(ROOT)}:{number}')
        self.assertEqual(found, [])


if __name__ == '__main__':
    unittest.main()
