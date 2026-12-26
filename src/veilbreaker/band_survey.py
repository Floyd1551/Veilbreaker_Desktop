"""Band survey: receive-only spectrum receiver sweeps of the selected band profiles.

Each profile range is swept with the selected receiver's tool (``hackrf_sweep``,
``soapy_power`` or ``rtl_power``) through ``sweep_range`` (receive only: HackRF
amplifier and antenna power come from the operator's settings, off by default). The saved CSVs are the
evidence; the summary here is calculated from them.

These sweeps are kept apart from the diagnostic SDR sweep: they never reach
``sweep_summaries``, the SDR report, its baseline check or its findings.

How long a sweep takes depends on the receiver and host, so the number of sweeps
asked for is estimated from the rate measured on earlier surveys (stored in
``wireless-sweep-rates.json`` under the data folder) and corrected after every
range.
"""
import dataclasses
import json
import math
import time
from collections import defaultdict
from pathlib import Path

from .wireless_activity import FLOOR_PERCENTILE, band_level, channel_activity, noaa_state, per_sweep
from .wireless_profiles import DURATIONS, PROFILES, budget_seconds, channels, SWEEP_LABEL_PREFIX

RATE_FILE = 'wireless-sweep-rates.json'
# Each hackrf_sweep call: at most 35 s, so its 3x timeout headroom fits under the 120 s cap,
# and at most 1,000 sweeps (busy % to 0.1%; keeps the parsed capture small).
MAX_CALL_S = 35.0
MAX_SWEEPS_PER_CALL = 1000
NO_RECEIVER = ('Band survey not run: no spectrum receiver detected. Connect one and check '
               'Configuration › Spectrum receivers.')
NO_TOOLS = ('Band survey not run: the {title} host tools ({tools}) were not found. '
            'Set their folder in Configuration › Spectrum receivers.')
LEVEL_UNIT = 'relative dB (uncalibrated receiver)'
ZIGBEE_NOTE_PCT = 25.0


def _default_factory(config, artifact_dir):
    from .receivers import make_receiver
    return make_receiver(config, artifact_dir)


def count_sweeps(csv_path):
    """Sweeps in an rtl_power-format CSV: rows per hop start frequency (column 3), fewest wins."""
    import csv
    from collections import Counter
    hops = Counter()
    try:
        with open(csv_path, newline='', encoding='utf-8', errors='replace') as fh:
            for row in csv.reader(fh):
                if len(row) > 6:
                    hops[row[2].strip()] += 1
    except OSError:
        return 0
    return min(hops.values()) if hops else 0


def default_rate(span_mhz):
    """First-guess sweeps per second before any rate has been measured: one 20 MHz step ≈ 50 ms."""
    return 20.0 / max(1, math.ceil(span_mhz / 20.0))


class BandSurveyCollector:
    name = 'band_survey'

    def __init__(self, sdr_config, wireless_config, artifact_dir, root, *, position=None, reference=None,
                 factory=None, clock=time.monotonic):
        self.sdr_config = sdr_config
        self.wireless = wireless_config
        self.artifact_dir = Path(artifact_dir)
        self.root = Path(root)
        self.position = position
        self.reference = reference
        self.factory = factory or _default_factory
        self.clock = clock

    # -- rate store ---------------------------------------------------------
    def _load_rates(self):
        try:
            raw = json.loads((self.root / RATE_FILE).read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return {}
        if not isinstance(raw, dict):
            return {}
        return {k: float(v) for k, v in raw.items() if isinstance(k, str) and isinstance(v, (int, float))
                and not isinstance(v, bool) and math.isfinite(v) and v > 0}

    def _save_rates(self, rates):
        from .recovery import atomic_json
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            atomic_json(self.root / RATE_FILE, rates)
        except OSError:
            pass

    # -- capture ------------------------------------------------------------
    def _sweep(self, profile, low, high, budget, rates):
        """Sweep one range within its time budget. Returns (range records, CSV paths)."""
        from .core import SDRRange
        key = f'{low}-{high}@{profile.bin_width_hz}'
        receiver = getattr(self.sdr_config, 'receiver', 'hackrf')
        if receiver != 'hackrf':
            # Each receiver sweeps at its own rate; HackRF keys stay unprefixed for older stores.
            key = f'{receiver}:{key}'
        calls = max(1, math.ceil(budget / MAX_CALL_S))
        call_budget = budget / calls
        records, paths = [], []
        # One rate for the whole range; corrected once the range is done.
        rate = rates.get(key) or default_rate(high - low)
        sweeps = int(min(MAX_SWEEPS_PER_CALL, max(3, round(rate * call_budget))))
        timeout = min(120.0, 3 * call_budget + 10)
        config = dataclasses.replace(self.sdr_config, bin_width_hz=profile.bin_width_hz, sweeps=sweeps)
        # rtl_power is run with -1 (one sweep per call), so the requested count does not apply:
        # the record counts the sweeps actually in the CSV and the stored rate is left alone.
        single_shot = receiver == 'rtl_power'
        done, spent = 0, 0.0
        for _ in range(calls):
            receiver = self.factory(config, self.artifact_dir)
            started = self.clock()
            try:
                summary = receiver.sweep_range(SDRRange(f'{SWEEP_LABEL_PREFIX}{profile.key}_{low}_{high}', low, high), timeout_s=timeout)
            except Exception as exc:
                if 'timed out' in str(exc):
                    rates[key] = min(1000.0, max(0.05, sweeps / timeout))
                raise
            elapsed = max(1e-3, self.clock() - started)
            made = count_sweeps(summary.csv_path) if single_shot else sweeps
            done, spent = done + made, spent + elapsed
            records.append({'min_mhz': low, 'max_mhz': high, 'bin_width_hz': profile.bin_width_hz,
                            'sweeps': made, 'elapsed_s': round(elapsed, 2), 'csv': str(summary.csv_path)})
            paths.append(summary.csv_path)
        if not single_shot:
            rates[key] = min(1000.0, max(0.05, done / spent))
        return records, paths

    @staticmethod
    def _samples(paths, low, high):
        from .spectrum_traces import load_samples
        merged = defaultdict(list)
        for path in paths:
            for freq, levels in load_samples(path, low, high).items():
                merged[freq].extend(levels)
        return dict(merged)

    def _analyse(self, profile, captured):
        """captured: [(low, high, samples)] in profile range order."""
        threshold = self.wireless.threshold_db
        if profile.band_level_only:
            parts = [(band_level(*per_sweep(samples), threshold), len(samples)) for _, _, samples in captured]
            measured = [(part, bins) for part, bins in parts if part['busy_pct'] is not None]
            if not measured:
                return [], {'busy_pct': None, 'peak_excess_db': None, 'sweeps': 0}
            total = sum(bins for _, bins in measured)
            return [], {'busy_pct': round(sum(part['busy_pct'] * bins for part, bins in measured) / total, 1),
                        'peak_excess_db': max(part['peak_excess_db'] for part, _ in measured),
                        'sweeps': min(part['sweeps'] for part, _ in measured)}
        rows = {}
        bin_mhz = profile.bin_width_hz / 1e6
        all_channels = channels(profile)
        for low, high, samples in captured:
            mine = [c for c in all_channels if low <= c.centre_mhz < high]
            freqs, sweeps = per_sweep(samples)
            for row in channel_activity(freqs, sweeps, mine, bin_mhz, threshold):
                rows[(row['grid'], row['name'])] = row
        return [rows[(c.grid, c.name)] for c in all_channels if (c.grid, c.name) in rows], None

    def _noaa(self, rows):
        from_reference = self.reference is not None and self.position is not None
        result = []
        for row in rows:
            entry = {'channel': row['name'], 'centre_mhz': row['centre_mhz'], 'state': noaa_state(row['busy_pct']),
                     'busy_pct': row['busy_pct'], 'candidates': []}
            if from_reference and entry['state'] in ('Heard', 'Weak or intermittent'):
                from .noaa_reference import candidates
                entry['candidates'] = candidates(self.reference, row['centre_mhz'], *self.position)
            result.append(entry)
        return result

    @staticmethod
    def _zigbee_notes(rows):
        notes = []
        wifi = [r for r in rows if r['grid'] == 'Wi-Fi']
        for row in rows:
            if row['grid'] != 'Zigbee/Thread' or (row['busy_pct'] or 0) < ZIGBEE_NOTE_PCT:
                continue
            overlaps = [w['name'].split()[-1] for w in wifi if w['low_mhz'] < row['high_mhz'] and row['low_mhz'] < w['high_mhz']]
            notes.append(f"2.4 GHz: Zigbee/Thread channel {row['name'].split()[-1]} busy {row['busy_pct']:g}% of sweeps; "
                         f"overlaps Wi-Fi channel{'s' if len(overlaps) != 1 else ''} {', '.join(overlaps) or 'none'}. "
                         'Observation, not a cause.')
        return notes

    def collect(self):
        receiver = self.factory(self.sdr_config, self.artifact_dir)
        info, info_notes = receiver.info()
        if not info.get('sdr_present'):
            if any('not installed' in str(note) for note in info_notes):
                from .core import HackRFCollector
                title = getattr(receiver, 'receiver_title', HackRFCollector.receiver_title)
                tools = ', '.join(dict.fromkeys(getattr(receiver, 'tool_names', HackRFCollector.tool_names)))
                return {}, [NO_TOOLS.format(title=title, tools=tools)]
            return {}, [NO_RECEIVER]
        keys = [key for key in PROFILES if key in self.wireless.profiles] or list(PROFILES)
        duration = self.wireless.duration if self.wireless.duration in DURATIONS else 'standard'
        budgets = budget_seconds(keys, duration)
        rates = self._load_rates()
        notes, profiles, metrics = [], [], {}
        for key in keys:
            profile = PROFILES[key]
            record = {'key': key, 'title': profile.title, 'status': 'complete', 'error': None,
                      'band_level_only': profile.band_level_only, 'ranges': [], 'channels': [],
                      'band_level': None, 'noaa': None}
            per_range = budgets[key] / len(profile.ranges)
            captured = []
            try:
                for low, high in profile.ranges:
                    records, paths = self._sweep(profile, low, high, per_range, rates)
                    record['ranges'].extend(records)
                    captured.append((low, high, self._samples(paths, low, high)))
            except Exception as exc:
                record.update(status='failed', error=str(exc))
                notes.append(f'{profile.title}: {exc}')
            if record['status'] == 'complete':
                record['channels'], record['band_level'] = self._analyse(profile, captured)
                busy = [row['busy_pct'] for row in record['channels'] if row['busy_pct'] is not None]
                if profile.band_level_only:
                    if record['band_level']['busy_pct'] is not None:
                        metrics[f'band_survey_{key}_busy_pct'] = record['band_level']['busy_pct']
                elif busy:
                    metrics[f'band_survey_{key}_busiest_pct'] = max(busy)
                if key == 'noaa':
                    record['noaa'] = self._noaa(record['channels'])
                    metrics['band_survey_noaa_heard'] = sum(1 for row in record['noaa'] if row['state'] == 'Heard')
                if key == 'ism2400':
                    notes.extend(self._zigbee_notes(record['channels']))
            profiles.append(record)
        self._save_rates(rates)
        summary_notes = [f'Survey length: {duration.capitalize()} (about {DURATIONS[duration]} s with every profile '
                         'selected); actual time is recorded per range.',
                         'Levels are relative dB from an uncalibrated receiver. A quiet channel is not proof that '
                         'nothing transmits there: antenna, gain, sweep length and position all limit what a sweep sees.']
        from .receivers import RECEIVER_TYPES
        receiver_type = getattr(self.sdr_config, 'receiver', 'hackrf') or 'hackrf'
        metrics['band_survey'] = {'schema': 1, 'duration': duration, 'threshold_db': self.wireless.threshold_db,
                                  'receiver': RECEIVER_TYPES.get(receiver_type, receiver_type),
                                  'floor_percentile': FLOOR_PERCENTILE, 'level_unit': LEVEL_UNIT,
                                  'noaa_reference': self.reference is not None, 'position_known': self.position is not None,
                                  'profiles': profiles, 'notes': summary_notes + notes}
        return metrics, notes
