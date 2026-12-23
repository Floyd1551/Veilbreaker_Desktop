import csv
import io
import json
import sys
import types
import unittest
from collections import namedtuple
from types import SimpleNamespace
from unittest.mock import patch

from veilbreaker import ble_scan
from veilbreaker.ble_scan import (Advert, BLEScanCollector, ScanUnavailable, advert_from_bleak, beacon_kind, ble_csv,
                                  category, passive_scan, shorten, summarise)

EDDYSTONE = '0000feaa-0000-1000-8000-00805f9b34fb'
UNAVAILABLE = 'Passive Bluetooth scanning is not available on this system: '


def advert(address='AC:23:3F:A1:B2:C3', rssi=-70, t=0.0, **kwargs):
    values = dict(address_type=None, name=None, manufacturer_ids=(), service_uuids=(), appearance=None,
                  tx_power=None, beacon=None)
    values.update(kwargs)
    return Advert(address=address, rssi=rssi, t=t, **values)


class BLESummaryTests(unittest.TestCase):
    def test_shorten(self):
        self.assertEqual(shorten('ac:23:3f:a1:b2:c3'), 'AC:23:3F:xx:xx:xx')
        self.assertEqual(shorten('AC-23-3F-A1-B2-C3'), 'AC:23:3F:xx:xx:xx')
        self.assertEqual(shorten('not an address'), 'unknown')
        self.assertEqual(shorten('12345678-1234-1234-1234-123456789abc'), 'unknown')

    def test_beacon_kind(self):
        self.assertEqual(beacon_kind({0x004C: bytes([0x02, 0x15]) + bytes(21)}, {}), 'iBeacon')
        self.assertIsNone(beacon_kind({0x004C: bytes([0x02, 0x15]) + bytes(5)}, {}))
        self.assertIsNone(beacon_kind({0x0006: bytes([0x02, 0x15]) + bytes(21)}, {}))
        self.assertEqual(beacon_kind({}, {EDDYSTONE: b'\x10'}), 'Eddystone')
        self.assertIsNone(beacon_kind({}, {}))

    def test_categories(self):
        cases = [
            (dict(beacon='iBeacon'), ('beacon', 'iBeacon frame')),
            (dict(beacon='Eddystone'), ('beacon', 'Eddystone frame')),
            (dict(appearance=1 << 6), ('phone or computer', 'appearance category 1')),
            (dict(appearance=(2 << 6) | 3), ('phone or computer', 'appearance category 2')),
            (dict(appearance=3 << 6), ('wearable', 'appearance category 3')),
            (dict(appearance=13 << 6), ('wearable', 'appearance category 13')),
            (dict(appearance=37 << 6), ('audio', 'appearance category 37')),
            (dict(appearance=21 << 6), ('sensor', 'appearance category 21')),
            (dict(appearance=31 << 6), ('other', 'appearance category 31')),
            (dict(service_uuids=('0000180d-0000-1000-8000-00805f9b34fb',)), ('wearable', 'service 0x180D')),
            (dict(service_uuids=('0000181a-0000-1000-8000-00805f9b34fb',)), ('sensor', 'service 0x181A')),
            (dict(service_uuids=('0000184e-0000-1000-8000-00805f9b34fb',)), ('audio', 'service 0x184E')),
            (dict(), ('unknown', 'no appearance or recognised service')),
            (dict(appearance=0), ('unknown', 'no appearance or recognised service')),
        ]
        for kwargs, expected in cases:
            self.assertEqual(category(advert(**kwargs)), expected, kwargs)

    def test_grouping_and_rssi(self):
        result = summarise([advert(rssi=-70, t=1.0), advert(rssi=-60, t=2.0), advert(rssi=-65, t=5.5),
                            advert('11:22:33:44:55:66', rssi=-80, address_type='random', name='Thermo',
                                   manufacturer_ids=(0x004C,), service_uuids=('0000181a-0000-1000-8000-00805f9b34fb',))],
                           20, True)
        self.assertEqual(result['device_count'], 2)
        first, second = result['devices']
        self.assertEqual((first['rssi_min'], first['rssi_median'], first['rssi_max']), (-70, -65, -60))
        self.assertEqual(first['adverts'], 3)
        self.assertEqual((first['first_s'], first['last_s']), (1.0, 5.5))
        self.assertEqual(first['short_address'], 'AC:23:3F:xx:xx:xx')
        self.assertIsNone(first['random_address'])
        self.assertIs(second['random_address'], True)
        self.assertEqual(second['company_ids'], ['0x004C'])
        self.assertEqual(second['services'], ['0x181A'])
        self.assertEqual(second['category'], 'sensor')
        self.assertEqual(result['category_counts'], {'unknown': 1, 'sensor': 1})
        self.assertEqual(result['strongest_rssi_dbm'], -60)
        self.assertEqual(result['rssi_unit'], 'dBm, adapter-reported, uncalibrated')
        self.assertIs(result['passive'], True)
        self.assertEqual(result['scan_seconds'], 20)
        self.assertIn('About 2 devices: a device that changes its address appears more than once, and devices that '
                      'did not advertise during the scan are missed.', result['notes'])
        self.assertIn('Company and service IDs are shown as numbers.', result['notes'])

    def test_beacons_counted(self):
        result = summarise([advert(beacon='iBeacon'), advert('11:22:33:44:55:66')], 10, True)
        self.assertEqual(result['beacon_count'], 1)

    def test_empty_scan(self):
        result = summarise([], 15, True)
        self.assertEqual(result['device_count'], 0)
        self.assertIsNone(result['strongest_rssi_dbm'])
        self.assertEqual(result['devices'], [])

    def test_no_full_address_in_result(self):
        named = 'AC:23:3F:A1:B2:C3 sensor'
        result = summarise([advert(name=named), advert('11:22:33:44:55:66')], 20, True)
        self.assertEqual(result['devices'][0]['name'], named)
        self.assertEqual({d['short_address'] for d in result['devices']}, {'AC:23:3F:xx:xx:xx', '11:22:33:xx:xx:xx'})
        for device in result['devices']:
            device['name'] = None
        text = json.dumps(result)
        for full in ('AC:23:3F:A1:B2:C3', '11:22:33:44:55:66'):
            for variant in (full, full.lower(), full.replace(':', '-'), full.replace(':', '')):
                self.assertNotIn(variant, text)

    def test_csv_leaves_names_out_by_default(self):
        result = summarise([advert(name='Jesse phone')], 20, True)
        rows = list(csv.DictReader(io.StringIO(ble_csv(result))))
        self.assertNotIn('name', rows[0])
        self.assertNotIn('Jesse phone', ble_csv(result))
        named = list(csv.DictReader(io.StringIO(ble_csv(result, include_names=True))))
        self.assertEqual(named[0]['name'], 'Jesse phone')
        self.assertEqual(named[0]['short_address'], 'AC:23:3F:xx:xx:xx')


def fake_device(address='AC:23:3F:A1:B2:C3'):
    return SimpleNamespace(address=address, name='Cached OS name')


def fake_adv(platform_data=(), **kwargs):
    values = dict(local_name='Thermo', manufacturer_data={0x004C: b'\x01'}, service_data={},
                  service_uuids=['0000181a-0000-1000-8000-00805f9b34fb'], tx_power=-4, rssi=-61, platform_data=platform_data)
    values.update(kwargs)
    return SimpleNamespace(**values)


class Section:
    def __init__(self, data):
        self.data = data


class WinAdvertisement:
    def __init__(self, sections):
        self.sections = sections

    def get_sections_by_type(self, kind):
        return [Section(data) for k, data in self.sections if k == kind]


class AdvertFromBleakTests(unittest.TestCase):
    def test_linux_properties(self):
        found = advert_from_bleak(fake_device(), fake_adv(('/org/bluez/hci0/dev_x', {'Appearance': 0x00C0, 'AddressType': 'random'})), 1.5)
        self.assertEqual(found.appearance, 192)
        self.assertEqual(found.address_type, 'random')
        self.assertEqual(found.name, 'Thermo')
        self.assertEqual(found.manufacturer_ids, (0x004C,))
        self.assertEqual(found.rssi, -61)
        self.assertEqual(found.tx_power, -4)
        self.assertEqual(found.t, 1.5)

    def test_windows_sections(self):
        args = SimpleNamespace(advertisement=WinAdvertisement([(0x19, b'\xc0\x00')]), bluetooth_address_type=1)
        raw = namedtuple('RawAdvData', 'adv scan')(args, None)
        found = advert_from_bleak(fake_device(), fake_adv(('sender', raw)), 0.0)
        self.assertEqual(found.appearance, 192)
        self.assertEqual(found.address_type, 'random')

    def test_odd_platform_data(self):
        for data in ((), None, ('x',), ('x', 5), ('x', {'Appearance': 'bad', 'AddressType': 7})):
            found = advert_from_bleak(fake_device(), fake_adv(data), 0.0)
            self.assertIsNone(found.appearance, data)
            self.assertIsNone(found.address_type, data)

    def test_uses_advertised_name_only(self):
        found = advert_from_bleak(fake_device(), fake_adv(local_name=None), 0.0)
        self.assertIsNone(found.name)


def fake_bleak(constructed, error=None, devices=()):
    """A stand-in bleak package: records how BleakScanner is built."""
    package = types.ModuleType('bleak')
    exc = types.ModuleType('bleak.exc')

    class BleakError(Exception):
        pass

    exc.BleakError = BleakError

    class BleakScanner:
        def __init__(self, **kwargs):
            constructed.append(kwargs)
            if error:
                raise BleakError(error)
            self.callback = kwargs.get('detection_callback')

        async def start(self):
            for device, adv in devices:
                self.callback(device, adv)

        async def stop(self):
            pass

    package.BleakScanner = BleakScanner
    package.exc = exc
    args = types.ModuleType('bleak.args')
    bluez = types.ModuleType('bleak.args.bluez')
    bluez.OrPattern = namedtuple('OrPattern', 'start_position ad_data_type content_of_pattern')
    numbers = types.ModuleType('bleak.assigned_numbers')
    numbers.AdvertisementDataType = SimpleNamespace(FLAGS=0x01)
    return {'bleak': package, 'bleak.exc': exc, 'bleak.args': args, 'bleak.args.bluez': bluez,
            'bleak.assigned_numbers': numbers}


class BLEScanCollectorTests(unittest.TestCase):
    def test_never_requests_active_scanning(self):
        for system in ('Windows', 'Linux'):
            constructed = []
            with patch.dict(sys.modules, fake_bleak(constructed, devices=[(fake_device(), fake_adv())])), \
                    patch.object(ble_scan.platform, 'system', return_value=system):
                found = passive_scan(0)
            self.assertEqual(len(found), 1)
            self.assertEqual(constructed[0]['scanning_mode'], 'passive')
            if system == 'Linux':
                patterns = constructed[0]['bluez']['or_patterns']
                self.assertTrue(patterns)
                self.assertTrue(all(p.ad_data_type == 0x01 for p in patterns))
            else:
                self.assertNotIn('bluez', constructed[0])

    def test_passive_refusal_has_no_fallback(self):
        constructed = []
        with patch.dict(sys.modules, fake_bleak(constructed, error='passive scanning requires BlueZ 5.56')), \
                patch.object(ble_scan.platform, 'system', return_value='Linux'):
            with self.assertRaisesRegex(ScanUnavailable, 'passive scanning requires BlueZ 5.56'):
                passive_scan(0)
        self.assertEqual(len(constructed), 1)
        self.assertEqual(constructed[0]['scanning_mode'], 'passive')

    def test_macos_and_missing_library(self):
        with patch.object(ble_scan.platform, 'system', return_value='Darwin'):
            with self.assertRaisesRegex(ScanUnavailable, 'macOS does not support passive Bluetooth scanning'):
                passive_scan(0)
        with patch.dict(sys.modules, {'bleak': None}), patch.object(ble_scan.platform, 'system', return_value='Windows'):
            with self.assertRaisesRegex(ScanUnavailable, r'the Bluetooth library \(bleak\) is not installed'):
                passive_scan(0)

    def test_missing_bluez_service_is_explained(self):
        constructed = []
        modules = fake_bleak(constructed)

        class NoBus:
            def __init__(self, **kwargs):
                raise FileNotFoundError(2, 'No such file or directory')
        modules['bleak'].BleakScanner = NoBus
        with patch.dict(sys.modules, modules), patch.object(ble_scan.platform, 'system', return_value='Linux'):
            with self.assertRaisesRegex(ScanUnavailable, '^the Bluetooth service \\(BlueZ over D-Bus\\) is not running'):
                passive_scan(0)

    def test_unavailable_note(self):
        def refuse(seconds):
            raise ScanUnavailable('passive scanning requires BlueZ 5.56 with experimental features')
        self.assertEqual(BLEScanCollector(20, scan=refuse).collect(),
                         ({'ble_passive': False}, [UNAVAILABLE + 'passive scanning requires BlueZ 5.56 with experimental features']))

    def test_backend_exception_becomes_unavailable_note(self):
        def broken(seconds):
            raise OSError('adapter off')
        self.assertEqual(BLEScanCollector(20, scan=broken).collect(), ({'ble_passive': False}, [UNAVAILABLE + 'adapter off']))

    def test_normal_scan(self):
        seen = []

        def scan(seconds):
            seen.append(seconds)
            return [advert(rssi=-50), advert('11:22:33:44:55:66', rssi=-70, beacon='iBeacon')]
        metrics, notes = BLEScanCollector(20, scan=scan).collect()
        self.assertEqual(seen, [20])
        self.assertEqual(notes, [])
        self.assertEqual(metrics['ble_device_count'], 2)
        self.assertEqual(metrics['ble_beacon_count'], 1)
        self.assertEqual(metrics['ble_strongest_rssi_dbm'], -50)
        self.assertEqual(metrics['ble_scan_seconds'], 20)
        self.assertIs(metrics['ble_passive'], True)
        self.assertEqual(metrics['ble_scan']['device_count'], 2)


if __name__ == '__main__':
    unittest.main()
