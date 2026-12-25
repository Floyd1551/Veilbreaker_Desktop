"""Vendor AT parsers against the vendor manuals' own examples (docs/qualification/modem-at-formats-2026-12-25.md)."""
import unittest
from pathlib import Path

from veilbreaker import core

FIXTURES = Path(__file__).parent / 'fixtures' / 'modems'
READ_FORMS = {'AT#RFSTS', 'AT^SMONI', 'AT+QENG="servingcell"', 'AT+QENG="neighbourcell"'}


def responses(name, model):
    lines = [line for line in (FIXTURES / f'{name}.txt').read_text(encoding='utf-8').splitlines() if not line.startswith('# ')]
    vendor, model_name = model.split(' ', 1)
    return {lines[0]: '\r\n'.join(lines) + '\r\n', 'AT+GMI': f'{vendor}\r\nOK\r\n', 'AT+GMM': f'{model_name}\r\nOK\r\n',
            'ATI': f'{model}\r\nOK\r\n'}


class VendorDriverTests(unittest.TestCase):
    def parse(self, fixture, model):
        driver = core.detect_modem_driver(model)
        return driver, driver.parse(responses(fixture, model))

    def assertValues(self, metrics, expected):
        for key, value in expected.items():
            with self.subTest(key=key):
                self.assertEqual(metrics.get(key), value)

    def test_quectel_lte(self):
        driver, m = self.parse('quectel_lte', 'Quectel EG25-G')
        self.assertEqual(driver.driver_id, 'quectel_lte')
        self.assertValues(m, {'technology': 'LTE', 'mcc': '460', 'mnc': '00', 'cell_id': '82E8C80', 'pci': 87, 'earfcn': 38400,
                              'lte_band': 'B39', 'tac': '550A', 'lte_rsrp': -93.0, 'lte_rsrq': -13.0, 'lte_rssi': -59.0,
                              'lte_sinr': -4.0, 'cellular_adapter_level': 'native_vendor'})

    def test_simcom_tenths(self):
        driver, m = self.parse('simcom', 'SIMCOM SIM8262A')
        self.assertEqual(driver.driver_id, 'simcom')
        self.assertValues(m, {'technology': '5G NSA', 'mcc': '460', 'mnc': '11', 'tac': '5A1E', 'cell_id': '187214780',
                              'pci': 257, 'lte_band': 'B3', 'earfcn': 1850, 'lte_rsrq': -9.4, 'lte_rsrp': -85.0,
                              'lte_rssi': -54.5, 'lte_sinr': 15.0, 'nr_pci': 644, 'nr_band': 'n78', 'nrarfcn': 627264,
                              'nr_rsrp': -96.0, 'nr_rsrq': -12.0, 'nr_sinr': 9.5})

    def test_vendor_values_feed_the_canonical_signal_keys(self):
        """The RF findings read rsrp/rsrq/sinr/band; every vendor driver must set them from its serving cell."""
        cases = {('quectel_lte', 'Quectel EG25-G'): ('lte', -93.0),
                 ('simcom', 'SIMCOM SIM8262A'): ('lte', -85.0)}
        for (fixture, model), (rat, rsrp) in cases.items():
            with self.subTest(fixture=fixture):
                _, m = self.parse(fixture, model)
                self.assertEqual(m['rsrp'], rsrp)
                self.assertEqual(m['rsrq'], m[f'{rat}_rsrq'])
                self.assertEqual(m['sinr'], m[f'{rat}_sinr'])
                self.assertEqual(m['band'], m[f'{rat}_band'])
        for fixture, model in (('telit', 'Telit LE910C4-NF'), ('cinterion', 'Cinterion PLS62-W'), ('ublox_r4', 'u-blox SARA-R410M-02B')):
            with self.subTest(fixture=fixture):
                _, m = self.parse(fixture, model)
                self.assertIsNotNone(m.get('lte_rsrp'))
                self.assertEqual(m.get('rsrp'), m['lte_rsrp'])

    def test_weak_vendor_signal_raises_the_rf_finding(self):
        text = (FIXTURES / 'quectel_lte.txt').read_text(encoding='utf-8').replace(',-93,', ',-121,', 1)
        lines = [line for line in text.splitlines() if not line.startswith('# ')]
        driver = core.detect_modem_driver('Quectel EG25-G')
        m = driver.parse({lines[0]: '\r\n'.join(lines) + '\r\n', 'ATI': 'Quectel EG25-G\r\nOK\r\n'})
        self.assertEqual(m['lte_rsrp'], -121.0)
        findings, evidence = [], []
        core.VeilbreakerLogicEngine()._cellular_rf(m, findings, evidence)
        self.assertIn('CELL-RF-001', {f.finding_id for f in findings})

    def test_simcom_7600_stays_generic(self):
        self.assertEqual(core.detect_modem_driver('SIMCOM SIM7600G-H').driver_id, 'generic_3gpp')

    def test_telit_le910c(self):
        driver, m = self.parse('telit', 'Telit LE910C1-NF')
        self.assertEqual(driver.driver_id, 'telit')
        self.assertValues(m, {'technology': 'LTE', 'mcc': '262', 'mnc': '25', 'earfcn': 1850, 'lte_rsrp': -99.0,
                              'lte_rssi': -76.0, 'lte_rsrq': -7.0, 'tac': '40A5', 'lte_band': 'B3', 'lte_sinr': 8.0,
                              'modem_tx_power_dbm': 23.0})
        self.assertFalse([key for key in m if 'imsi' in key.lower()])

    def test_telit_fn990_stays_generic(self):
        self.assertEqual(core.detect_modem_driver('Telit FN990A28').driver_id, 'generic_3gpp')

    def test_fibocom_index_codes(self):
        driver, m = self.parse('fibocom', 'Fibocom FM350-GL')
        self.assertEqual(driver.driver_id, 'fibocom')
        self.assertValues(m, {'technology': '5G NSA', 'mcc': '310', 'mnc': '260', 'earfcn': 66786, 'pci': 115,
                              'lte_band': 'B66', 'lte_rsrq': -7.0, 'lte_sinr': 15.0, 'lte_rsrp': None,
                              'fibocom_lte_rsrp_index': 50, 'nrarfcn': 650000, 'nr_pci': 119, 'nr_band': 'n77',
                              'nr_rsrp': -96.0, 'nr_rsrq': -11.0, 'nr_sinr': 19.0})

    def test_cinterion(self):
        driver, m = self.parse('cinterion', 'Cinterion ELS62-W')
        self.assertEqual(driver.driver_id, 'cinterion')
        self.assertValues(m, {'technology': 'LTE', 'earfcn': 6300, 'lte_band': 'B20', 'mcc': '262', 'mnc': '02',
                              'tac': 'BF75', 'cell_id': '0345103', 'pci': 350, 'lte_rsrp': -94.0, 'lte_rsrq': -7.0,
                              'cellular_rrc_state': 'NOCONN', 'cinterion_rs_sinr': '0', 'lte_sinr': None})
        short = responses('cinterion', 'Cinterion PLS62-W')
        short['AT^SMONI'] = '^SMONI: 4G,6300,20,10,10,FDD,262,02,BF75,0345103,350,33,-94,-7,NOCONN\r\nOK\r\n'
        m = core.detect_modem_driver('Cinterion PLS62-W').parse(short)
        self.assertEqual((m['lte_rsrp'], m['cellular_rrc_state']), (-94.0, 'NOCONN'))
        searching = dict(short, **{'AT^SMONI': '^SMONI: 4G,SEARCH\r\nOK\r\n'})
        self.assertNotIn('lte_rsrp', core.detect_modem_driver('Cinterion PLS62-W').parse(searching))

    def test_ublox_r5_and_r6(self):
        driver, m = self.parse('ublox_r5', 'u-blox SARA-R510M8S')
        self.assertEqual(driver.driver_id, 'ublox')
        self.assertValues(m, {'mcc': '001', 'mnc': '01', 'earfcn': 2525, 'lte_band': 'B5', 'tac': '2b67',
                              'cell_id': '69f6bc7', 'pci': 111, 'lte_rsrp': -74.0, 'lte_rsrq': None,
                              'ublox_rsrq_index': 19, 'lte_sinr': 0.0})
        self.assertFalse([key for key in m if 'tmsi' in key.lower() or 'mme' in key.lower()])
        lara = responses('ublox_r5', 'u-blox LARA-R6001D')
        lara['AT+UCGED?'] = lara['AT+UCGED?'].replace('\n6,0,001,01', '\n4,0,001,01')
        m = core.detect_modem_driver('u-blox LARA-R6001D').parse(lara)
        self.assertEqual(m['lte_rsrq'], -10.0)

    def test_ublox_r4(self):
        driver, m = self.parse('ublox_r4', 'u-blox SARA-R410M-02B')
        self.assertValues(m, {'mcc': '310', 'mnc': '410', 'earfcn': 5110, 'lte_band': 'B12', 'tac': '830e', 'pci': 162,
                              'lte_rsrp': -86.0, 'lte_rsrq': -14.0, 'lte_sinr': 6.2, 'cell_id': None})

    def test_ublox_other_mode_is_reported_not_guessed(self):
        r = responses('ublox_r4', 'u-blox SARA-R410M-02B')
        r['AT+UCGED?'] = '+UCGED: 0\r\nOK\r\n'
        m = core.detect_modem_driver('u-blox SARA-R410M-02B').parse(r)
        self.assertNotIn('lte_rsrp', m)
        self.assertIn('mode 0', m['ublox_note'])

    def test_quectel_ec200_series_is_not_matched_to_the_ec2x_manual(self):
        # EC200A/U/T/N have their own AT manual; the EC2x QENG layout is not cited for them.
        for model in ('Quectel EC200U-CN', 'Quectel EC200A-AU', 'Quectel EC200T-EU', 'Quectel EG200N'):
            with self.subTest(model=model):
                self.assertNotEqual(core.detect_modem_driver(model).driver_id, 'quectel_lte')
        for model in ('Quectel EC20', 'Quectel EC21-A', 'Quectel EC25-AF', 'Quectel EG25-G', 'Quectel EG95-NA', 'Quectel EM05-G'):
            with self.subTest(model=model):
                self.assertEqual(core.detect_modem_driver(model).driver_id, 'quectel_lte')

    def test_ublox_non_lte_rat_is_reported_not_read_as_lte(self):
        # UCGED <rat> (all three manuals): 2 2G, 3 3G, 4 4G, 5 unknown, 6 LTE Cat M1, 7 NB-IoT.
        # Only 4, 6 and 7 use the LTE line-3 layout.
        for fixture, model, ident in (('ublox_r5', 'u-blox LARA-R6401', '{rat},0,001,01'),
                                      ('ublox_r4', 'u-blox SARA-R410M-02B', '{rat},310,410')):
            for rat, word in (('2', '2G'), ('3', '3G'), ('5', 'unknown')):
                with self.subTest(model=model, rat=rat):
                    r = responses(fixture, model)
                    first = ident.format(rat='6')
                    r['AT+UCGED?'] = r['AT+UCGED?'].replace('\n' + first, '\n' + ident.format(rat=rat))
                    m = core.detect_modem_driver(model).parse(r)
                    for key in ('lte_rsrp', 'lte_rsrq', 'lte_sinr', 'lte_earfcn', 'mcc'):
                        self.assertNotIn(key, m)
                    self.assertIn(word, m['ublox_note'])
        r = responses('ublox_r4', 'u-blox SARA-R410M-02B')
        r['AT+UCGED?'] = r['AT+UCGED?'].replace('\n6,310,410', '\n7,310,410')
        self.assertEqual(core.detect_modem_driver('u-blox SARA-R410M-02B').parse(r)['lte_rsrp'], -86.0)

    def test_unparseable_lines_add_no_vendor_values(self):
        for fixture, model, command in (('quectel_lte', 'Quectel EG25-G', 'AT+QENG="servingcell"'),
                                        ('simcom', 'SIMCOM SIM8262A', 'AT+CPSI?'), ('telit', 'Telit LE910C1-NF', 'AT#RFSTS'),
                                        ('fibocom', 'Fibocom FM350-GL', 'AT+GTCCINFO?'), ('cinterion', 'Cinterion ELS62-W', 'AT^SMONI'),
                                        ('ublox_r5', 'u-blox SARA-R510M8S', 'AT+UCGED?')):
            with self.subTest(model=model):
                r = responses(fixture, model)
                r[command] = 'garbage,,,\x00\r\n+FOO: 1,2\r\nOK\r\n'
                driver = core.detect_modem_driver(model)
                generic = core.ModemDriver().parse(r)
                m = driver.parse(r)
                for key in ('lte_rsrp', 'lte_rsrq', 'lte_sinr', 'nr_rsrp', 'earfcn', 'pci', 'tac'):
                    self.assertEqual(m.get(key), generic.get(key), key)

    def test_existing_drivers_keep_their_models(self):
        self.assertEqual(core.detect_modem_driver('Sierra Wireless EM9190').driver_id, 'sierra_em9')
        self.assertEqual(core.detect_modem_driver('Quectel RM520N-GL').driver_id, 'quectel_rm5xx')
        self.assertEqual(core.detect_modem_driver('Quectel RG500Q-EA').driver_id, 'quectel_rm5xx')

    def test_commands_are_read_only(self):
        base = set(core.ModemDriver().commands())
        for key in ('quectel_lte', 'simcom', 'telit', 'fibocom', 'cinterion', 'ublox'):
            driver = core.MODEM_DRIVERS[key]
            for command in set(driver.commands()) - base:
                with self.subTest(driver=key, command=command):
                    self.assertTrue(command.endswith('?') or command in READ_FORMS, command)

    def test_matrix_and_settings_list_the_drivers(self):
        drivers = {row['driver'] for row in core.CellularModemCollector.compatibility_matrix()}
        self.assertTrue({'quectel_lte', 'simcom', 'telit', 'fibocom', 'cinterion', 'ublox'} <= drivers)
        from veilbreaker.settings_form import apply_hardware_settings
        values = {'cellular.port': 'auto', 'cellular.driver': 'telit', 'cellular.backend': 'auto', 'starlink.host': '192.168.100.1',
                  'starlink.port': 9200, 'starlink.backend': 'auto', 'sdr.tools_dir': '', 'sdr.serial': ''}
        self.assertEqual(apply_hardware_settings(core.AppConfig().to_dict(), values).cellular.driver, 'telit')

    def test_selftest_passes(self):
        rc, text = core.selftest()
        self.assertEqual(rc, 0, text)


if __name__ == '__main__':
    unittest.main()
