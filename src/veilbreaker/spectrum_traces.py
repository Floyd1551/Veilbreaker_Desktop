"""Trace analysis across the sweeps of one saved HackRF capture.

All levels are relative dB from an uncalibrated receiver; nothing here is dBm.

- Max hold / min hold: highest and lowest level seen in each frequency bin.
- Median: middle level per bin, robust to short bursts.
- Average: a *power* average. Samples are converted to linear power,
  averaged, then converted back to dB. Averaging dB values directly would
  understate intermittent signals.
- Occupancy: share of a bin's sweeps at or above an operator threshold. It
  shows where energy was present; it is not proof of interference or of a
  transmitter's identity.
"""
from collections import defaultdict
from pathlib import Path
import math
import statistics


def load_samples(csv_path, min_mhz, max_mhz):
    """Return {centre MHz: [relative dB per sweep]} inside [min_mhz, max_mhz)."""
    from .core import HackRFCollector
    groups = defaultdict(list)
    for sample in HackRFCollector.parse_sweep_csv(Path(csv_path), min_mhz * 1e6, max_mhz * 1e6):
        mhz = sample.hz / 1e6
        if min_mhz <= mhz < max_mhz:
            groups[mhz].append(sample.power_db)
    return dict(sorted(groups.items()))


def _power_mean(values):
    linear = sum(10 ** (v / 10.0) for v in values) / len(values)
    return 10 * math.log10(linear)


def traces(samples):
    if not samples:
        raise ValueError('No readable samples in the saved frequency range.')
    frequencies = sorted(samples)
    rows = [samples[f] for f in frequencies]
    sweeps = max(len(values) for values in rows)
    return {
        'frequencies_mhz': frequencies,
        'max': [max(values) for values in rows],
        'min': [min(values) for values in rows],
        'median': [statistics.median(values) for values in rows],
        'mean': [_power_mean(values) for values in rows],
        'sweeps': sweeps,
        'single_sweep': sweeps == 1,
    }


def default_threshold(samples):
    """Median of the per-bin medians plus 6 dB: a starting point the operator can adjust."""
    if not samples:
        raise ValueError('No readable samples in the saved frequency range.')
    middle = statistics.median(statistics.median(values) for values in samples.values())
    return round(middle + 6.0, 1)


def occupancy(samples, threshold_db):
    return [(mhz, 100.0 * sum(1 for v in values if v >= threshold_db) / len(values))
            for mhz, values in sorted(samples.items()) if values]


def find_peaks(frequencies, values, count=5, min_separation_mhz=None):
    """Strongest local maxima first, at least min_separation_mhz apart."""
    if len(frequencies) != len(values):
        raise ValueError('Frequencies and values must have the same length.')
    if min_separation_mhz is None:
        steps = [b - a for a, b in zip(frequencies, frequencies[1:]) if b > a]
        min_separation_mhz = max(2 * min(steps), 1.0) if steps else 1.0
    candidates = []
    for i, value in enumerate(values):
        left = values[i - 1] if i else -math.inf
        right = values[i + 1] if i + 1 < len(values) else -math.inf
        if value >= left and value >= right:
            candidates.append((frequencies[i], value))
    candidates.sort(key=lambda item: item[1], reverse=True)
    chosen = []
    for mhz, value in candidates:
        if all(abs(mhz - other) >= min_separation_mhz for other, _ in chosen):
            chosen.append((mhz, value))
        if len(chosen) >= count:
            break
    return chosen


def summary(tr, occ, threshold_db):
    """Plain-language headline and next step for entry-level operators."""
    peak_index = max(range(len(tr['max'])), key=lambda i: tr['max'][i])
    busy = (100.0 * sum(1 for _, pct in occ if pct >= 50.0) / len(occ)) if occ else 0.0
    plural = 'sweep' if tr['sweeps'] == 1 else 'sweeps'
    headline = (f"Across {tr['sweeps']} {plural} the strongest level was {tr['max'][peak_index]:.1f} dB relative at "
                f"{tr['frequencies_mhz'][peak_index]:.3f} MHz. {busy:.0f}% of frequency bins were above the "
                f"{threshold_db:.1f} dB threshold in at least half the sweeps.")
    if tr['single_sweep']:
        next_step = ('Only one sweep was captured, so hold traces equal it. Capture more sweeps to see how the band '
                     'varies. Busy bins show where energy was present, which is not proof of interference or of a '
                     "transmitter's identity.")
    else:
        next_step = ('Compare max hold with the average. A large gap means an intermittent signal. Busy bins show '
                     "where energy was present, which is not proof of interference or of a transmitter's identity.")
    return {'headline': headline, 'next_step': next_step, 'busy_bins_pct': round(busy, 1), 'threshold_db': threshold_db}
