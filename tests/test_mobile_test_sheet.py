"""Mobile 1.0.0: the phone test sheet covers each area, and the upgrade steps are written down."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SECTIONS = (
    'Install and restore', 'Home', 'Analyze', 'Survey and a short walk', 'Tools', 'Projects',
    'Desktop import into 1.1.0', 'Large text', 'TalkBack', 'Colour', 'Large export', 'Battery and real telemetry',
)


class MobileTestSheetTests(unittest.TestCase):
    def test_sections_present(self):
        sheet = (ROOT / 'docs/qualification/mobile-1.0-test-sheet.md').read_text(encoding='utf-8')
        headings = {line.lstrip('#').strip() for line in sheet.splitlines() if line.startswith('## ')}
        for section in SECTIONS:
            self.assertIn(section, headings)
        self.assertIn('| Step | Expected | Pass/Fail | Notes |', sheet)
        guide = (ROOT / 'docs/android-mobile-unification.md').read_text(encoding='utf-8')
        self.assertIn('## Upgrading to Mobile 1.0.0', guide)
        self.assertIn('Export everything', guide.split('## Upgrading to Mobile 1.0.0', 1)[1])

    def test_qualification_index_lists_the_sheet(self):
        index = (ROOT / 'docs/qualification/README.md').read_text(encoding='utf-8')
        self.assertIn('mobile-1.0-test-sheet.md', index)


if __name__ == '__main__':
    unittest.main()
