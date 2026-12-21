"""Offline field arithmetic from operator inputs, never measured evidence."""
from collections.abc import Mapping
from decimal import Decimal, localcontext
import math

from .rf_tools import Field, Tool


# NIST 2022 CODATA: c is exact; vacuum impedance is a measured constant.
_C = 299792458
_Z0 = 376.730313412
_NIST = 'https://physics.nist.gov/cuu/Constants/Table/allascii.txt'

TOOLS: tuple[Tool, ...] = (
    Tool('rf_loss_stack', 'RF passive loss stack',
         'Add passive losses and estimate the fraction of power delivered.',
         (Field('cable', 'Cable loss (dB)', 3, 0, 300),
          Field('connectors', 'Connector loss (dB)', 1, 0, 300),
          Field('splitters', 'Splitter path loss (dB)', 3, 0, 300),
          Field('attenuators', 'Attenuator loss (dB)', 0, 0, 300),
          Field('other', 'Other passive loss (dB)', 0, 0, 300)),
         'Total loss L is the sum of the entered dB losses; delivered power = 100 × 10^(−L/10) percent; '
         'linear loss ratio = 10^(L/10).',
         'Use losses for the same frequency, impedance and signal path. Include splitter division and excess loss '
         'once; do not enter both a total insertion loss and its components. Mismatch, gain and installed performance '
         'are not assessed. Source: Mini-Circuits AN-10-006, https://www.minicircuits.com/appdoc/AN10-006.html.'),
    Tool('sinr_margin', 'SNR and SINR margin',
         'Combine noise and interference powers and compare SINR with a required value.',
         (Field('signal', 'Signal power (dBm)', -65, -300, 100),
          Field('noise', 'Noise power (dBm)', -95, -300, 100),
          Field('interference', 'Aggregate interference power (dBm)', -85, -300, 100),
          Field('required_sinr', 'Required SINR (dB)', 20, -50, 100)),
         'Add noise and aggregate interference in linear power: combined dBm = '
         '10 log10(10^(noise/10) + 10^(interference/10)), evaluated using a stable logarithmic sum. '
         'SNR = signal − noise; SINR = signal − combined; margin = SINR − required SINR.',
         'Inputs must share a receiver reference point, bandwidth and time basis. Noise and interference must '
         'represent separate, uncorrelated powers; do not count interference already included in noise. '
         'The required SINR is operator supplied; this does not predict throughput or decode success. '
         'Source for adding noise powers: Analog Devices, '
         'https://www.analog.com/en/resources/technical-articles/redefining-role-of-adcs-in-wireless.html.'),
    Tool('doppler_shift', 'One-way Doppler shift',
         'Estimate signed one-way frequency shift from radial motion.',
         (Field('frequency', 'Transmitted frequency (MHz)', 2400, .001, 1_000_000),
          Field('radial_speed', 'Radial speed (m/s; positive closing)', 30, -10000, 10000)),
         'One-way nonrelativistic shift Δf = transmitted Hz × radial speed / c; '
         'fractional shift ppm = radial speed / c × 10^6; received MHz = transmitted MHz + Δf / 10^6. '
         'c = 299792458 m/s exactly. Sources: NIST, ' + _NIST + '; NASA, '
         'https://imagine.gsfc.nasa.gov/features/yba/M31_velocity/spectrum/doppler_more.html.',
         'Positive radial speed means closing and a higher received frequency; negative means receding. '
         'Use the relative velocity component along the path, not total vehicle speed. This is a first-order '
         'one-way free-space approximation for speeds much smaller than c; no radar doubling, orbital tracking '
         'or oscillator error is included.'),
    Tool('power_density', 'Far-field power density',
         'Estimate directional free-space power density and RMS plane-wave electric field.',
         (Field('eirp', 'Directional EIRP (dBm)', 30, -300, 100),
          Field('distance', 'Distance from antenna (m)', 10, .001, 1_000_000_000)),
         'EIRP watts = 10^((dBm − 30)/10); density S = EIRP watts / (4πr²). '
         'mW/cm² = W/m² / 10; RMS plane-wave electric field = sqrt(Z0 × S), '
         'using vacuum impedance Z0 = 376.730313412 ohms (2022 CODATA, not exact). '
         'Sources: NIST, ' + _NIST + '; CDC/NIOSH, '
         'https://archive.cdc.gov/www_cdc_gov/niosh/mining/content/emergencymanagementandresponse/commtracking/advcommtrackingtutorialb.html.',
         'Use average EIRP in the direction of interest. Assumes free-space spherical spreading in the far field '
         'and a plane wave at the evaluation point. Frequency and antenna size are not inputs, so far-field '
         'validity is not checked. Reflections, obstructions and near-field coupling are excluded. '
         'This is not a measured exposure assessment, compliance decision or line-of-sight guarantee.'),
    Tool('propagation_delay', 'Cable propagation delay',
         'Estimate transit time from physical path length and velocity factor.',
         (Field('length', 'Physical path length (m)', 100, 0, 10_000_000),
          Field('velocity_factor', 'Velocity factor (fraction of c)', .66, .01, 1)),
         'Propagation speed = velocity factor × c; one-way delay = length / speed; '
         'propagation-only two-way delay = 2 × one-way delay; ns/m = 10^9 / speed. '
         'c = 299792458 m/s exactly. Sources: NIST, ' + _NIST + '; Fluke Networks, '
         'https://de.flukenetworks.com/knowledge-base/dtx-cableanalyzer/propagation-delay.',
         'Enter actual signal-path length and the applicable cable or medium velocity factor. '
         'Assumes one uniform medium and the same path/speed in each direction. Serialization, processing, '
         'switching and queuing are excluded; this is not measured latency or a predicted network RTT.'),
    Tool('optical_attenuator', 'Optical attenuator window',
         'Find the added attenuation interval that avoids overload and preserves receiver reserve.',
         (Field('tx_min', 'Minimum transmitter power (dBm)', -3, -100, 50),
          Field('tx_max', 'Maximum transmitter power (dBm)', 1, -100, 50),
          Field('rx_sensitivity', 'Receiver sensitivity (dBm)', -20, -100, 50),
          Field('rx_max', 'Maximum receiver input (dBm)', -3, -100, 50),
          Field('loss_min', 'Minimum existing path loss (dB)', 1, 0, 200),
          Field('loss_max', 'Maximum existing path loss (dB)', 3, 0, 200),
          Field('reserve', 'Required receiver reserve (dB)', 3, 0, 100)),
         'Before added attenuation, weakest receive = tx_min − loss_max and strongest receive = tx_max − loss_min. '
         'Minimum added attenuation = max(0, strongest − rx_max); maximum = weakest − sensitivity − reserve. '
         'Window headroom = maximum − minimum; negative headroom means no feasible interval.',
         'Use compatible wavelength, power definitions and manufacturer limits for each direction separately. '
         'Existing loss excludes the proposed attenuator. This ideal interval does not include attenuator '
         'tolerance, reflections, dispersion or transceiver compatibility. Confirm limits and installed optical '
         'power before selecting hardware. Source: HPE Aruba transceiver guide, '
         'https://arubanetworking.hpe.com/techdocs/Switches/xcvrs/xcvr_guide/Content/GUID-BE0A7EBA-7751-4E58-82DE-A5CA70545EEC.html.'),
)

REGISTRY: dict[str, Tool] = {tool.key: tool for tool in TOOLS}


def calculate(tool_id, inputs) -> dict:
    """Return a detached version-1 planning snapshot or raise ValueError."""
    if not isinstance(tool_id, str) or tool_id not in REGISTRY:
        raise ValueError('Unknown calculator.')
    if not isinstance(inputs, Mapping):
        raise ValueError('Calculator inputs must be a mapping of field names to numbers.')
    tool = REGISTRY[tool_id]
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

    v = values
    result_notes = []
    if tool_id == 'rf_loss_stack':
        loss = math.fsum(v.values())
        outputs = {'Total passive loss (dB)': loss, 'Power delivered (%)': 100 * 10 ** (-loss / 10),
                   'Linear loss ratio': 10 ** (loss / 10)}
    elif tool_id == 'sinr_margin':
        higher, lower = sorted((v['noise'], v['interference']), reverse=True)
        combined = higher + (10 / math.log(10)) * math.log1p(10 ** ((lower - higher) / 10))
        sinr = v['signal'] - combined
        outputs = {'Combined interference and noise (dBm)': combined,
                   'SNR (dB)': v['signal'] - v['noise'], 'SINR (dB)': sinr,
                   'Margin above required SINR (dB)': sinr - v['required_sinr']}
    elif tool_id == 'doppler_shift':
        shift = v['frequency'] * 1e6 * v['radial_speed'] / _C
        outputs = {'One-way Doppler shift (Hz)': shift,
                   'Fractional shift (ppm)': v['radial_speed'] / _C * 1e6,
                   'Received frequency (MHz)': v['frequency'] + shift / 1e6}
    elif tool_id == 'power_density':
        density = 10 ** ((v['eirp'] - 30) / 10) / (4 * math.pi * v['distance'] ** 2)
        outputs = {'Power density (W/m²)': density, 'Power density (mW/cm²)': density / 10,
                   'Plane-wave electric field (V/m)': math.sqrt(_Z0 * density)}
    elif tool_id == 'propagation_delay':
        speed = v['velocity_factor'] * _C
        delay = v['length'] / speed * 1e6
        outputs = {'Propagation speed (m/s)': speed, 'One-way propagation delay (µs)': delay,
                   'Propagation-only two-way delay (µs)': 2 * delay, 'Delay per metre (ns/m)': 1e9 / speed}
    else:
        for lower, upper, label in (('tx_min', 'tx_max', 'Transmitter power'),
                                    ('loss_min', 'loss_max', 'Existing path loss'),
                                    ('rx_sensitivity', 'rx_max', 'Receiver input')):
            if v[lower] > v[upper]:
                raise ValueError(f'{label}: minimum must not exceed maximum.')
        # Compute from normalized decimal inputs so binary subtraction cannot
        # turn an exactly zero-width interval negative. The local precision
        # retains even subnormal float inputs beside the bounded power/losses
        # and keeps a caller's Decimal settings from changing the snapshot.
        with localcontext() as context:
            context.prec = 400
            d = {key: Decimal(str(value)) for key, value in v.items()}
            weakest = d['tx_min'] - d['loss_max']
            strongest = d['tx_max'] - d['loss_min']
            minimum = max(Decimal(0), strongest - d['rx_max'])
            maximum = weakest - d['rx_sensitivity'] - d['reserve']
            headroom = maximum - minimum
        outputs = {'Weakest receive power (dBm)': float(weakest),
                   'Strongest receive power (dBm)': float(strongest),
                   'Minimum attenuation to avoid overload (dB)': float(minimum),
                   'Maximum attenuation preserving reserve (dB)': float(maximum),
                   'Attenuator window headroom (dB)': float(headroom)}
        if headroom < 0:
            result_notes.append('No feasible added-attenuation interval satisfies both overload and receiver-reserve limits. '
                                'The negative headroom is the shortfall; a negative maximum cannot be supplied by a passive attenuator.')
        else:
            result_notes.append('Feasible ideal added-attenuation interval: '
                                f'{minimum:g} to {maximum:g} dB, inclusive. Allow for component tolerance before selection.')

    snapshot = {'tool_id': tool_id, 'version': 1, 'title': tool.title, 'kind': 'calculated estimate',
                'inputs': values, 'input_labels': {field.key: field.label for field in tool.fields},
                'outputs': outputs, 'method': tool.method, 'limitations': tool.limitations}
    if result_notes:
        snapshot['result_notes'] = result_notes
    return snapshot
