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


def _steps(snapshot):
    v, outputs = snapshot['inputs'], snapshot['outputs']
    changes = [('TX power', v['tx_power']), ('TX antenna gain', v['tx_gain']), ('TX feed loss', -v['tx_loss'])]
    if snapshot['tool_id'] == 'link_budget':
        changes += [('Path loss', -v['path_loss']), ('RX antenna gain', v['rx_gain']),
                    ('RX feed loss', -v['rx_loss']), ('Additional loss', -v['other_loss'])]
        title, final_label = 'Link budget', 'Estimated received power'
        final = outputs['Estimated received power (dBm)']
        reference, reference_label = v['sensitivity'], 'Receiver sensitivity'
        shortfall = outputs['Margin above sensitivity (dB)'] < 0
    else:
        title, final_label = 'EIRP build-up', 'EIRP'
        final = outputs['EIRP (dBm)']
        reference = reference_label = None
        shortfall = False
    steps, running = [], None
    for label, value in changes:
        # Same order of operations as the calculator, so the last step equals its output.
        running = value if running is None else running + value
        steps.append((label, value, running))
    summary = f'{title}: {final_label.lower()} {_fmt(final)} dBm.'
    if reference is not None:
        margin = outputs['Margin above sensitivity (dB)']
        summary += f' Margin above sensitivity {_fmt(margin)} dB' + (' (shortfall).' if shortfall else '.')
    return {'kind': 'steps', 'title': title, 'unit': 'dBm', 'steps': steps, 'final': final,
            'final_label': final_label, 'reference': reference, 'reference_label': reference_label,
            'shortfall': shortfall, 'notice': NOTICE, 'summary': f'{summary} {NOTICE}.'}


def _stack(snapshot):
    v = snapshot['inputs']
    labels = (('propagation', 'Propagation'), ('serialization', 'Serialization'), ('switching', 'Switching / routing'),
              ('queueing', 'Queueing'), ('processing', 'Other processing'))
    total = snapshot['outputs']['One-way budget (ms)']
    return {'kind': 'stack', 'title': 'One-way latency budget', 'unit': 'ms',
            'segments': [(label, v[key]) for key, label in labels], 'total': total, 'notice': NOTICE,
            'summary': f'One-way latency budget: {_fmt(total)} ms in five parts. {NOTICE}.'}


def _layout(snapshot):
    v, outputs = snapshot['inputs'], snapshot['outputs']
    segments = [('Encapsulation', v['encapsulation']), ('IP header', v['ip_header']),
                ('TCP header', v['tcp_header']), ('TCP payload (MSS)', outputs['TCP MSS (bytes)'])]
    return {'kind': 'layout', 'title': 'Packet layout within the link MTU', 'unit': 'bytes',
            'segments': segments, 'total': v['mtu'], 'notice': NOTICE,
            'summary': (f'Link MTU {_fmt(v["mtu"])} bytes leaves a TCP MSS of '
                        f'{_fmt(outputs["TCP MSS (bytes)"])} bytes. {NOTICE}.')}


POWER_MARKS = [('1 pW', -90), ('1 nW', -60), ('1 µW', -30), ('1 mW', 0), ('1 W', 30), ('1 kW', 60)]
# ITU-R V.431 band names; each band runs from above its lower edge up to and including its upper edge (MHz).
BANDS = [('VLF', .003, .03), ('LF', .03, .3), ('MF', .3, 3), ('HF', 3, 30), ('VHF', 30, 300),
         ('UHF', 300, 3000), ('SHF', 3000, 30000), ('EHF', 30000, 300000)]
BAND_MARKS = [('3 kHz', .003), ('30 kHz', .03), ('300 kHz', .3), ('3 MHz', 3), ('30 MHz', 30),
              ('300 MHz', 300), ('3 GHz', 3000), ('30 GHz', 30000), ('300 GHz', 300000)]


def band_name(frequency_mhz):
    for name, low, high in BANDS:
        if low < frequency_mhz <= high:
            return name
    return 'below VLF' if frequency_mhz <= BANDS[0][1] else 'above EHF'


def _metres(value):
    return f'{format(value, ".3g")} m'


def _scale(snapshot):
    outputs = snapshot['outputs']
    if snapshot['tool_id'] == 'wavelength':
        frequency = snapshot['inputs']['frequency']
        wavelength, quarter = outputs['Wavelength (m)'], outputs['Quarter wavelength (m)']
        band = band_name(frequency)
        return {'kind': 'scale', 'title': 'Frequency and ITU band', 'unit': 'MHz', 'log': True,
                'unit_marks': BAND_MARKS, 'bands': BANDS, 'marker': frequency,
                'marker_label': f'{_fmt(frequency)} MHz · {band}',
                'annotations': [f'Full wave {_metres(wavelength)}', f'Half wave {_metres(wavelength / 2)}',
                                f'Quarter wave {_metres(quarter)}'],
                'notice': NOTICE,
                'summary': f'{_fmt(frequency)} MHz is in the {band} band; quarter wave {_metres(quarter)}. {NOTICE}.'}
    dbm = outputs['Power (dBm)']
    return {'kind': 'scale', 'title': 'Power on a decibel scale', 'unit': 'dBm', 'log': False,
            'unit_marks': POWER_MARKS, 'bands': [], 'marker': dbm, 'marker_label': f'{_fmt(dbm)} dBm',
            'annotations': [], 'notice': NOTICE,
            'summary': f'{_fmt(dbm)} dBm, shown against reference powers from 1 pW to 1 kW. {NOTICE}.'}


_BUILDERS = {'eirp': _steps, 'link_budget': _steps, 'latency_budget': _stack, 'mtu_mss': _layout,
             'power_dbm': _scale, 'power_mw': _scale, 'power_w': _scale, 'wavelength': _scale}


def chart_data(snapshot):
    """Return a chart description for a calculator snapshot, or ``None`` if there is none."""
    if not snapshot:
        return None
    tool_id = snapshot.get('tool_id')
    if tool_id in _CURVES:
        return _curve(snapshot)
    if tool_id in _BUILDERS:
        return _BUILDERS[tool_id](snapshot)
    return None
