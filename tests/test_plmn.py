import unittest
from unittest.mock import patch

from test_android_capture import fixture


class PrivateNetworkLabelTests(unittest.TestCase):
    def label(self, mcc, mnc):
        from veilbreaker.plmn import private_network_label
        return private_network_label(mcc, mnc)

    def test_test_network(self):
        self.assertEqual(self.label('001', '01'), 'test network (MCC 001)')
        self.assertEqual(self.label(1, 1), 'test network (MCC 001)')

    def test_internal_use_network(self):
        self.assertEqual(self.label('999', '99'), 'private network (MCC 999, ITU-T E.212 internal use)')

    def test_cbrs_shared_hni(self):
        for mnc in ('010', '10', 10):
            with self.subTest(mnc=mnc):
                self.assertEqual(self.label('315', mnc), 'CBRS shared HNI 315-010 (private network)')

    def test_public_networks_have_no_label(self):
        self.assertIsNone(self.label('310', '260'))
        self.assertIsNone(self.label('315', '011'))
        self.assertIsNone(self.label(None, None))
        self.assertIsNone(self.label('abc', '01'))


class PrivateNetworkMatchingTests(unittest.TestCase):
    def capture(self):
        envelope = fixture()
        obs = envelope['observations'][0]
        public = obs['cells'][0]
        public['identity']['tac'] = 42
        private = {**public, 'identity': dict(public['identity'], mcc='315', mnc='010')}
        obs['cells'] = [private, public]
        return envelope

    def test_only_private_cells_get_the_private_status(self):
        from veilbreaker import cell_matching as match
        with patch.object(match, 'active_reference', return_value={'format': 'opencellid', 'dataset_id': 'fixed'}), \
             patch.object(match, 'lookup_reference', return_value=[dict(lon=-96, lat=32)]) as lookup:
            rows = match.match_capture(self.capture(), 'unused')['rows']
        self.assertEqual(rows[0]['status'], 'private or test network')
        self.assertEqual(rows[0]['private_network'], 'CBRS shared HNI 315-010 (private network)')
        self.assertEqual(rows[0]['candidates'], [])
        self.assertEqual(rows[1]['status'], 'reference match')
        self.assertNotIn('private_network', rows[1])
        self.assertEqual(lookup.call_count, 1)

    def test_private_status_without_a_reference(self):
        from veilbreaker import cell_matching as match
        with patch.object(match, 'active_reference', return_value=None):
            rows = match.match_capture(self.capture(), 'unused')['rows']
        self.assertEqual([row['status'] for row in rows], ['private or test network', 'reference unavailable'])

    def test_cellular_report_names_the_private_network(self):
        from veilbreaker.cellular_report import build_report, report_html
        html = report_html(build_report(self.capture()))
        self.assertIn('CBRS shared HNI 315-010 (private network)', html)


if __name__ == '__main__':
    unittest.main()
