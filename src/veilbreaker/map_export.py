"""Survey map export: CSV, KML and GeoJSON with each run's values, their kind (measured, calculated,
estimated) and provenance.

Positions keep their kind: a GPS fix is measured, an operator placement is
operator-confirmed. Run metrics are per run, not per fix; a metric that was not
measured stays absent (an empty CSV cell), never zero.
"""
import copy
import csv
import html
import io
import re
import json
import xml.etree.ElementTree as ET

from .survey_metrics import METRICS, clean_metrics, metric_kind, metric_scale, point_metric, provenance_label
from .survey_observation_export import _safe

KML_NS = 'http://www.opengis.net/kml/2.2'
BASE_COLUMNS = ('run_id', 'label', 'observation_id', 'latitude', 'longitude', 'position_source', 'position_kind',
                'location_quality', 'horizontal_accuracy_m', 'time_utc', 'measurement_scope')
RUN_SCOPE = 'per run, not per point'
PLACEMENT_NOTE = 'Operator placement — not a GPS fix'
MOCK_NOTE = 'Mock location — not a measurement'
XML_INVALID = re.compile('[^\x09\x0a\x0d\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]')


def _position(props):
    """(source, kind) for a feature: never 'measured' for a mock or questionable fix."""
    if props.get('manual'):
        return 'Operator placement', 'operator-confirmed'
    reporter = props.get('provider') or props.get('source')
    source = 'GPS fix' if not reporter or 'gps' in str(reporter).lower() else f'Location fix ({reporter})'
    quality = props.get('quality') or {}
    if props.get('mock'):
        return source, 'mock — not a measurement'
    if not quality.get('qualified', True):
        return source, f"measured (questionable: {quality.get('label') or 'unqualified'})"
    return source, 'measured'


def _measurements(model, run_id):
    values = clean_metrics((model.get('run_metrics') or {}).get(run_id) or {})
    contexts = (model.get('run_context') or {}).get(run_id) or {}
    out = {}
    for key in METRICS:
        if key in values:
            label, unit = METRICS[key]
            out[key] = {'value': values[key], 'unit': unit, 'label': label, 'kind': metric_kind(key),
                        'provenance': provenance_label(contexts.get(key))}
    return out


def export_rows(model, feature_ids):
    by_id = {f['id']: f for f in model['features']['features']}
    rows = []
    for feature_id in feature_ids:
        feature = by_id.get(feature_id)
        if feature is None:
            continue
        props = feature.get('properties') or {}
        lon, lat = feature['geometry']['coordinates'][:2]
        manual = bool(props.get('manual'))
        quality = props.get('quality') or {}
        position_source, position_kind = _position(props)
        rows.append({
            'run_id': props.get('run_id'), 'label': props.get('label'), 'observation_id': props.get('observation_id'),
            'latitude': lat, 'longitude': lon,
            'position_source': position_source,
            'position_kind': position_kind,
            'location_quality': quality.get('label'),
            'horizontal_accuracy_m': props.get('horizontal_accuracy_m'),
            'time_utc': props.get('placed_utc') if manual else props.get('fix_utc'),
            'measurements': _measurements(model, props.get('run_id')),
        })
        rows[-1]['measurement_scope'] = RUN_SCOPE if rows[-1]['measurements'] else None
    return rows


def _number(value):
    # 15 significant digits: coordinates keep their recorded precision (format 'g' kept 6,
    # moving points about 40 m) and whole values stay whole ("-95", not "-95.0").
    return format(value, '.15g')


def _cell(value):
    if value is None:
        return ''
    if isinstance(value, bool):
        return _safe(str(value))
    if isinstance(value, (int, float)):
        return _number(value)
    return _safe(value)


def _heading(key, unit):
    kind = metric_kind(key)
    return f'{key} ({unit})' if kind == 'measured' else f'{key} ({unit}, {kind})'


def _kind_suffix(kind):
    return '' if kind == 'measured' else f' ({kind})'


def to_csv(rows):
    keys = [key for key in METRICS if any(key in row['measurements'] for row in rows)]
    header = list(BASE_COLUMNS)
    for key in keys:
        header += [_heading(key, METRICS[key][1]), f'{key} source']
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator='\n')
    writer.writerow(header)
    for row in rows:
        line = [_cell(row.get(column)) for column in BASE_COLUMNS]
        for key in keys:
            measured = row['measurements'].get(key)
            line += [_cell(measured['value']), _cell(measured['provenance'])] if measured else ['', '']
        writer.writerow(line)
    return buffer.getvalue()


def kml_color(hex_rgb):
    """'#rrggbb' -> KML 'aabbggrr', fully opaque."""
    value = hex_rgb.lstrip('#')
    return 'ff' + value[4:6] + value[2:4] + value[0:2]


def _text(value):
    text = '' if value is None else (_number(value) if isinstance(value, float) else str(value))
    return XML_INVALID.sub('', text)


def to_kml(rows, metric_key, model):
    ET.register_namespace('', KML_NS)
    q = lambda tag: f'{{{KML_NS}}}{tag}'
    root = ET.Element(q('kml'))
    document = ET.SubElement(root, q('Document'))
    ET.SubElement(document, q('name')).text = 'Veilbreaker survey export'
    ET.SubElement(document, q('description')).text = (
        'Positions are GPS fixes (measured) or operator placements (operator-confirmed). '
        'Measurements are per run, not per fix. Coordinates are WGS 84 longitude, latitude.')
    scale = metric_scale(model, metric_key) if metric_key else None
    for row in rows:
        placemark = ET.SubElement(document, q('Placemark'))
        ET.SubElement(placemark, q('name')).text = _text(row['label'])
        lines = [PLACEMENT_NOTE] if row['position_kind'] == 'operator-confirmed' else (
            [MOCK_NOTE] if row['position_kind'].startswith('mock') else [])
        lines.append(f"Position: {row['position_source']} ({row['position_kind']})")
        if row.get('location_quality'):
            lines.append(f"Location quality: {row['location_quality']}")
        for measured in row['measurements'].values():
            lines.append(f"{measured['label']}: {_text(measured['value'])} {measured['unit']}{_kind_suffix(measured['kind'])}"
                         f" — {measured['provenance']}")
        if not row['measurements']:
            lines.append('No run measurements recorded.')
        # Google Earth renders descriptions as HTML: escape every line, join with <br>.
        ET.SubElement(placemark, q('description')).text = '<br>'.join(html.escape(_text(line)) for line in lines)
        if scale is not None:
            point = point_metric(model, row['run_id'], metric_key, scale)
            if point:
                style = ET.SubElement(placemark, q('Style'))
                icon = ET.SubElement(style, q('IconStyle'))
                ET.SubElement(icon, q('color')).text = kml_color(point['color'])
        extended = ET.SubElement(placemark, q('ExtendedData'))
        fields = [(column, row.get(column)) for column in BASE_COLUMNS]
        for key, measured in row['measurements'].items():
            fields += [(_heading(key, measured['unit']), measured['value']), (f'{key} source', measured['provenance'])]
        for name, value in fields:
            data = ET.SubElement(extended, q('Data'), name=name)
            ET.SubElement(data, q('value')).text = _text(value)
        geometry = ET.SubElement(placemark, q('Point'))
        ET.SubElement(geometry, q('coordinates')).text = f"{_text(row['longitude'])},{_text(row['latitude'])},0"
    return ET.tostring(root, encoding='unicode', xml_declaration=True) + '\n'


def to_geojson(model, feature_ids):
    allowed = set(feature_ids)
    features = []
    for feature in model['features']['features']:
        if feature['id'] not in allowed:
            continue
        copied = copy.deepcopy(feature)
        copied['properties']['measurements'] = _measurements(model, copied['properties'].get('run_id'))
        features.append(copied)
    return json.dumps({'type': 'FeatureCollection', 'features': features},
                      ensure_ascii=False, allow_nan=False, indent=2) + '\n'
