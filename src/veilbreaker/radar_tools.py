"""Offline mmWave radar arithmetic: radome thickness and FMCW range resolution. Calculated estimates."""
import math

from .rf_tools import Field, Tool

C = 299_792_458.0

TOOLS = (
    Tool('radome', 'Radar radome thickness and spacing',
         'Cover thickness that reflects least at the radar frequency, and the antenna-to-cover spacing, for a radar module.',
         (Field('frequency', 'Radar centre frequency (GHz)', 24.125, 1, 300),
          Field('permittivity', 'Radome relative permittivity εr', 2.0, 1, 20),
          Field('order', 'Order N (whole number of half wavelengths)', 1, 1, 10)),
         'Thickness T = N × c / (2 f √εr); spacing d = N × c / (2 f), with c = 299,792,458 m/s. A cover that is a whole '
         'number of half wavelengths thick in the material, at a whole number of half wavelengths from the antenna, '
         'reflects least at the design frequency.',
         'Lossless, flat, uniform-thickness cover at normal incidence: the loss tangent is not modelled, and curved or '
         'ribbed covers, paint and moisture shift the result. Material permittivity varies by grade and frequency; use '
         'the supplier figure at the radar frequency. The Hi-Link manuals use c = 3 × 10⁸ m/s, which differs by 0.07%.'),
    Tool('fmcw_range_resolution', 'FMCW radar range resolution',
         'The smallest separation in range at which an FMCW radar can tell two targets apart, from its sweep bandwidth.',
         (Field('bandwidth', 'Sweep bandwidth (MHz)', 250, 1, 100000),),
         'ΔR = c / (2 B), with c = 299,792,458 m/s and B the swept bandwidth.',
         'Theoretical limit for an ideal linear sweep. Windowing widens it, and module firmware reports targets on '
         'range gates or tracks that are coarser than ΔR. The swept bandwidth of a module is not always its whole '
         'band: use the figure the manufacturer states.'),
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
    if tool_id == 'radome':
        if v['order'] != int(v['order']):
            raise ValueError('Order N: enter a whole number from 1 to 10.')
        wavelength_mm = C / (v['frequency'] * 1e9) * 1000
        in_material = wavelength_mm / math.sqrt(v['permittivity'])
        outputs['Radome thickness (mm)'] = v['order'] * in_material / 2
        outputs['Radome-to-antenna spacing (mm)'] = v['order'] * wavelength_mm / 2
        outputs['Wavelength in material (mm)'] = in_material
        outputs['Free-space wavelength (mm)'] = wavelength_mm
        if v['permittivity'] == 1:
            notes.append('εr = 1 is air: any thickness is transparent, so the thickness figure has no meaning.')
    else:
        resolution_m = C / (2 * v['bandwidth'] * 1e6)
        outputs['Range resolution (cm)'] = resolution_m * 100
        outputs['Range resolution (m)'] = resolution_m
    snapshot = {'tool_id': tool_id, 'version': 1, 'title': tool.title, 'kind': 'calculated estimate',
                'inputs': v, 'input_labels': {f.key: f.label for f in tool.fields},
                'outputs': outputs, 'method': tool.method, 'limitations': tool.limitations}
    if notes:
        snapshot['result_notes'] = notes
    return snapshot
