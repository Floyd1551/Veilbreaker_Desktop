"""Nearby Bluetooth LE devices from a passive scan. Listen only.

Passive scanning only receives advertisements: no scan requests, no connections,
no pairing. If passive scanning is not available (macOS, BlueZ without its
experimental advertisement monitor, no adapter), the scan reports why and never
falls back to active scanning.

What is kept is what devices broadcast publicly and the operating system already
parses: advertised name, 16-bit company IDs, service IDs, appearance, transmit
power and address type, plus whether the frame is an iBeacon or Eddystone beacon.
Nothing else inside manufacturer or service data is read.

Survey places, not people: full Bluetooth addresses exist only in memory during
one scan, to group repeated advertisements; results keep the first three bytes
(``AC:23:3F:xx:xx:xx``). Nothing follows a device from one scan to another.
"""
import asyncio
import csv
import io
import platform
import re
import statistics
import threading
import time
from collections import Counter
from dataclasses import dataclass
from typing import Optional, Tuple

UNAVAILABLE = 'Passive Bluetooth scanning is not available on this system: '
RSSI_UNIT = 'dBm, adapter-reported, uncalibrated'
EDDYSTONE_UUID = '0000feaa-0000-1000-8000-00805f9b34fb'
APPLE = 0x004C
FLAG_PATTERNS = (0x02, 0x04, 0x05, 0x06, 0x1A, 0x1E)
_BASE = re.compile(r'0000([0-9a-f]{4})-0000-1000-8000-00805f9b34fb')
_MAC = re.compile(r'([0-9A-Fa-f]{2})[:-]([0-9A-Fa-f]{2})[:-]([0-9A-Fa-f]{2})[:-][0-9A-Fa-f]{2}[:-][0-9A-Fa-f]{2}[:-][0-9A-Fa-f]{2}')

APPEARANCE_CATEGORIES = {
    'phone or computer': {1, 2},
    'wearable': {3, 13, 17, 18},
    'audio': {33, 34, 37, 41},
    'sensor': {12, 14, 16, 21, 49},
}
SERVICE_CATEGORIES = {
    0x180D: 'wearable', 0x1814: 'wearable', 0x1816: 'wearable',
    0x1809: 'sensor', 0x1810: 'sensor', 0x181A: 'sensor',
    0x184E: 'audio', 0x1850: 'audio',
}


class ScanUnavailable(Exception):
    """Passive scanning cannot run here; the message says why."""


@dataclass(frozen=True)
class Advert:
    address: str
    address_type: Optional[str]
    name: Optional[str]
    manufacturer_ids: Tuple[int, ...]
    service_uuids: Tuple[str, ...]
    appearance: Optional[int]
    tx_power: Optional[int]
    rssi: int
    t: float
    beacon: Optional[str]


def shorten(address):
    match = _MAC.fullmatch(str(address or '').strip())
    if not match:
        return 'unknown'
    return ':'.join(part.upper() for part in match.groups()) + ':xx:xx:xx'


def beacon_kind(manufacturer_data, service_data):
    data = (manufacturer_data or {}).get(APPLE)
    if data and len(data) >= 23 and data[0] == 0x02 and data[1] == 0x15:
        return 'iBeacon'
    if EDDYSTONE_UUID in {str(k).lower() for k in (service_data or {})}:
        return 'Eddystone'
    return None


def short_service(uuid):
    text = str(uuid).lower()
    match = _BASE.fullmatch(text)
    return f'0x{match.group(1).upper()}' if match else text


def category(advert):
    if advert.beacon:
        return 'beacon', f'{advert.beacon} frame'
    if advert.appearance:
        group = advert.appearance >> 6
        for name, groups in APPEARANCE_CATEGORIES.items():
            if group in groups:
                return name, f'appearance category {group}'
        if group:
            return 'other', f'appearance category {group}'
    for uuid in advert.service_uuids:
        short = short_service(uuid)
        if short.startswith('0x') and int(short, 16) in SERVICE_CATEGORIES:
            return SERVICE_CATEGORIES[int(short, 16)], f'service {short}'
    return 'unknown', 'no appearance or recognised service'


def _merge(adverts):
    """One device-level view of a device's advertisements during this scan."""
    def first(values):
        return next((v for v in values if v is not None), None)
    names = [a.name for a in adverts if a.name]
    return Advert(
        address=adverts[0].address,
        address_type=first(a.address_type for a in adverts),
        name=names[-1] if names else None,
        manufacturer_ids=tuple(sorted({m for a in adverts for m in a.manufacturer_ids})),
        service_uuids=tuple(sorted({s.lower() for a in adverts for s in a.service_uuids})),
        appearance=first(a.appearance for a in adverts),
        tx_power=first(a.tx_power for a in reversed(adverts)),
        rssi=max(a.rssi for a in adverts), t=adverts[0].t,
        beacon=first(a.beacon for a in adverts))


def summarise(adverts, seconds, passive):
    groups = {}
    for item in adverts:
        groups.setdefault(re.sub(r'[^0-9A-F]', '', str(item.address).upper()) or str(item.address), []).append(item)
    devices = []
    for items in groups.values():
        merged = _merge(items)
        kind, rule = category(merged)
        levels = [a.rssi for a in items]
        median = statistics.median(levels)
        devices.append({
            'short_address': shorten(merged.address),
            'address_type': merged.address_type,
            'random_address': None if merged.address_type is None else merged.address_type == 'random',
            'name': merged.name,
            'company_ids': [f'0x{m:04X}' for m in merged.manufacturer_ids],
            'services': [short_service(s) for s in merged.service_uuids],
            'appearance': merged.appearance,
            'tx_power': merged.tx_power,
            'rssi_min': min(levels),
            'rssi_median': int(median) if float(median).is_integer() else round(median, 1),
            'rssi_max': max(levels),
            'adverts': len(items),
            'first_s': round(min(a.t for a in items), 1),
            'last_s': round(max(a.t for a in items), 1),
            'category': kind,
            'category_rule': rule,
        })
    devices.sort(key=lambda d: -d['rssi_max'])
    counts = Counter(d['category'] for d in devices)
    return {
        'schema': 1, 'scan_seconds': seconds, 'passive': bool(passive), 'device_count': len(devices),
        'beacon_count': counts.get('beacon', 0), 'category_counts': dict(counts),
        'strongest_rssi_dbm': max((d['rssi_max'] for d in devices), default=None), 'rssi_unit': RSSI_UNIT,
        'devices': devices,
        'notes': [f'About {len(devices)} devices: a device that changes its address appears more than once, and '
                  'devices that did not advertise during the scan are missed.',
                  'Company and service IDs are shown as numbers.',
                  'Passive scan: Veilbreaker only listened. Categories are inferred from what each device advertises.'],
    }


CSV_COLUMNS = ('short_address', 'address_type', 'name', 'category', 'category_rule', 'company_ids', 'services',
               'appearance', 'tx_power', 'rssi_min', 'rssi_median', 'rssi_max', 'adverts', 'first_s', 'last_s')


def ble_csv(result, include_names=False):
    """CSV for export. Device names are left out unless the operator asks for them."""
    columns = [c for c in CSV_COLUMNS if include_names or c != 'name']
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(columns)
    for device in (result or {}).get('devices', []):
        writer.writerow([';'.join(device[c]) if isinstance(device.get(c), list)
                         else '' if device.get(c) is None else device[c] for c in columns])
    return out.getvalue()


# -- platform details -------------------------------------------------------
def _platform_details(platform_data):
    """(appearance, address type) from bleak's platform data, when present.

    BlueZ: (path, properties) with 'Appearance' and 'AddressType'.
    Windows: (sender, (advertisement args, scan-response args)); appearance is AD type
    0x19 in the advertisement's own sections, address type is on the event args.
    """
    appearance = address_type = None
    try:
        if not isinstance(platform_data, tuple) or len(platform_data) < 2:
            return None, None
        second = platform_data[1]
        if isinstance(second, dict):
            value = second.get('Appearance')
            appearance = value if type(value) is int and 0 <= value <= 0xFFFF else None
            kind = second.get('AddressType')
            address_type = kind if kind in ('public', 'random') else None
            return appearance, address_type
        for args in (second if isinstance(second, tuple) else ()):
            if args is None:
                continue
            sections = args.advertisement.get_sections_by_type(0x19)
            for section in sections:
                data = bytes(section.data)
                if len(data) >= 2 and appearance is None:
                    appearance = int.from_bytes(data[:2], 'little')
            kind = getattr(args, 'bluetooth_address_type', None)
            if address_type is None and kind is not None:
                address_type = {0: 'public', 1: 'random'}.get(int(kind))
    except Exception:
        return appearance, address_type
    return appearance, address_type


def advert_from_bleak(device, adv, t):
    appearance, address_type = _platform_details(getattr(adv, 'platform_data', None))
    manufacturer = dict(getattr(adv, 'manufacturer_data', None) or {})
    service_data = dict(getattr(adv, 'service_data', None) or {})
    services = set(str(u).lower() for u in (getattr(adv, 'service_uuids', None) or []))
    services |= {str(u).lower() for u in service_data}
    return Advert(address=str(device.address), address_type=address_type, name=getattr(adv, 'local_name', None) or None,
                  manufacturer_ids=tuple(sorted(int(k) for k in manufacturer)), service_uuids=tuple(sorted(services)),
                  appearance=appearance, tx_power=getattr(adv, 'tx_power', None), rssi=int(adv.rssi), t=round(t, 3),
                  beacon=beacon_kind(manufacturer, service_data))


def _bluez_args():
    from bleak.args.bluez import OrPattern
    from bleak.assigned_numbers import AdvertisementDataType
    return {'or_patterns': [OrPattern(0, AdvertisementDataType.FLAGS, bytes([value])) for value in FLAG_PATTERNS]}


async def _scan(bleak, seconds):
    adverts, started = [], time.monotonic()

    def heard(device, adv):
        adverts.append(advert_from_bleak(device, adv, time.monotonic() - started))

    kwargs = {'detection_callback': heard, 'scanning_mode': 'passive'}
    if platform.system() == 'Linux':
        kwargs['bluez'] = _bluez_args()
    scanner = bleak.BleakScanner(**kwargs)
    await scanner.start()
    try:
        await asyncio.sleep(seconds)
    finally:
        await scanner.stop()
    return adverts


def passive_scan(seconds):
    """Listen for ``seconds``; ScanUnavailable explains any reason it cannot."""
    if platform.system() == 'Darwin':
        raise ScanUnavailable('macOS does not support passive Bluetooth scanning')
    try:
        import bleak
    except ImportError:
        raise ScanUnavailable('the Bluetooth library (bleak) is not installed') from None
    box = {}

    def worker():
        # A fresh thread with its own event loop: no Qt or COM apartment is shared.
        try:
            box['adverts'] = asyncio.run(_scan(bleak, seconds))
        except BaseException as exc:  # reported below, never retried actively
            box['error'] = exc

    thread = threading.Thread(target=worker, name='veilbreaker-ble-passive', daemon=True)
    thread.start()
    thread.join(seconds + 15)
    if thread.is_alive():
        raise ScanUnavailable('the Bluetooth adapter did not finish the scan')
    if 'error' in box:
        error = box['error']
        if platform.system() == 'Linux' and isinstance(error, (FileNotFoundError, ConnectionError)):
            raise ScanUnavailable('the Bluetooth service (BlueZ over D-Bus) is not running or not reachable') from error
        raise ScanUnavailable(str(error) or type(error).__name__)
    return box['adverts']


class BLEScanCollector:
    name = 'ble_scan'

    def __init__(self, seconds, scan=passive_scan):
        self.seconds = seconds
        self.scan = scan

    def collect(self):
        try:
            adverts = self.scan(self.seconds)
        except Exception as exc:
            return {'ble_passive': False}, [UNAVAILABLE + (str(exc) or type(exc).__name__)]
        result = summarise(adverts, self.seconds, True)
        metrics = {'ble_scan': result, 'ble_device_count': result['device_count'],
                   'ble_beacon_count': result['beacon_count'], 'ble_scan_seconds': self.seconds, 'ble_passive': True}
        if result['strongest_rssi_dbm'] is not None:
            metrics['ble_strongest_rssi_dbm'] = result['strongest_rssi_dbm']
        return metrics, []
