"""Path trace: parse tracert/traceroute output and locate where packet loss begins.

Pure functions only; the collector that runs the commands lives beside them.
Only digits, the millisecond unit, '*' and IP addresses are read from the output,
so localized prose ("Request timed out.") does not affect parsing.
"""
import ipaddress
import re

TARGET_PATTERN = re.compile(r'[A-Za-z0-9](?:[A-Za-z0-9.-]{0,252})')
TARGET_ERROR = 'Path trace target must be a host name or IP address.'
MS_UNITS = {'ms', 'мс'}
NUMBER = re.compile(r'<?\d+(?:[.,]\d+)?')


def valid_target(target):
    """Return the stripped target, refusing anything that could be read as an option."""
    if not isinstance(target, str):
        raise ValueError(TARGET_ERROR)
    value = target.strip()
    if TARGET_PATTERN.fullmatch(value):
        return value
    try:
        ipaddress.ip_address(value)
    except ValueError:
        raise ValueError(TARGET_ERROR) from None
    return value


def trace_argv(target, system, max_hops=20):
    target = valid_target(target)
    if system == 'Windows':
        return ['tracert', '-d', '-h', str(max_hops), '-w', '1000', target]
    return ['traceroute', '-n', '-m', str(max_hops), '-w', '1', '-q', '3', target]


def _ip(token):
    token = token.strip('()[],')
    try:
        return str(ipaddress.ip_address(token))
    except ValueError:
        return None


def _hop_line(line):
    tokens = line.split()
    if not tokens or not tokens[0].isdigit():
        return None
    address, rtts = None, []
    rest = tokens[1:]
    index = 0
    while index < len(rest):
        token = rest[index]
        following = rest[index + 1] if index + 1 < len(rest) else ''
        if token == '*':
            rtts.append(None)
        elif NUMBER.fullmatch(token) and following.lower() in MS_UNITS:
            rtts.append(0.5 if token.startswith('<') else float(token.replace(',', '.')))
            index += 1
        elif token[-2:].lower() in MS_UNITS and NUMBER.fullmatch(token[:-2]):
            rtts.append(0.5 if token.startswith('<') else float(token[:-2].replace(',', '.')))
        else:
            ip = _ip(token)
            if ip and address is None:
                address = ip
        index += 1
    return {'hop': int(tokens[0]), 'address': address, 'rtts_ms': rtts}


def _parse(text):
    destination, hops = None, []
    for line in (text or '').splitlines():
        hop = _hop_line(line)
        if hop is not None:
            hops.append(hop)
            continue
        if destination is None and not hops:
            bracketed = re.search(r'[\[(]([0-9A-Fa-f:.]+)[\])]', line)
            candidate = _ip(bracketed.group(1)) if bracketed else None
            if candidate is None:
                candidate = next((ip for ip in map(_ip, line.split()) if ip), None)
            destination = candidate
    return destination, hops


def parse_tracert(text):
    """Windows tracert output, in any display language."""
    return _parse(text)


def parse_traceroute(text):
    """Linux traceroute -n output. With several responders on one hop, the first is kept."""
    return _parse(text)


def aggregate(hops, pings):
    rows = []
    for hop in hops:
        address = hop.get('address')
        ping = pings.get(address) if address else None
        sent = ping.transmitted if ping is not None and ping.transmitted else None
        rows.append({
            'hop': hop['hop'], 'address': address, 'trace_rtts_ms': list(hop.get('rtts_ms') or []),
            'sent': sent,
            'replies': ping.received if sent else None,
            'loss_pct': ping.loss_pct if sent else None,
            'best_ms': ping.min_ms if sent else None,
            'avg_ms': ping.avg_ms if sent else None,
            'worst_ms': ping.max_ms if sent else None,
            'jitter_ms': ping.jitter_ms if sent else None,
        })
    return rows


def loss_onset(rows, destination_reached, threshold_pct=20.0):
    responding = [r for r in rows if r.get('address') and r.get('loss_pct') is not None]
    onset = None
    for index, row in enumerate(responding):
        if all(later['loss_pct'] >= threshold_pct for later in responding[index:]):
            onset = row
            break
    deprioritised = [r['hop'] for r in responding
                     if r['loss_pct'] >= threshold_pct and (onset is None or r['hop'] < onset['hop'])]
    kind = 'path' if onset else ('deprioritised' if deprioritised else 'none')
    return {'kind': kind, 'onset_hop': onset['hop'] if onset else None,
            'onset_address': onset['address'] if onset else None, 'deprioritised_hops': deprioritised,
            'destination_reached': bool(destination_reached), 'threshold_pct': threshold_pct}


def _hop_list(hops):
    return ('hop ' if len(hops) == 1 else 'hops ') + ', '.join(str(h) for h in hops)


def trace_summary(rows, onset, target, destination_reached):
    responding = [r for r in rows if r.get('address') and r.get('loss_pct') is not None]
    kind = onset['kind']
    if kind == 'path':
        n = onset['onset_hop']
        dest_loss = responding[-1]['loss_pct']
        headline = (f"Packet loss starts at hop {n} ({onset['onset_address']}) and continues to the end "
                    f"of the path ({dest_loss:.0f}% at the last hop).")
        if n == 1:
            next_step = 'Hop 1 is your local gateway: check the local link or Wi-Fi first.'
        else:
            next_step = (f'Share this trace with the network owner for hop {n}. Routers often deprioritise '
                         'replies to these probes, so confirm with an application test.')
    elif kind == 'deprioritised':
        headline = (f"Some routers along the path ({_hop_list(onset['deprioritised_hops'])}) drop probe replies, "
                    'but later hops are clean, so traffic is passing normally.')
        next_step = 'No action needed for these hops; loss that does not continue to later hops is not reaching your traffic.'
    else:
        headline = f'No sustained loss on {len(rows)} hops to {target}.'
        next_step = 'If the application still feels slow, compare with a throughput test or a trace at a busier time.'
    if not destination_reached:
        headline += f' The trace did not reach {target}; the last hops may filter probes.'
    return {'headline': headline, 'next_step': next_step}
