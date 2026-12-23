import unittest

from veilbreaker.bandplan import default_plan
from veilbreaker.wireless_profiles import DURATIONS, PROFILES, budget_seconds, channels


def by_name(profile_key):
    return {c.name: c for c in channels(PROFILES[profile_key])}


class ProfileTests(unittest.TestCase):
    def test_profile_order_and_ranges(self):
        self.assertEqual(list(PROFILES), ['noaa', 'ism433', 'ism915', 'ism2400', 'ism5800', 'fm', 'tv', 'aviation', 'land_mobile'])
        for profile in PROFILES.values():
            self.assertTrue(profile.ranges, profile.key)
            for low, high in profile.ranges:
                self.assertIs(type(low), int)
                self.assertIs(type(high), int)
                self.assertTrue(1 <= low < high <= 6000, profile.key)

    def test_land_mobile_is_band_level_only(self):
        profile = PROFILES['land_mobile']
        self.assertTrue(profile.band_level_only)
        self.assertEqual(profile.bin_width_hz, 100_000)
        self.assertEqual(profile.grids, ())
        self.assertEqual(profile.ranges, ((150, 174), (450, 470)))
        self.assertEqual(channels(profile), [])
        self.assertTrue(all(not p.band_level_only for k, p in PROFILES.items() if k != 'land_mobile'))

    def test_noaa_channels(self):
        profile = PROFILES['noaa']
        found = channels(profile)
        self.assertEqual([c.name for c in found], ['WX2', 'WX4', 'WX5', 'WX3', 'WX6', 'WX7', 'WX1'])
        for index, channel in enumerate(found):
            self.assertAlmostEqual(channel.centre_mhz, 162.400 + 0.025 * index, places=6)
            self.assertAlmostEqual(channel.high_mhz - channel.low_mhz, 0.025, places=6)
        self.assertEqual(profile.bin_width_hz, 5000)
        self.assertEqual(profile.ranges, ((162, 163),))

    def test_2400_grids(self):
        found = by_name('ism2400')
        self.assertEqual(found['Zigbee/Thread 11'].centre_mhz, 2405.0)
        self.assertEqual(found['Zigbee/Thread 26'].centre_mhz, 2480.0)
        self.assertAlmostEqual(found['Zigbee/Thread 26'].high_mhz - found['Zigbee/Thread 26'].low_mhz, 2.0)
        ble = [c for c in channels(PROFILES['ism2400']) if c.grid == 'BLE']
        self.assertEqual(len(ble), 40)
        self.assertEqual(found['BLE 37'].centre_mhz, 2402.0)
        self.assertEqual(found['BLE 38'].centre_mhz, 2426.0)
        self.assertEqual(found['BLE 39'].centre_mhz, 2480.0)
        self.assertEqual(found['BLE 0'].centre_mhz, 2404.0)
        self.assertEqual(found['BLE 36'].centre_mhz, 2478.0)
        self.assertEqual(found['Wi-Fi 1'].centre_mhz, 2412.0)
        self.assertEqual(found['Wi-Fi 13'].centre_mhz, 2472.0)
        self.assertEqual(found['Wi-Fi 13'].high_mhz - found['Wi-Fi 13'].low_mhz, 20.0)
        self.assertEqual(PROFILES['ism2400'].ranges, ((2400, 2484),))

    def test_915_grids(self):
        found = channels(PROFILES['ism915'])
        up125 = [c for c in found if c.grid == 'LoRa uplink 125 kHz']
        up500 = [c for c in found if c.grid == 'LoRa uplink 500 kHz']
        down = [c for c in found if c.grid == 'LoRa downlink']
        self.assertEqual(len(up125), 64)
        self.assertAlmostEqual(up125[0].centre_mhz, 902.3)
        self.assertAlmostEqual(up125[-1].centre_mhz, 914.9)
        self.assertEqual(len(up500), 8)
        self.assertAlmostEqual(up500[0].centre_mhz, 903.0)
        self.assertAlmostEqual(up500[-1].centre_mhz, 914.2)
        self.assertEqual(len(down), 8)
        self.assertAlmostEqual(down[0].centre_mhz, 923.3)
        self.assertAlmostEqual(down[-1].centre_mhz, 927.5)
        zwave = sorted(c.centre_mhz for c in found if c.grid == 'Z-Wave')
        self.assertEqual(zwave, [908.42, 916.0])
        self.assertEqual(PROFILES['ism915'].ranges, ((902, 928),))

    def test_fm_channels(self):
        found = channels(PROFILES['fm'])
        self.assertEqual(len(found), 100)
        self.assertAlmostEqual(found[0].centre_mhz, 88.1)
        self.assertAlmostEqual(found[-1].centre_mhz, 107.9)
        self.assertAlmostEqual(found[0].high_mhz - found[0].low_mhz, 0.2)

    def test_tv_channels(self):
        found = by_name('tv')
        self.assertEqual(sorted(int(name.split()[-1]) for name in found), list(range(2, 37)))
        spans = {2: (54, 60), 4: (66, 72), 5: (76, 82), 7: (174, 180), 14: (470, 476), 36: (602, 608)}
        for number, (low, high) in spans.items():
            channel = found[f'TV {number}']
            self.assertEqual((channel.low_mhz, channel.high_mhz), (low, high), number)
        self.assertFalse(any(72 < c.centre_mhz < 76 for c in found.values()))
        self.assertEqual(PROFILES['tv'].ranges, ((54, 88), (174, 216), (470, 608)))

    def test_5800_channels(self):
        found = by_name('ism5800')
        self.assertEqual(sorted(int(n.split()[-1]) for n in found), list(range(149, 178, 4)))
        self.assertEqual(found['Wi-Fi 149'].centre_mhz, 5745.0)
        self.assertEqual(found['Wi-Fi 177'].centre_mhz, 5885.0)
        self.assertEqual(found['Wi-Fi 177'].high_mhz - found['Wi-Fi 177'].low_mhz, 20.0)
        self.assertEqual(PROFILES['ism5800'].ranges, ((5725, 5895),))

    def test_aviation_and_433(self):
        self.assertEqual(sorted(c.centre_mhz for c in channels(PROFILES['aviation'])), [978.0, 1090.0])
        self.assertEqual(PROFILES['aviation'].ranges, ((1085, 1095), (975, 981)))
        found = channels(PROFILES['ism433'])
        spans = sorted((round(c.low_mhz, 3), round(c.high_mhz, 3)) for c in found)
        self.assertIn((433.05, 434.79), spans)
        self.assertIn((433.82, 434.02), spans)
        self.assertEqual(PROFILES['ism433'].ranges, ((433, 435),))

    def test_budget(self):
        standard = budget_seconds(list(PROFILES), 'standard')
        self.assertAlmostEqual(sum(standard.values()), 120, delta=0.01)
        self.assertTrue(18 <= standard['noaa'] <= 24)
        self.assertTrue(18 <= standard['ism2400'] <= 24)
        self.assertEqual(budget_seconds(['noaa'], 'quick'), {'noaa': 30.0})
        self.assertEqual(DURATIONS, {'quick': 30, 'standard': 120, 'thorough': 300})
        with self.assertRaises(ValueError):
            budget_seconds(['nope'], 'standard')
        with self.assertRaises(ValueError):
            budget_seconds(['noaa'], 'forever')


class BandPlanTests(unittest.TestCase):
    def test_profiles_anchor_to_bundled_plan(self):
        labels = {band['label'] for band in default_plan()['bands']}
        for profile in PROFILES.values():
            self.assertTrue(profile.plan_labels, profile.key)
            for label in profile.plan_labels:
                self.assertIn(label, labels, profile.key)


if __name__ == '__main__':
    unittest.main()
