"""Nearby Wi-Fi from the operating system's own scan list. Receive-only.

Signal values are driver-reported quality percentages, not dBm. A band that
the operating system does not report is inferred from the channel only where
the channel number cannot also be a 6 GHz channel; otherwise it stays unknown.
Channel geometry is nominal 20 MHz (the scan does not report channel width).
"""
import re

BANDS = ('2.4 GHz', '5 GHz', '6 GHz')
_NON_6GHZ_24 = ('802.11b', '802.11g', '802.11n', '802.11ac')
_NON_6GHZ_5 = ('802.11a', '802.11n', '802.11ac')
_UNII3 = (149, 153, 157, 161, 165, 169, 173, 177)
SIGNAL_LABEL = 'signal quality % (driver-reported, not dBm)'


def infer_band(channel, radio_type):
    """(band, band_source) for a channel with no reported band; (None, None) if ambiguous.

    6 GHz channel numbers are 1, 5, 9, ... 233 (channel % 4 == 1), so those
    numbers are only placed in 2.4 or 5 GHz when the radio type rules 6 GHz out.
    """
    if not isinstance(channel, int) or isinstance(channel, bool):
        return None, None
    radio = (radio_type or '').strip().lower()
    if 1 <= channel <= 14:
        if channel % 4 != 1:
            return '2.4 GHz', 'inferred from channel'
        if radio in _NON_6GHZ_24:
            return '2.4 GHz', 'inferred from channel and radio type'
        return None, None
    if 36 <= channel <= 177 and channel % 4 == 0:
        return '5 GHz', 'inferred from channel'
    if channel in _UNII3 and radio in _NON_6GHZ_5:
        return '5 GHz', 'inferred from channel and radio type'
    return None, None


def _band_from_text(value):
    match = re.search(r'(2\.4|5|6)\s*GHz', value or '')
    return f'{match.group(1)} GHz' if match else None


def _band_from_frequency(mhz):
    if mhz is None:
        return None
    if 2400 <= mhz <= 2500:
        return '2.4 GHz'
    if 4900 <= mhz < 5925:
        return '5 GHz'
    if 5925 <= mhz <= 7125:
        return '6 GHz'
    return None


def _int(value):
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def _percent(value):
    match = re.search(r'(\d+(?:\.\d+)?)', value or '')
    return float(match.group(1)) if match else None


def _finish(entry, network, reported_band):
    channel = _int(entry.get('channel'))
    radio = entry.get('radio type')
    band, source = (reported_band, 'reported') if reported_band else infer_band(channel, radio)
    return {'ssid': network['ssid'], 'bssid': entry['bssid'], 'signal_pct': _percent(entry.get('signal')),
            'channel': channel, 'band': band, 'band_source': source, 'radio_type': radio or None,
            'authentication': network.get('authentication') or None}


def parse_netsh_bssids(text):
    """APs from `netsh wlan show networks mode=bssid`.

    Returns None when the output is not recognised (netsh field names are
    localized; the parser reads the English names), [] for a recognised empty list.
    """
    networks, entries = [], []
    network = entry = None
    for raw in (text or '').splitlines():
        ssid = re.match(r'^\s*SSID\s+\d+\s*:\s?(.*)$', raw)
        if ssid:
            network = {'ssid': ssid.group(1).strip()}
            networks.append(network)
            entry = None
            continue
        bssid = re.match(r'^\s*BSSID\s+\d+\s*:\s*(\S+)', raw)
        if bssid and network is not None:
            entry = {'bssid': bssid.group(1).lower(), 'network': network}
            entries.append(entry)
            continue
        if ':' not in raw or network is None:
            continue
        key, value = raw.split(':', 1)
        key = re.sub(r'\s+', ' ', key.strip().lower())
        value = value.strip()
        if entry is None:
            network.setdefault(key, value)
        else:
            entry.setdefault(key, value)
    if not networks:
        return [] if re.search(r'networks currently visible|Interface name', text or '') else None
    if entries and not any('channel' in e for e in entries):
        return None
    return [_finish(e, e['network'], _band_from_text(e.get('band'))) for e in entries]


def netsh_failure_note(text):
    # Network names are free text: leave SSID/BSSID lines out of the check.
    lowered = '\n'.join(line for line in (text or '').lower().splitlines()
                         if not re.match(r'\s*b?ssid\b', line))
    if 'location' in lowered and 'permission' in lowered:
        return ('Windows needs location permission for Wi-Fi scan results (Settings › Privacy & security › Location). '
                'Nearby networks remain unknown.')
    return None


def _split_terse(line):
    fields, current, escaped = [], [], False
    for char in line:
        if escaped:
            current.append(char)
            escaped = False
        elif char == '\\':
            escaped = True
        elif char == ':':
            fields.append(''.join(current))
            current = []
        else:
            current.append(char)
    fields.append(''.join(current))
    return fields


def parse_nmcli(text):
    """APs from `nmcli -t -f SSID,BSSID,CHAN,FREQ,SIGNAL,SECURITY,IN-USE device wifi list`."""
    aps = []
    for line in (text or '').splitlines():
        if not line.strip():
            continue
        fields = _split_terse(line)
        if len(fields) < 7:
            continue
        ssid, bssid, chan, freq, signal, security, in_use = fields[:7]
        if not re.fullmatch(r'[0-9A-Fa-f]{2}(:[0-9A-Fa-f]{2}){5}', bssid.strip()):
            continue
        frequency = _int(re.sub(r'\D', '', freq)) if re.search(r'\d', freq) else None
        band = _band_from_frequency(frequency)
        aps.append({'ssid': ssid, 'bssid': bssid.strip().lower(), 'signal_pct': _percent(signal),
                    'channel': _int(chan), 'band': band, 'band_source': 'reported' if band else None,
                    'radio_type': None, 'authentication': security.strip() or None,
                    'frequency_mhz': frequency, 'in_use': in_use.strip() == '*'})
    return aps


def _overlaps(band, first, second):
    # Nominal 20 MHz footprints: only 2.4 GHz channels (5 MHz apart) overlap.
    return band == '2.4 GHz' and first != second and abs(first - second) < 5


def channel_congestion(aps):
    placed = [a for a in aps if a.get('band') in BANDS and isinstance(a.get('channel'), int)]
    rows = {}
    for a in placed:
        row = rows.setdefault((a['band'], a['channel']), {'band': a['band'], 'channel': a['channel'], 'aps': 0,
                                                         'overlapping_aps': 0, 'strongest_signal_pct': None})
        row['aps'] += 1
        signal = a.get('signal_pct')
        if signal is not None and (row['strongest_signal_pct'] is None or signal > row['strongest_signal_pct']):
            row['strongest_signal_pct'] = signal
    for row in rows.values():
        row['overlapping_aps'] = sum(1 for a in placed if a['band'] == row['band'] and
                                     _overlaps(row['band'], row['channel'], a['channel']))
    return [rows[key] for key in sorted(rows, key=lambda k: (BANDS.index(k[0]), k[1]))]


def _count(n, noun):
    return f"{n} {noun}{'' if n == 1 else 's'}"


def scan_summary(aps, congestion, connected=None):
    unplaced = sum(1 for a in aps if a.get('band') not in BANDS or not isinstance(a.get('channel'), int))
    named = {a['ssid'] for a in aps if a.get('ssid')}
    network_count = len(named) + sum(1 for a in aps if not a.get('ssid'))
    busiest = None
    for row in congestion:
        if busiest is None or row['aps'] > busiest['aps']:
            busiest = {'band': row['band'], 'channel': row['channel'], 'aps': row['aps']}
    connected_aps = None
    if connected and connected[0] in BANDS and isinstance(connected[1], int):
        band, channel = connected
        same = sum(1 for a in aps if a.get('band') == band and a.get('channel') == channel)
        overlapping = sum(1 for a in aps if a.get('band') == band and isinstance(a.get('channel'), int) and
                          _overlaps(band, channel, a['channel']))
        connected_aps = max(same - 1, 0) + overlapping
    two_four = [a['channel'] for a in aps if a.get('band') == '2.4 GHz' and isinstance(a.get('channel'), int)]
    quietest = None
    if two_four:
        load = {c: sum(1 for ch in two_four if abs(ch - c) < 5) for c in (1, 6, 11)}
        quietest = min((1, 6, 11), key=lambda c: (load[c], c))
    if not aps:
        headline = 'No access points were reported by this scan.'
        next_step = 'Check that the Wi-Fi adapter is on and in range of the expected network, then scan again.'
    else:
        headline = (f"{_count(len(aps), 'access point')} on {_count(network_count, 'network')} "
                    f"{'is' if len(aps) == 1 else 'are'} in range.")
        if busiest:
            headline += f" Channel {busiest['channel']} ({busiest['band']}) is the busiest, with {busiest['aps']}."
        if connected_aps is not None:
            headline += f" Your connection's channel {connected[1]} is shared with or overlapped by {_count(connected_aps, 'other')}."
        if unplaced:
            headline += f" {unplaced} could not be placed on a band."
        units = ' Signal values are driver-reported quality %, not dBm.'
        if connected_aps is not None and connected_aps >= 5 and connected[0] == '2.4 GHz':
            channel = f'channel {quietest}' if quietest is not None and quietest != connected[1] else 'a less used channel'
            next_step = f'Consider {channel} or a 5 GHz connection; busy channels share airtime.' + units
        elif connected_aps is not None and connected_aps >= 5:
            next_step = 'Many access points share your channel; busy channels share airtime. Consider a less used channel.' + units
        else:
            next_step = 'Channel use looks manageable from this spot.' + units
    return {'ap_count': len(aps), 'network_count': network_count, 'unplaced': unplaced, 'busiest': busiest,
            'connected_channel_aps': connected_aps, 'quietest_24': quietest, 'headline': headline,
            'next_step': next_step}


MAX_STORED_APS = 200


class WiFiScanCollector:
    """Read the OS Wi-Fi scan list. Sends nothing; never joins a network."""
    name = 'wifi_scan'

    def __init__(self, connected=None, connected_bssid=None):
        self.connected = connected
        self.connected_bssid = (connected_bssid or '').strip().lower() or None

    def _connected_from_scan(self, aps):
        """The connected AP as the scan itself reports it: nmcli's in-use row, or the BSSID Windows connects to."""
        for ap in aps:
            own = ap.get('in_use') or (self.connected_bssid and (ap.get('bssid') or '').lower() == self.connected_bssid)
            if own and ap.get('band') in BANDS and isinstance(ap.get('channel'), int):
                return (ap['band'], ap['channel'])
        return self.connected

    def _command(self, system):
        if system == 'Windows':
            return ['netsh', 'wlan', 'show', 'networks', 'mode=bssid'], 10, 'windows_netsh_bssid'
        return (['nmcli', '-t', '-f', 'SSID,BSSID,CHAN,FREQ,SIGNAL,SECURITY,IN-USE', 'device', 'wifi', 'list',
                 '--rescan', 'no'], 20, 'linux_nmcli')

    def collect(self):
        import platform
        from . import core
        system = platform.system()
        if system not in ('Windows', 'Linux'):
            return {}, [f'Nearby Wi-Fi scan is not implemented for {system}.']
        argv, timeout, source = self._command(system)
        if not core.command_exists(argv[0]):
            return {}, [f'{argv[0]} is not available; nearby networks remain unknown.']
        res = core.run_command(argv, timeout)
        output = (res.stdout or '') + '\n' + (res.stderr or '')
        if res.timed_out:
            return {}, [f'{argv[0]} timed out after {timeout} s; nearby networks remain unknown.']
        if system == 'Windows':
            note = netsh_failure_note(output)
            if note:
                return {}, [note]
        if res.returncode != 0:
            first = next((line.strip() for line in output.splitlines() if line.strip()), 'no output')
            return {}, [f'{argv[0]} failed: {first}']
        if system == 'Windows':
            aps = parse_netsh_bssids(res.stdout)
            if aps is None:
                return {}, ['netsh output not recognised (the parser reads English field names); '
                            'nearby networks remain unknown.']
        else:
            aps = parse_nmcli(res.stdout)
        from .core import utcnow_iso
        aps = sorted(aps, key=lambda a: -(a['signal_pct'] if a.get('signal_pct') is not None else -1))
        congestion = channel_congestion(aps)
        connected = self._connected_from_scan(aps)
        summary = scan_summary(aps, congestion, connected)
        metrics = {
            'wifi_scan': {'source': source, 'scanned_utc': utcnow_iso(), 'aps': aps[:MAX_STORED_APS],
                          'stored_aps': min(len(aps), MAX_STORED_APS), 'congestion': congestion,
                          'summary': summary, 'connected': list(connected) if connected else None,
                          'signal_units': SIGNAL_LABEL},
            'wifi_scan_ap_count': len(aps),
        }
        if summary['busiest']:
            metrics['wifi_scan_busiest_channel_aps'] = summary['busiest']['aps']
        elif not aps:
            metrics['wifi_scan_busiest_channel_aps'] = 0
        if summary['connected_channel_aps'] is not None:
            metrics['wifi_scan_connected_channel_aps'] = summary['connected_channel_aps']
        notes = []
        notes.append(('Windows' if system == 'Windows' else 'NetworkManager')
                     + ' reports its most recent scan; it may not be from this moment.')
        return metrics, notes
