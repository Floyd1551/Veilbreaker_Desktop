"""Charts for calculator results.

Every plotted value comes from ``field_tools.calculate`` (curves re-run the
calculator over a sweep) or from the snapshot's own inputs and outputs
(budgets, layouts and scales). Charts describe calculated estimates only;
nothing here is a measurement.
"""
import math

from . import field_tools

NOTICE = 'Calculated from entered values · not a measurement'
SWEEP_POINTS = 41


def _fmt(value):
    return format(value, '.4g')


# tool id -> (swept input, x source, y output, title, x label, y label, log x, log y)
# x source is ('input', key) or ('output', key).
_CURVES = {
    'fspl': ('distance', ('input', 'distance'), 'Free-space path loss (dB)', 'Free-space path loss over distance',
             'Distance (km)', 'Path loss (dB)', True, False),
    'noise': ('bandwidth', ('input', 'bandwidth'), 'Thermal noise (dBm)', 'Thermal noise over bandwidth',
              'Noise bandwidth (MHz)', 'Thermal noise (dBm)', True, False),
    'cable_loss': ('length', ('input', 'length'), 'Total feed loss (dB)', 'Feed loss over cable length',
                   'Cable length (m)', 'Total feed loss (dB)', False, False),
    'return_loss': ('return_loss', ('output', 'VSWR'), 'Reflected power (%)', 'Reflected power over VSWR',
                    'VSWR (ratio to 1)', 'Reflected power (%)', True, False),
    'vswr': ('vswr', ('input', 'vswr'), 'Reflected power (%)', 'Reflected power over VSWR',
             'VSWR (ratio to 1)', 'Reflected power (%)', True, False),
    'polarization': ('angle', ('input', 'angle'), 'Relative received power (%)', 'Received power over polarization angle',
                     'Polarization angle difference (degrees)', 'Relative received power (%)', False, False),
    'tcp_bdp': ('rtt', ('input', 'rtt'), 'Bandwidth-delay product (bytes)', 'Bandwidth-delay product over round-trip time',
                'Round-trip time (ms)', 'Bandwidth-delay product (bytes)', True, True),
    'tcp_window_rate': ('rtt', ('input', 'rtt'), 'Window-limited rate (Mbit/s)', 'Window-limited rate over round-trip time',
                        'Round-trip time (ms)', 'Window-limited rate (Mbit/s)', True, True),
}


def _sweep_values(field, value, log):
    if log:
        if value <= 0:
            return [value]
        low, high = math.log10(value * .1), math.log10(value * 10)
        raw = [10 ** (low + (high - low) * i / (SWEEP_POINTS - 1)) for i in range(SWEEP_POINTS)]
    else:
        low = 0.0 if field.key == 'angle' else field.minimum
        high = 90.0 if field.key == 'angle' else (2 * value if value > low else 2 * field.default)
        raw = [low + (high - low) * i / (SWEEP_POINTS - 1) for i in range(SWEEP_POINTS)]
    clamped = {min(field.maximum, max(field.minimum, point)) for point in raw}
    clamped.add(value)
    return sorted(clamped)


def _pick(result, source):
    kind, key = source
    return result['inputs'][key] if kind == 'input' else result['outputs'].get(key)


def _curve(snapshot):
    tool_id = snapshot['tool_id']
    sweep_key, x_source, y_key, title, x_label, y_label, log_x, log_y = _CURVES[tool_id]
    field = next(item for item in field_tools.REGISTRY[tool_id].fields if item.key == sweep_key)
    entered = snapshot['inputs'][sweep_key]
    points = []
    for value in _sweep_values(field, entered, log_x):
        try:
            result = field_tools.calculate(tool_id, {**snapshot['inputs'], sweep_key: value})
        except ValueError:
            continue
        x, y = _pick(result, x_source), result['outputs'].get(y_key)
        if x is None or y is None or not (math.isfinite(x) and math.isfinite(y)):
            continue
        if (log_x and x <= 0) or (log_y and y <= 0):
            continue
        points.append((x, y))
    if not points:
        return None
    points.sort()
    marker = (_pick(snapshot, x_source), snapshot['outputs'][y_key])
    if not all(math.isfinite(value) for value in marker):
        return None
    chart = {'kind': 'curve', 'title': title, 'x_label': x_label, 'y_label': y_label,
             'log_x': log_x, 'log_y': log_y, 'x': [p[0] for p in points], 'y': [p[1] for p in points],
             'marker': marker, 'marker_label': f'Entered: {_fmt(marker[1])}', 'cap': None, 'cap_label': None,
             'annotations': [], 'notice': NOTICE}
    if tool_id == 'fspl':
        chart['annotations'].append('+6 dB per doubling of distance')
    elif tool_id == 'noise':
        receiver = snapshot['outputs']['Input-referred receiver noise (dBm)']
        chart['annotations'].append(
            f'Input-referred receiver noise at {_fmt(entered)} MHz: {_fmt(receiver)} dBm '
            f'({_fmt(receiver - marker[1])} dB above thermal, from the noise figure)')
    elif tool_id == 'tcp_window_rate':
        chart['cap'] = snapshot['inputs']['path_rate']
        chart['cap_label'] = 'Path rate ceiling'
    chart['summary'] = (f'{title}. At {x_label.lower()} {_fmt(marker[0])}, '
                        f'{y_label.lower()} is {_fmt(marker[1])}. {NOTICE}.')
    return chart


def chart_data(snapshot):
    """Return a chart description for a calculator snapshot, or ``None`` if there is none."""
    if not snapshot:
        return None
    tool_id = snapshot.get('tool_id')
    if tool_id in _CURVES:
        return _curve(snapshot)
    return None
