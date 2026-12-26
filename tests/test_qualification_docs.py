import re
import unittest
from pathlib import Path

ROOT = Path(__file__).parents[1] / 'docs' / 'qualification'


class FieldAcceptanceDocsTests(unittest.TestCase):
    def test_results_sheet_has_a_row_for_every_protocol_step(self):
        protocol = (ROOT / 'field-acceptance-protocol-1.0.md').read_text(encoding='utf-8')
        sheet = (ROOT / 'field-acceptance-results-template.md').read_text(encoding='utf-8')
        planned = re.findall(r'^\| ([A-Z]{2,3}-\d+) \|', protocol, re.M)
        recorded = re.findall(r'^\| ([A-Z]{2,3}-\d+) \|', sheet, re.M)
        self.assertGreater(len(planned), 40)
        self.assertEqual(len(planned), len(set(planned)), 'duplicate step IDs in the protocol')
        self.assertEqual(recorded, planned)

    def test_sheet_records_observations_not_expectations(self):
        sheet = (ROOT / 'field-acceptance-results-template.md').read_text(encoding='utf-8')
        self.assertNotIn('Expected', sheet)
        self.assertIn('| ID | Result | Observed', sheet)


if __name__ == '__main__':
    unittest.main()
