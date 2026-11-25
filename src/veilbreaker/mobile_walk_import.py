"""Strict, bounded reader for independent mobile walk-test journals."""
import hashlib
import json
import math
import uuid
from pathlib import Path

from .android_capture import MAX_BYTES, require, utc, validate_location


def _unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'Duplicate JSON key in walk session')
        result[key] = value
    return result


def _finite(value, depth=0):
    require(depth <= 18, 'Walk data is too deeply nested')
    if isinstance(value, dict):
        require(len(value) <= 256, 'Too many walk fields')
        for key, child in value.items():
            require(isinstance(key, str) and 0 < len(key) <= 128 and not any(ord(c) < 32 for c in key), 'Invalid walk field')
            _finite(child, depth + 1)
    elif isinstance(value, list):
        require(len(value) <= 1000, 'Too many walk values')
        for child in value: _finite(child, depth + 1)
    elif isinstance(value, str):
        require(len(value) <= 8192 and not any(ord(c) < 32 and c not in '\n\t' for c in value), 'Invalid walk text')
    elif value is not None and type(value) is not bool:
        require(type(value) in (int, float) and math.isfinite(value), 'Invalid walk value')


def _int(value, low=0, high=10**15):
    return type(value) is int and low <= value <= high


def validate_walk(walk):
    try:
        require(isinstance(walk, dict), 'Walk session must be an object')
        _finite(walk)
        require(walk.get('format') == 'veilbreaker.mobile.walk' and type(walk.get('schema_version')) is int and walk['schema_version'] == 1, 'Unsupported walk format/version')
        sid = walk.get('session_id')
        require(isinstance(sid, str) and str(uuid.UUID(sid)) == sid, 'Invalid walk session ID')
        utc(walk.get('started_utc'))
        status = walk.get('status')
        require(status in ('recording', 'completed', 'interrupted'), 'Invalid walk status')
        if status == 'recording': require('ended_utc' not in walk, 'Recording walk has an end timestamp')
        else: utc(walk.get('ended_utc'))
        samples = walk.get('samples')
        require(isinstance(samples, list) and len(samples) <= 1000, 'Invalid walk samples')
        previous = -1
        for sample in samples:
            require(isinstance(sample, dict), 'Invalid walk sample')
            require(len(json.dumps(sample, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode('utf-8')) <= 65536, 'Walk sample too large')
            utc(sample.get('received_utc'))
            elapsed = sample.get('elapsed_realtime_ms')
            require(_int(elapsed) and elapsed > previous, 'Invalid walk sample ordering')
            previous = elapsed
            require(all(k in sample for k in ('location', 'cellular', 'wifi')), 'Missing walk observation')
            loc = sample['location']
            if loc is not None:
                validate_location(loc)
                require(loc.get('source') == 'phone', 'Walk location source must be phone')
                if loc.get('status') == 'available':
                    age, tick = loc.get('fix_age_ms'), loc.get('fix_elapsed_realtime_ms')
                    require(_int(age) and _int(tick) and tick <= elapsed and age == elapsed - tick and type(loc.get('mock')) is bool, 'Invalid walk location timing')
            cell = sample['cellular']
            if cell is not None:
                require(isinstance(cell, dict) and cell.get('source') == 'android_cell_info' and isinstance(cell.get('timing_note'), str) and bool(cell['timing_note'].strip()), 'Invalid cellular provenance')
                utc(cell.get('response_received_utc'))
                cells = cell.get('cells'); status = cell.get('status')
                require(status in ('available','empty','timeout','unavailable','not_selected') and isinstance(cells, list) and len(cells) <= 256 and ((status == 'available') == bool(cells)), 'Invalid cellular observations')
                for item in cells:
                    require(isinstance(item, dict) and isinstance(item.get('radio'), str) and item['radio'] and isinstance(item.get('identity'), dict) and isinstance(item.get('signal'), dict), 'Invalid cellular observation')
                    if item.get('age_ms') is not None: require(_int(item['age_ms']), 'Invalid cellular age')
            wifi = sample['wifi']
            if wifi is not None:
                require(isinstance(wifi, dict) and wifi.get('source') == 'cached_android_scan' and isinstance(wifi.get('timing_note'), str) and bool(wifi['timing_note'].strip()), 'Invalid Wi-Fi provenance')
                scans = wifi.get('results'); status = wifi.get('status')
                require(status in ('available','empty','unavailable','not_selected') and isinstance(scans, list) and len(scans) <= 80 and ((status == 'available') == bool(scans)), 'Invalid Wi-Fi observations')
                for scan in scans:
                    require(isinstance(scan, dict), 'Invalid Wi-Fi observation')
                    for key in ('ssid','bssid'):
                        v = scan.get(key)
                        require(v is None or isinstance(v, str) and len(v) <= 256 and not any(ord(c) < 32 for c in v), 'Invalid Wi-Fi identity')
                    if scan.get('frequency_mhz') is not None: require(_int(scan['frequency_mhz'], 1, 100000), 'Invalid Wi-Fi frequency')
                    if scan.get('rssi_dbm') is not None: require(_int(scan['rssi_dbm'], -160, 0), 'Invalid Wi-Fi signal')
                    tick, age = scan.get('scan_elapsed_realtime_us'), scan.get('age_ms')
                    if tick is not None: require(_int(tick, 0, elapsed * 1000), 'Invalid Wi-Fi timestamp')
                    if age is not None: require(_int(age) and tick is not None and age == elapsed - tick // 1000, 'Invalid Wi-Fi age')
        return walk
    except (TypeError, KeyError, OverflowError, RecursionError, AttributeError) as exc:
        raise ValueError('Invalid walk data') from exc


def parse_walk_bytes(raw):
    require(isinstance(raw, bytes) and len(raw) <= MAX_BYTES, 'Walk source must be at most 16 MiB')
    try:
        walk = json.loads(raw.decode('utf-8-sig'), object_pairs_hook=_unique,
            parse_constant=lambda value: (_ for _ in ()).throw(ValueError('Nonfinite walk number')))
        validate_walk(walk)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError('Invalid walk JSON') from exc
    return {'walk': walk, 'raw_bytes': raw, 'sha256': hashlib.sha256(raw).hexdigest()}


def load_walk(path):
    with Path(path).open('rb') as source: raw = source.read(MAX_BYTES + 1)
    return parse_walk_bytes(raw)
