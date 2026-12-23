"""Shared geographic arithmetic: great-circle distance/bearing, coordinate formats and UTM (WGS 84)."""
import math

MEAN_RADIUS_M = 6371008.8
_A = 6378137.0
_F = 1 / 298.257223563
_K0 = 0.9996
_BANDS = 'CDEFGHJKLMNPQRSTUVWX'


def distance_bearing(lon1, lat1, lon2, lat2):
    """Great-circle distance (m) on the mean sphere and initial bearing (° true, ``None`` within 1 mm)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    distance = 2 * MEAN_RADIUS_M * math.asin(math.sqrt(min(1, max(0, h))))
    bearing = (math.degrees(math.atan2(math.sin(dl) * math.cos(p2),
                                       math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl))) + 360) % 360
    return distance, bearing if distance > 0.001 else None


def _hemisphere(value, axis):
    return ('N' if value >= 0 else 'S') if axis == 'lat' else ('E' if value >= 0 else 'W')


def format_dms(value, axis):
    """``34° 43′ 48.72″ N``; seconds rounded to 0.01 with carries."""
    hundredths = round(abs(value) * 360000)
    degrees, rest = divmod(hundredths, 360000)
    minutes, seconds = divmod(rest, 6000)
    return f'{degrees}° {minutes:02d}′ {seconds // 100:02d}.{seconds % 100:02d}″ {_hemisphere(value, axis)}'


def format_ddm(value, axis):
    """``34° 43.8120′ N``; minutes rounded to 0.0001 with carries."""
    units = round(abs(value) * 600000)
    degrees, rest = divmod(units, 600000)
    return f'{degrees}° {rest // 10000:02d}.{rest % 10000:04d}′ {_hemisphere(value, axis)}'


def utm_zone(lat, lon):
    zone = min(int((lon + 180) // 6) + 1, 60)
    if 56 <= lat < 64 and 3 <= lon < 12:
        return 32
    if 72 <= lat < 84 and 0 <= lon < 42:
        return 31 if lon < 9 else 33 if lon < 21 else 35 if lon < 33 else 37
    return zone


def utm(lat, lon):
    """``(zone, band, easting, northing)`` on WGS 84, or ``None`` outside 80° S to 84° N.

    Krüger series to sixth order in n (Karney 2011); sub-millimetre within a zone.
    """
    if not -80 <= lat < 84 or not -180 <= lon <= 180:
        return None
    zone = utm_zone(lat, lon)
    band = _BANDS[min(int((lat + 80) // 8), 19)]
    n = _F / (2 - _F)
    big_a = _A / (1 + n) * (1 + n ** 2 / 4 + n ** 4 / 64 + n ** 6 / 256)
    alpha = (n / 2 - 2 * n ** 2 / 3 + 5 * n ** 3 / 16 + 41 * n ** 4 / 180 - 127 * n ** 5 / 288 + 7891 * n ** 6 / 37800,
             13 * n ** 2 / 48 - 3 * n ** 3 / 5 + 557 * n ** 4 / 1440 + 281 * n ** 5 / 630 - 1983433 * n ** 6 / 1935360,
             61 * n ** 3 / 240 - 103 * n ** 4 / 140 + 15061 * n ** 5 / 26880 + 167603 * n ** 6 / 181440,
             49561 * n ** 4 / 161280 - 179 * n ** 5 / 168 + 6601661 * n ** 6 / 7257600,
             34729 * n ** 5 / 80640 - 3418889 * n ** 6 / 1995840,
             212378941 * n ** 6 / 319334400)
    e = 2 * math.sqrt(n) / (1 + n)
    phi = math.radians(lat)
    lam = math.radians(lon - (zone * 6 - 183))
    t = math.sinh(math.atanh(math.sin(phi)) - e * math.atanh(e * math.sin(phi)))
    xi = math.atan2(t, math.cos(lam))
    eta = math.atanh(math.sin(lam) / math.sqrt(1 + t * t))
    easting = 500000 + _K0 * big_a * (eta + sum(a * math.cos(2 * j * xi) * math.sinh(2 * j * eta)
                                               for j, a in enumerate(alpha, 1)))
    northing = _K0 * big_a * (xi + sum(a * math.sin(2 * j * xi) * math.cosh(2 * j * eta)
                                       for j, a in enumerate(alpha, 1)))
    if lat < 0:
        northing += 10000000
    return zone, band, easting, northing
