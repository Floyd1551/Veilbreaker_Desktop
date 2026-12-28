"""Mobile 1.0.0 release configuration: version, external signing and ignored key files."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GRADLE = ROOT / 'android-companion' / 'app' / 'build.gradle.kts'


class AndroidReleaseConfigTests(unittest.TestCase):
    def test_release_version(self):
        text = GRADLE.read_text(encoding='utf-8')
        self.assertRegex(text, r'\bversionCode = 100\b')
        self.assertIn('versionName = "1.0.0"', text)

    def test_signing_reads_external_properties(self):
        text = GRADLE.read_text(encoding='utf-8')
        self.assertIn('VEILBREAKER_SIGNING_PROPERTIES', text)
        self.assertIn('.veilbreaker-signing', text)
        self.assertIn('Release signing properties are incomplete: missing', text)
        # Passwords come from the properties file outside the repository, never from the build file.
        self.assertIsNone(re.search(r'(store|key)Password\s*=\s*"', text))

    def test_secrets_are_ignored(self):
        lines = {line.strip() for line in (ROOT / '.gitignore').read_text(encoding='utf-8').splitlines()}
        for pattern in ('*.jks', '*.keystore', '*.p12', 'signing.properties'):
            self.assertIn(pattern, lines)


if __name__ == '__main__':
    unittest.main()
