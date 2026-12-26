"""Qualification of relative receiver comparisons.

A capture context records what decides whether two captures can be compared: which
receiver, the ranges, the bin width and the receiver's gain settings. HackRF records its
serial and LNA/VGA/amplifier/antenna-power settings; SoapySDR and RTL-SDR record the
receiver type with its device string, overall gain and sample rate.
"""
HACKRF_FIELDS = ('receiver', 'ranges', 'bin_width', 'lna', 'vga', 'antenna_power', 'amp')
SWEEP_TOOL_FIELDS = ('receiver', 'ranges', 'bin_width', 'gain_db', 'sample_rate_hz')


def _receiver_type(context):
    # Contexts written before 0.77 have no receiver_type; they were all HackRF.
    return context.get('receiver_type') or 'hackrf'


def compare_capture_context(current, baseline):
    if _receiver_type(current) != _receiver_type(baseline):
        return {'compatible': False, 'reasons': ['receiver_type']}
    fields = HACKRF_FIELDS if _receiver_type(current) == 'hackrf' else SWEEP_TOOL_FIELDS
    reasons = [key for key in fields if current.get(key) is None or baseline.get(key) is None or current[key] != baseline[key]]
    return {'compatible': not reasons, 'reasons': reasons}


def receiver_identity(config, metrics):
    """HackRF serial; '<type>:<device>' for a named SoapySDR/RTL-SDR device; None when unknown.

    A blank device string means "the first device found", which can differ between runs, so
    it gives no identity and those captures never qualify for comparison.
    """
    receiver = getattr(config, 'receiver', 'hackrf') or 'hackrf'
    if receiver == 'hackrf':
        return metrics.get('sdr_serial')
    device = str(getattr(config, 'device', '') or '').strip()
    return f'{receiver}:{device}' if device else None


def capture_context(config, metrics):
    receiver = getattr(config, 'receiver', 'hackrf') or 'hackrf'
    base = dict(receiver=receiver_identity(config, metrics), receiver_type=receiver,
                ranges=[vars(r) for r in config.ranges], bin_width=config.bin_width_hz)
    if receiver == 'hackrf':
        return dict(base, lna=config.lna_gain_db, vga=config.vga_gain_db,
                    antenna_power=config.antenna_power, amp=config.amp_enable)
    return dict(base, gain_db=config.gain_db, sample_rate_hz=config.sample_rate_hz)


def qualify_baseline(current, prior_metric_sets, min_samples):
    """Qualified when at least min_samples earlier runs carry SDR captures and all are compatible.

    Runs without SDR captures (ping-only, imported) neither count nor disqualify.
    """
    contexts = [m['sdr_capture_context'] for m in prior_metric_sets if m.get('sdr_capture_context')]
    return len(contexts) >= min_samples and all(compare_capture_context(current, c)['compatible'] for c in contexts)
