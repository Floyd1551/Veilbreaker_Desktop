"""Operator-supplied NOAA Weather Radio transmitter list, for candidate matching.

Veilbreaker bundles no transmitter list: no NWS download with transmitter
coordinates could be verified. The operator imports a CSV with the columns
``call_sign, frequency_mhz, site, latitude, longitude`` (optional ``power_w``,
``source``). It is validated, stored with its SHA-256, and labelled an
operator-supplied reference.

A match is only a *candidate*: Veilbreaker does not decode the station
identification, so a channel heard near a listed transmitter may come from a
different, more distant or unlisted one.
"""
import csv
import datetime as _dt
import hashlib
import io
import json
import math
import re
from pathlib import Path

FREQUENCIES = (162.400, 162.425, 162.450, 162.475, 162.500, 162.525, 162.550)
LABEL = 'operator-supplied reference'
REQUIRED = ('call_sign', 'frequency_mhz', 'site', 'latitude', 'longitude')
MAX_ROWS = 5000
_CALL = re.compile(r'[A-Z0-9]{3,6}')


def _store(root):
    return Path(root) / 'noaa-weather-radio' / 'transmitters.json'


def _number(text, name, row, low, high):
    try:
        value = float(str(text).strip())
    except ValueError:
        raise ValueError(f'Row {row}: {name} "{text}" is not a number.') from None
    if not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f'Row {row}: {name} {value:g} is outside {low:g} to {high:g}.')
    return value


def _validate_row(item, row):
    call = str(item.get('call_sign', '')).strip().upper()
    if not _CALL.fullmatch(call):
        raise ValueError(f'Row {row}: call sign "{item.get("call_sign", "")}" must be 3–6 letters and digits.')
    try:
        freq = float(str(item.get('frequency_mhz', '')).strip())
    except ValueError:
        freq = float('nan')
    match = next((f for f in FREQUENCIES if abs(f - freq) <= 0.0005), None)
    if match is None:
        raise ValueError(f'Row {row}: frequency "{item.get("frequency_mhz", "")}" is not one of the seven NOAA '
                         'Weather Radio channels (162.400–162.550 MHz).')
    site = str(item.get('site', '')).strip()[:200]
    lat = _number(item.get('latitude', ''), 'latitude', row, -90, 90)
    lon = _number(item.get('longitude', ''), 'longitude', row, -180, 180)
    power = str(item.get('power_w', '') or '').strip()
    power_w = None
    if power:
        power_w = _number(power, 'power', row, 0, 1e7)
        if power_w <= 0:
            raise ValueError(f'Row {row}: power must be greater than 0 W.')
    return {'call_sign': call, 'frequency_mhz': match, 'site': site, 'latitude': lat, 'longitude': lon,
            'power_w': power_w, 'source': str(item.get('source', '') or '').strip()[:300]}


def parse_csv(text):
    """Validated transmitter rows; ValueError names the first bad row (header is row 1)."""
    reader = csv.DictReader(io.StringIO(text.lstrip('\ufeff'), newline=''))
    fields = [(name or '').strip().lower() for name in (reader.fieldnames or [])]
    missing = [name for name in REQUIRED if name not in fields]
    if missing:
        raise ValueError('Missing column' + ('s' if len(missing) > 1 else '') + ': ' + ', '.join(missing) + '.')
    rows = []
    for index, raw in enumerate(reader, 2):
        if len(rows) >= MAX_ROWS:
            raise ValueError(f'More than {MAX_ROWS} transmitters; split the list.')
        item = {(key or '').strip().lower(): value for key, value in raw.items() if key is not None}
        if not any(str(v or '').strip() for v in item.values()):
            continue
        rows.append(_validate_row(item, index))
    if not rows:
        raise ValueError('The file lists no transmitters.')
    return rows


def import_reference(root, csv_path, source_text):
    from .recovery import atomic_json
    data = Path(csv_path).read_bytes()
    rows = parse_csv(data.decode('utf-8-sig'))
    stored = {'schema': 1, 'label': LABEL, 'imported': _dt.datetime.now(_dt.timezone.utc).isoformat(timespec='seconds'),
              'source': str(source_text or '').strip()[:300], 'file_name': Path(csv_path).name,
              'sha256': hashlib.sha256(data).hexdigest(), 'transmitters': rows}
    path = _store(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_json(path, stored)
    return stored


def load_reference(root):
    """The stored list, re-validated; None when missing or not valid."""
    try:
        stored = json.loads(_store(root).read_text(encoding='utf-8'))
        if not isinstance(stored, dict) or stored.get('schema') != 1 or not isinstance(stored.get('transmitters'), list):
            return None
        stored['transmitters'] = [_validate_row(row, index) for index, row in enumerate(stored['transmitters'], 2)]
        return stored if stored['transmitters'] else None
    except (OSError, ValueError, TypeError, AttributeError):
        return None


def candidates(reference, frequency_mhz, lat, lon, limit=3, radius_km=150.0):
    """Listed transmitters on this channel within ``radius_km``, nearest first."""
    from .geodesy import distance_bearing
    found = []
    for tx in (reference or {}).get('transmitters', []):
        if abs(tx['frequency_mhz'] - frequency_mhz) > 0.0005:
            continue
        metres, bearing = distance_bearing(lon, lat, tx['longitude'], tx['latitude'])
        if metres / 1000.0 <= radius_km:
            found.append({'call_sign': tx['call_sign'], 'site': tx['site'], 'distance_km': round(metres / 1000.0, 1),
                          'bearing_deg': None if bearing is None else round(bearing) % 360, 'power_w': tx['power_w']})
    found.sort(key=lambda c: c['distance_km'])
    return found[:limit]
