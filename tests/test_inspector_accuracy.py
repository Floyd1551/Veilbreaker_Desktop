"""Independent reference checks for the Tools inspectors and planner (2026-12-21 audit).

Sources: 3GPP TS 38.104 table 5.4.2.1-1 (NR global raster); 3GPP TS 36.101
tables 5.5-1 and 5.7.3-1 (LTE bands and EARFCN), cross-checked against srsRAN_4G
lib/src/phy/common/phy_common.c and AOSP AccessNetworkConstants.java; IEEE
802.11 channel-center formulas; RFC 3021 (/31). Findings are recorded in
docs/rf-calculator-accuracy.md.
"""
import math
import unittest

from veilbreaker.cell_channel_tools import (LTE_DL_LOW_MHZ, inspect_channel, lte_earfcn_to_mhz,
                                            lte_mhz_to_earfcn, nr_arfcn_to_mhz, nr_mhz_to_arfcn)
from veilbreaker.cell_signal_tools import interpret_signal
from veilbreaker.network_tools import inspect_subnet
from veilbreaker.wifi_channels import channels, inspect_pair

# band: (F_DL_low MHz, N_Offs-DL, first EARFCN, last EARFCN, F_DL_high MHz)
LTE_REFERENCE = {
    2: (1930, 600, 600, 1199, 1990), 4: (2110, 1950, 1950, 2399, 2155), 5: (869, 2400, 2400, 2649, 894),
    12: (729, 5010, 5010, 5179, 746), 13: (746, 5180, 5180, 5279, 756), 14: (758, 5280, 5280, 5379, 768),
    17: (734, 5730, 5730, 5849, 746), 25: (1930, 8040, 8040, 8689, 1995), 26: (859, 8690, 8690, 9039, 894),
    29: (717, 9660, 9660, 9769, 728), 30: (2350, 9770, 9770, 9869, 2360), 41: (2496, 39650, 39650, 41589, 2690),
    46: (5150, 46790, 46790, 54539, 5925), 48: (3550, 55240, 55240, 56739, 3700),
    53: (2483.5, 60140, 60140, 60254, 2495), 66: (2110, 66436, 66436, 67335, 2200),
    70: (1995, 68336, 68336, 68585, 2020), 71: (617, 68586, 68586, 68935, 652), 85: (728, 70366, 70366, 70545, 746),
}


class NRRasterTests(unittest.TestCase):
    def test_global_raster_segments(self):
        # F = F_REF-Offs + dF (N - N_REF-Offs) in three segments.
        for number, mhz in [(0, 0), (126270, 631.35), (520110, 2600.55), (599999, 2999.995), (600000, 3000),
                            (650000, 3750), (2016666, 24249.99), (2016667, 24250.08), (2254165, 38499.96),
                            (3279165, 99999.96)]:
            with self.subTest(number=number):
                self.assertTrue(math.isclose(nr_arfcn_to_mhz(number), mhz, abs_tol=1e-6))

    def test_round_trip_inside_the_raster(self):
        for number in (1, 126270, 520110, 599999, 600000, 650000, 1000000, 2016666, 2016667, 2254165, 3279164):
            with self.subTest(number=number):
                self.assertEqual(nr_mhz_to_arfcn(nr_arfcn_to_mhz(number)), number)
                self.assertEqual(nr_mhz_to_arfcn(round(nr_arfcn_to_mhz(number), 6)), number)

    @unittest.expectedFailure
    def test_top_of_raster_frequency_is_accepted(self):
        # Audit finding INS-2: 99999.96 MHz (NR-ARFCN 3279165) is rejected because the
        # bound check compares with the float 99999.95999999999.
        self.assertEqual(nr_mhz_to_arfcn(99999.96), 3279165)

    def test_off_grid_and_out_of_range_rejected(self):
        for bad in (3000.001, 3750.007, -1, 100000.02, 'x', True, math.nan):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                nr_mhz_to_arfcn(bad)
        for bad in (-1, 3279166, 1.0, True):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                nr_arfcn_to_mhz(bad)


class LTEEarfcnTests(unittest.TestCase):
    def test_supported_bands_match_independent_table(self):
        self.assertEqual(set(LTE_DL_LOW_MHZ), set(LTE_REFERENCE))
        for band, (low, offset, first, _last, _high) in LTE_REFERENCE.items():
            with self.subTest(band=band):
                self.assertEqual(LTE_DL_LOW_MHZ[band], low)
                self.assertAlmostEqual(lte_earfcn_to_mhz(band, first), low, places=6)
                middle = (first + _last) // 2
                self.assertAlmostEqual(lte_earfcn_to_mhz(band, middle), low + .1 * (middle - offset), places=6)
                self.assertEqual(lte_mhz_to_earfcn(band, low + .1 * (middle - offset)), middle)

    def test_band_edges_stay_inside_downlink_allocation(self):
        for band, (low, offset, first, last, high) in LTE_REFERENCE.items():
            if band == 66:
                continue  # Covered by the expected-failure test below.
            with self.subTest(band=band):
                self.assertLess(lte_earfcn_to_mhz(band, last), high)
                with self.assertRaises(ValueError):
                    lte_earfcn_to_mhz(band, last + 1)

    @unittest.expectedFailure
    def test_band_66_ends_at_earfcn_67335(self):
        # Audit finding INS-1: EARFCN 67336-67365 are reported as Band 66 at 2200.0-2202.9 MHz,
        # above the 2110-2200 MHz Band 66 downlink. TS 36.101, srsRAN and AOSP
        # AccessNetworkConstants place 67336-67535 in Band 67 (738-758 MHz, CA only).
        with self.assertRaises(ValueError):
            lte_earfcn_to_mhz(66, 67336)
        self.assertNotIn(66, inspect_channel('LTE', 67350)['bands'])

    def test_band_66_valid_range_is_correct(self):
        self.assertAlmostEqual(lte_earfcn_to_mhz(66, 66436), 2110, places=6)
        self.assertAlmostEqual(lte_earfcn_to_mhz(66, 67335), 2199.9, places=6)
        self.assertAlmostEqual(lte_earfcn_to_mhz(66, 66986), 2165, places=6)

    def test_earfcn_without_a_supported_band_has_no_frequency(self):
        # 70000 lies outside every supported band, so no center frequency is offered.
        self.assertIsNone(inspect_channel('LTE', 70000)['center_mhz'])


class SignalRangeTests(unittest.TestCase):
    def test_full_3gpp_reporting_ranges_are_accepted(self):
        # TS 36.133 (LTE RSRP -140..-44 dBm, extended RSRQ -34..2.5 dB) and Android RSSNR -20..30 dB;
        # TS 38.133 (SS-RSRP -156..-31 dBm, SS-RSRQ -43..20 dB, SS-SINR -23..40 dB).
        for radio, limits in [('LTE', [(-140, -34, -20), (-44, 2.5, 30)]),
                              ('NR', [(-156, -43, -23), (-31, 20, 40)])]:
            for rsrp, rsrq, sinr in limits:
                with self.subTest(radio=radio, rsrp=rsrp):
                    result = interpret_signal(radio, {'rsrp': rsrp, 'rsrq': rsrq, 'sinr': sinr})
                    self.assertEqual(result['metrics'], {'rsrp': rsrp, 'rsrq': rsrq, 'sinr': sinr})


class SubnetTests(unittest.TestCase):
    def test_ipv4_reference_subnets(self):
        cases = [('192.168.1.20/24', '192.168.1.0/24', '255.255.255.0', '254', '192.168.1.1 – 192.168.1.254'),
                 ('172.16.5.4/20', '172.16.0.0/20', '255.255.240.0', '4094', '172.16.0.1 – 172.16.15.254'),
                 ('10.0.0.1/31', '10.0.0.0/31', '255.255.255.254', '2', '10.0.0.0 – 10.0.0.1'),
                 ('10.0.0.9/32', '10.0.0.9/32', '255.255.255.255', '1', '10.0.0.9 – 10.0.0.9')]
        for value, network, mask, usable, hosts in cases:
            with self.subTest(value=value):
                result = inspect_subnet(value)
                self.assertEqual((result['Network'], result['Netmask'], result['Usable address count'], result['Host range']),
                                 (network, mask, usable, hosts))
        self.assertNotIn('Broadcast', inspect_subnet('10.0.0.1/31'))
        self.assertEqual(inspect_subnet('192.168.1.20/24')['Broadcast'], '192.168.1.255')

    def test_ipv6_counts_without_broadcast(self):
        result = inspect_subnet('2001:db8::1/64')
        self.assertEqual(result['Network'], '2001:db8::/64')
        self.assertEqual(result['Address count'], str(2 ** 64))
        self.assertNotIn('Broadcast', result)


class WifiChannelTests(unittest.TestCase):
    def test_channel_centers_follow_ieee_formulas(self):
        # 2.4 GHz: 2407 + 5n; 5 GHz: 5000 + 5n; 6 GHz: 5950 + 5n (channel 1 = 5955, 233 = 7115).
        for band, number, center in [('2.4 GHz', 1, 2412), ('2.4 GHz', 6, 2437), ('2.4 GHz', 11, 2462),
                                     ('5 GHz', 36, 5180), ('5 GHz', 144, 5720), ('5 GHz', 165, 5825),
                                     ('6 GHz', 1, 5955), ('6 GHz', 37, 6135), ('6 GHz', 233, 7115)]:
            with self.subTest(band=band, number=number):
                self.assertEqual(inspect_pair(band, number, number)['first']['center_mhz'], center)
        self.assertEqual(len(channels('6 GHz')), 59)

    def test_non_overlapping_2_4_ghz_set(self):
        self.assertEqual(inspect_pair('2.4 GHz', 1, 6)['nominal_overlap_mhz'], 0)
        self.assertEqual(inspect_pair('2.4 GHz', 1, 5)['nominal_overlap_mhz'], 0)
        self.assertEqual(inspect_pair('2.4 GHz', 1, 4)['nominal_overlap_mhz'], 5)


if __name__ == '__main__':
    unittest.main()
