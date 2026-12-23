"""How busy each channel of a band profile was across the sweeps of one capture.

Calculated, receive-only. Levels are relative dB from an uncalibrated HackRF.
For every sweep the noise floor is the ``FLOOR_PERCENTILE``th percentile of that
sweep's bins: low enough that a crowded band (TV, FM, busy 2.4 GHz) does not
lift the floor onto the signals themselves. A channel is busy in a sweep when its
strongest bin is at least ``threshold_db`` above that sweep's floor.

"Quiet in this capture" is not "absent": antenna, gain, sweep length and position
all limit what a sweep can see.
"""
from .core import percentile

FLOOR_PERCENTILE = 20
STATES = ('Active', 'Quiet in this capture', 'Not covered')


def per_sweep(samples):
    """Turn {centre MHz: [dB per sweep]} into (sorted freqs, sweeps[k][i]).

    Bins can hold different sample counts when a capture ended mid-sweep; only the
    sweeps every bin has are used.
    """
    if not samples:
        return [], []
    freqs = sorted(samples)
    count = min(len(samples[f]) for f in freqs)
    return freqs, [[float(samples[f][k]) for f in freqs] for k in range(count)]


def _floors(sweeps):
    return [percentile(levels, FLOOR_PERCENTILE / 100.0) for levels in sweeps]


def _coverage(inside, channel, bin_width_mhz):
    if not inside:
        return 'none'
    low_ok = inside[0] - channel.low_mhz <= bin_width_mhz + 1e-9
    high_ok = channel.high_mhz - inside[-1] <= bin_width_mhz + 1e-9
    return 'full' if low_ok and high_ok else 'partial'


def channel_activity(freqs, sweeps, channels, bin_width_mhz, threshold_db=10.0):
    floors = _floors(sweeps)
    rows = []
    for channel in channels:
        index = [i for i, f in enumerate(freqs) if channel.low_mhz <= f < channel.high_mhz]
        coverage = _coverage([freqs[i] for i in index], channel, bin_width_mhz)
        row = {'name': channel.name, 'centre_mhz': channel.centre_mhz, 'low_mhz': channel.low_mhz,
               'high_mhz': channel.high_mhz, 'grid': channel.grid, 'busy_pct': None, 'peak_excess_db': None,
               'sweeps': len(sweeps), 'coverage': coverage, 'state': 'Not covered'}
        if index and sweeps:
            excess = [max(levels[i] for i in index) - floor for levels, floor in zip(sweeps, floors)]
            busy = sum(1 for e in excess if e >= threshold_db)
            row['busy_pct'] = round(busy / len(excess) * 100.0, 1)
            row['peak_excess_db'] = round(max(excess), 1)
            row['state'] = 'Active' if busy else 'Quiet in this capture'
        rows.append(row)
    return rows


def band_level(freqs, sweeps, threshold_db=10.0):
    """Band-level numbers only: no frequency of any kind leaves this function."""
    if not freqs or not sweeps:
        return {'busy_pct': None, 'peak_excess_db': None, 'sweeps': len(sweeps)}
    floors = _floors(sweeps)
    shares, peak = [], None
    for levels, floor in zip(sweeps, floors):
        shares.append(sum(1 for level in levels if level - floor >= threshold_db) / len(levels) * 100.0)
        top = max(levels) - floor
        peak = top if peak is None else max(peak, top)
    return {'busy_pct': round(sum(shares) / len(shares), 1), 'peak_excess_db': round(peak, 1), 'sweeps': len(sweeps)}


def noaa_state(busy_pct):
    if busy_pct is None:
        return 'Not covered'
    if busy_pct >= 50:
        return 'Heard'
    if busy_pct > 0:
        return 'Weak or intermittent'
    return 'Not detected in this capture'
