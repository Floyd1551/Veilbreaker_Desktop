"""The modem compatibility matrix must separate implemented support from physical qualification."""
import contextlib
import io
import json
import unittest

from veilbreaker import core


def run_cli(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = core.main(list(argv))
    return code, out.getvalue()


class ModemMatrixTests(unittest.TestCase):
    def test_every_row_states_physical_qualification(self):
        for row in core.CellularModemCollector.compatibility_matrix():
            self.assertIn(row['qualification'], (core.MODEM_NOT_QUALIFIED, core.MODEM_ADAPTER_DEFINED), row)

    def test_existing_keys_and_values_are_preserved(self):
        rows = {row['driver']: row for row in core.CellularModemCollector.compatibility_matrix()}
        self.assertEqual(rows['sierra_em9']['depth'], 'native/deep')
        self.assertEqual(rows['quectel_rm5xx']['transport'], 'AT serial')
        for row in rows.values():
            self.assertTrue({'family', 'driver', 'depth', 'transport'} <= set(row))

    def test_json_output_includes_qualification(self):
        code, text = run_cli('modem', 'drivers', '--json')
        self.assertEqual(code, 0)
        rows = json.loads(text)
        self.assertTrue(rows and all('qualification' in row for row in rows))

    def test_text_output_explains_driver_support_is_not_qualification(self):
        code, text = run_cli('modem', 'drivers')
        self.assertEqual(code, 0)
        self.assertIn('QUALIFICATION', text)
        self.assertIn(core.MODEM_NOT_QUALIFIED, text)
        self.assertIn(core.MODEM_MATRIX_NOTE, text)
        self.assertIn('physical', core.MODEM_MATRIX_NOTE)


if __name__ == '__main__':
    unittest.main()
