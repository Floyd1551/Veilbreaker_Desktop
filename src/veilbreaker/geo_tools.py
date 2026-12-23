"""Offline geographic and antenna-aiming arithmetic. Calculated estimates, never measured evidence."""
import math

from .geodesy import distance_bearing, format_ddm, format_dms, utm
from .rf_tools import Field, Tool

LAT = Field('latitude', 'Latitude (decimal degrees, negative south)', 34.7302, -90, 90)
LON = Field('longitude', 'Longitude (decimal degrees, negative west)', -86.5861, -180, 180)

TOOLS = (
    Tool('distance_bearing', 'Distance and bearing between two points',
         'Great-circle distance and true bearings between two latitude/longitude positions.',
         (Field('lat1', 'Point 1 latitude (decimal degrees)', 34.7302, -90, 90),
          Field('lon1', 'Point 1 longitude (decimal degrees)', -86.5861, -180, 180),
          Field('lat2', 'Point 2 latitude (decimal degrees)', 34.6, -90, 90),
          Field('lon2', 'Point 2 longitude (decimal degrees)', -86.7, -180, 180)),
         'Haversine distance on a sphere of mean radius 6,371,008.8 m; initial bearing from point 1 and from point 2 '
         'back toward point 1, in degrees clockwise from true north. Veilbreaker uses the same formula for cell and '
         'structure distances.',
         'Spherical model: differs from ellipsoidal (survey) distance by up to about 0.5%. Bearings are true, not '
         'magnetic: apply the local magnetic declination before using a compass. Both points are taken as WGS 84.'),
    Tool('coordinates', 'Coordinates: decimal degrees to DMS, DDM and UTM',
         'Show one position as degrees-minutes-seconds, degrees-decimal-minutes and UTM.',
         (LAT, LON),
         'DMS and DDM are rounded to 0.01″ and 0.0001′. UTM uses the WGS 84 ellipsoid, scale 0.9996, false easting '
         '500,000 m and false northing 10,000,000 m in the southern hemisphere, with the Norway and Svalbard zone '
         'exceptions; Krüger series to sixth order.',
         'Coordinates are taken as WGS 84. NAD 83 positions in CONUS differ by about 1–2 m. UTM covers 80° S to 84° N; '
         'polar UPS and MGRS grid references are not calculated.'),
    Tool('dms_to_decimal', 'Coordinates: DMS to decimal degrees',
         'Convert degrees, minutes and seconds with a hemisphere into signed decimal degrees.',
         (Field('degrees', 'Degrees', 86, 0, 180),
          Field('minutes', 'Minutes', 35, 0, 59.999999),
          Field('seconds', 'Seconds', 9.96, 0, 59.999999),
          Field('hemisphere', 'Hemisphere (1 for N or E, −1 for S or W)', -1, -1, 1)),
         'Decimal degrees = hemisphere × (degrees + minutes / 60 + seconds / 3600).',
         'Check the hemisphere: a missing minus sign moves a position to the other side of the Earth. Latitudes '
         'above 90° are rejected.'),
    Tool('downtilt', 'Antenna downtilt and beam footprint',
         'Tilt needed to aim the main beam at a point, and where the vertical −3 dB beam edges reach the ground.',
         (Field('antenna_height', 'Antenna height above its ground (m)', 30, 0.1, 1000),
          Field('target_height', 'Target height above its ground (m)', 1.5, 0, 1000),
          Field('ground_difference', 'Antenna ground minus target ground elevation (m)', 0, -9000, 9000),
          Field('distance', 'Horizontal distance to target (km)', 1, 0.001, 100),
          Field('beamwidth', 'Vertical −3 dB beamwidth (°)', 10, 0.1, 90)),
         'Height difference Δh = antenna height + ground difference − target height. Tilt = atan(Δh / distance). '
         'Inner edge = Δh / tan(tilt + beamwidth / 2); outer edge = Δh / tan(tilt − beamwidth / 2) when that angle '
         'is below the horizontal.',
         'Flat-earth geometry over level ground: beyond about 5 km, Earth curvature (about d²/17 m at k = 4/3, d in '
         'km) and terrain change the result. The total tilt combines electrical and mechanical tilt; real antenna '
         'patterns have side lobes and nulls, and the −3 dB edges are not the coverage limit.'),
)

REGISTRY = {tool.key: tool for tool in TOOLS}


def _values(tool, inputs):
    values = {}
    for field in tool.fields:
        raw = inputs.get(field.key)
        try:
            value = float(raw)
        except (TypeError, ValueError, OverflowError):
            raise ValueError(f'{field.label}: enter a number.') from None
        if isinstance(raw, bool) or not math.isfinite(value) or not field.minimum <= value <= field.maximum:
            raise ValueError(f'{field.label}: enter a finite value from {field.minimum:g} to {field.maximum:g}.')
        values[field.key] = value
    return values


def calculate(tool_id, inputs):
    if tool_id not in REGISTRY:
        raise ValueError('Unknown calculator.')
    tool = REGISTRY[tool_id]
    v = _values(tool, inputs)
    outputs, notes = {}, []
    if tool_id == 'distance_bearing':
        distance, bearing = distance_bearing(v['lon1'], v['lat1'], v['lon2'], v['lat2'])
        outputs['Great-circle distance (km)'] = distance / 1000
        if bearing is None:
            notes.append('Bearing undefined: the points coincide.')
        else:
            outputs['Initial bearing (° true)'] = bearing
            outputs['Bearing back from point 2 (° true)'] = distance_bearing(v['lon2'], v['lat2'], v['lon1'], v['lat1'])[1]
    elif tool_id == 'coordinates':
        lat, lon = v['latitude'], v['longitude']
        notes.append(f"DMS: {format_dms(lat, 'lat')}, {format_dms(lon, 'lon')}")
        notes.append(f"DDM: {format_ddm(lat, 'lat')}, {format_ddm(lon, 'lon')}")
        grid = utm(lat, lon)
        if grid is None:
            notes.append('Outside UTM (80° S to 84° N); UPS is not calculated.')
        else:
            zone, band, easting, northing = grid
            outputs = {'UTM zone': zone, 'UTM easting (m)': easting, 'UTM northing (m)': northing}
            notes.append(f'UTM: {zone}{band} {easting:.1f} E {northing:.1f} N (WGS 84)')
    elif tool_id == 'dms_to_decimal':
        if v['hemisphere'] not in (1.0, -1.0):
            raise ValueError('Hemisphere: enter 1 for N or E, or −1 for S or W.')
        value = v['degrees'] + v['minutes'] / 60 + v['seconds'] / 3600
        if value > 180:
            raise ValueError('The position is beyond 180°.')
        outputs['Decimal degrees'] = v['hemisphere'] * value
        if value > 90:
            notes.append('Valid only as a longitude: latitudes cannot exceed 90°.')
    else:
        rise = v['antenna_height'] + v['ground_difference'] - v['target_height']
        if rise <= 0:
            raise ValueError('The antenna is not above the target; enter heights and ground difference again.')
        run = v['distance'] * 1000
        tilt = math.degrees(math.atan(rise / run))
        half = v['beamwidth'] / 2
        outputs['Downtilt to target (°)'] = tilt
        outputs['Height difference (m)'] = rise
        lower = tilt + half
        outputs['Inner −3 dB edge (km)'] = 0.0 if lower >= 90 else rise / math.tan(math.radians(lower)) / 1000
        if tilt - half > 0:
            outputs['Outer −3 dB edge (km)'] = rise / math.tan(math.radians(tilt - half)) / 1000
        else:
            notes.append('Outer −3 dB edge: at or above the horizon, so the upper half of the beam does not reach the ground.')
    snapshot = {'tool_id': tool_id, 'version': 1, 'title': tool.title, 'kind': 'calculated estimate',
                'inputs': v, 'input_labels': {f.key: f.label for f in tool.fields},
                'outputs': outputs, 'method': tool.method, 'limitations': tool.limitations}
    if notes:
        snapshot['result_notes'] = notes
    return snapshot
