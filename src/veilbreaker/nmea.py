"""USB GPS receivers that stream NMEA 0183 over a serial port.

Read-only: the port is opened and read; nothing is written to it. Only sentences
with a valid checksum are used. A position is reported only from a GGA with a fix
(quality > 0) or an RMC with status A; anything else leaves the location unknown.
"""
import time
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .core import Collector

KNOT_MPS = 0.514444


def _checked_fields(line: str) -> Optional[List[str]]:
    """The comma-separated fields of one sentence, or None unless its checksum is valid."""
    text = line.strip()
    if not text.startswith('$') or '*' not in text or not text.isascii():
        return None
    body, _, checksum = text[1:].rpartition('*')
    if len(checksum) != 2:
        return None
    try:
        expected = int(checksum, 16)
    except ValueError:
        return None
    actual = 0
    for char in body:
        actual ^= ord(char)
    if actual != expected:
        return None
    fields = body.split(',')
    return fields if len(fields[0]) == 5 and fields[0].isalpha() else None


def _number(text: str, kind=float):
    try:
        return kind(text) if text not in ('', None) else None
    except ValueError:
        return None


def _degrees(value: str, hemisphere: str, width: int) -> Optional[float]:
    """ddmm.mmmm (latitude) or dddmm.mmmm (longitude) to signed decimal degrees."""
    if not value or hemisphere not in ('N', 'S', 'E', 'W') or len(value.split('.')[0]) != width + 2:
        return None
    degrees, minutes = _number(value[:width]), _number(value[width:])
    if degrees is None or minutes is None or minutes >= 60:
        return None
    result = degrees + minutes / 60.0
    limit = 90 if width == 2 else 180
    if result > limit:
        return None
    return round(-result if hemisphere in ('S', 'W') else result, 7)


# GGA field 6. 7 (manual input) and 8 (simulation) are not measurements; 6 is dead reckoning.
GGA_QUALITY = {1: 'gps', 2: 'dgps', 3: 'pps', 4: 'rtk_fixed', 5: 'rtk_float', 6: 'estimated', 7: 'manual', 8: 'simulated'}
NOT_MEASURED = ('manual', 'simulated')
# RMC field 12 (NMEA 2.3 and later): E estimated; M manual, S simulator and N not valid give no position.
RMC_REJECT = ('M', 'S', 'N')


def parse_sentences(lines: Iterable[str]) -> Dict[str, Any]:
    m: Dict[str, Any] = {}
    rejected = False
    for line in lines:
        fields = _checked_fields(line if isinstance(line, str) else line.decode('ascii', 'replace'))
        if not fields:
            continue
        kind = fields[0][2:]
        if kind == 'GGA' and len(fields) >= 10:
            quality = _number(fields[6], int)
            if not quality:
                m.setdefault('gps_fix', False)
                continue
            label = GGA_QUALITY.get(quality, f'code {quality}')
            m['gps_fix_quality'] = label
            if label in NOT_MEASURED or quality not in GGA_QUALITY:
                rejected = True
                continue
            if label == 'estimated':
                m['gps_position_kind'] = 'estimated'
            lat, lon = _degrees(fields[2], fields[3], 2), _degrees(fields[4], fields[5], 3)
            if lat is None or lon is None:
                continue
            m.update(gps_lat=lat, gps_lon=lon, gps_fix=True)
            for key, text, kind_ in (('gps_satellites', fields[7], int), ('gps_hdop', fields[8], float),
                                     ('gps_alt_m', fields[9], float)):
                value = _number(text, kind_)
                if value is not None:
                    m[key] = value
        elif kind == 'RMC' and len(fields) >= 9:
            if fields[2] != 'A':
                continue
            mode = fields[12] if len(fields) > 12 else ''
            if mode in RMC_REJECT:
                rejected = True
                continue
            if mode == 'E':
                m['gps_position_kind'] = 'estimated'
            lat, lon = _degrees(fields[3], fields[4], 2), _degrees(fields[5], fields[6], 3)
            if lat is not None and lon is not None:
                m.setdefault('gps_lat', lat)
                m.setdefault('gps_lon', lon)
                m['gps_fix'] = True
            speed, track = _number(fields[7]), _number(fields[8])
            if speed is not None:
                m['gps_speed_mps'] = round(speed * KNOT_MPS, 2)
            if track is not None:
                m['gps_track_deg'] = track
        elif kind == 'GSA' and len(fields) >= 3:
            mode = _number(fields[2], int)
            if mode in (1, 2, 3):
                m['gps_mode'] = mode
                if mode == 1:
                    m['gps_fix'] = False
    if rejected:
        m['gps_fix'] = False
    if m:
        m['gps_source'] = 'nmea_serial'
        if not m.get('gps_fix'):
            for key in ('gps_lat', 'gps_lon', 'gps_alt_m', 'gps_speed_mps', 'gps_track_deg', 'gps_position_kind'):
                m.pop(key, None)
        else:
            m.setdefault('gps_position_kind', 'measured')
    return m


class NMEASerialCollector(Collector):
    name = 'gps_serial'

    def __init__(self, port: str, baud: int = 9600, timeout_s: float = 3.0):
        self.port, self.baud, self.timeout_s = port, int(baud), float(timeout_s)

    def collect(self) -> Tuple[Dict[str, Any], List[str]]:
        try:
            import serial  # type: ignore
            handle = serial.Serial(self.port, self.baud, timeout=min(0.5, self.timeout_s))
        except Exception as exc:  # ImportError, SerialException, OSError
            return {}, [f'GPS port {self.port} could not be opened: {exc}; location remains unknown.']
        lines: List[str] = []
        seen = set()
        deadline = time.monotonic() + self.timeout_s
        try:
            while time.monotonic() < deadline and not {'GGA', 'RMC'} <= seen:
                raw = handle.readline()
                if not raw:
                    continue
                line = raw.decode('ascii', 'replace').strip()
                lines.append(line)
                if _checked_fields(line):
                    seen.add(line[3:6])
        except Exception as exc:
            return {}, [f'GPS port {self.port} read failed: {exc}; location remains unknown.']
        finally:
            try:
                handle.close()
            except Exception:
                pass
        metrics = parse_sentences(lines)
        if metrics.get('gps_fix_quality') in NOT_MEASURED:
            return metrics, [f"GPS port {self.port} reported a {metrics['gps_fix_quality']} position, not a measured fix; "
                             'location remains unknown.']
        if 'gps_lat' not in metrics:
            return metrics, [f'GPS port {self.port} gave no position within {self.timeout_s:g} s; location remains unknown.']
        if metrics.get('gps_position_kind') == 'estimated':
            return metrics, [f'GPS port {self.port} reported an estimated (dead-reckoning) position, not a measured fix.']
        return metrics, []
