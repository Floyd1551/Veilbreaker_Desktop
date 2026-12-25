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
NUMBER_WITH_UNIT = re.compile(r'(<?\d+(?:[.,]\d+)?)(\D+)')
ZONE_ID = re.compile(r'[A-Za-z0-9_.-]+')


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
    if '%' in value and not ZONE_ID.fullmatch(value.split('%', 1)[1]):
        raise ValueError(TARGET_ERROR)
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
        attached = NUMBER_WITH_UNIT.fullmatch(token)
        if token == '*':
            rtts.append(None)
        elif NUMBER.fullmatch(token) and following and following != '*' and not NUMBER.fullmatch(following) \
                and _ip(following) is None:
            # A number followed by its unit, whatever the language or code page ("ms", "мс", "毫秒").
            rtts.append(0.5 if token.startswith('<') else float(token.replace(',', '.')))
            index += 1
        elif attached and _ip(token) is None:
            value = attached.group(1)
            rtts.append(0.5 if value.startswith('<') else float(value.replace(',', '.')))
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


def aggregate(hops, pings, basis=None):
    basis = basis or {}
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
            'loss_basis': basis.get(address) if sent and ping.loss_pct is not None else None,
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
    reason = None
    addressed = [r for r in rows if r.get('address')]
    if not responding:
        kind, reason = 'unknown', 'no_loss_data'
    elif kind != 'path' and addressed[-1].get('loss_pct') is None:
        # The hops nearest the destination were not measured: clean or lossy is unknown.
        kind, reason = 'unknown', 'last_hop_unknown'
    elif kind == 'path' and not destination_reached and onset is responding[-1]:
        # Only the last router that answered is lossy and the trace stopped there: it may simply filter probes.
        kind, reason = 'unknown', 'only_last_hop_unreached'
        deprioritised = [h for h in deprioritised if h != onset['hop']]
    if kind != 'path':
        last_lossy = onset if reason == 'only_last_hop_unreached' else None
        onset = None
    else:
        last_lossy = None
    return {'kind': kind, 'reason': reason, 'onset_hop': onset['hop'] if onset else None,
            'onset_address': onset['address'] if onset else None, 'deprioritised_hops': deprioritised,
            'last_lossy_hop': last_lossy['hop'] if last_lossy else None,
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
    elif kind == 'unknown':
        if onset.get('reason') == 'only_last_hop_unreached':
            headline = (f"Only the last router that answered (hop {onset['last_lossy_hop']}) shows loss, and the trace "
                        'stopped there. It may filter probes, so where loss begins is unknown.')
            next_step = 'Test the application or the destination directly before blaming that router.'
        else:
            unmeasured = sum(1 for r in rows if r.get('address') and r.get('loss_pct') is None)
            headline = (f'Per-hop loss could not be measured for {unmeasured} responding hop'
                        f"{'' if unmeasured == 1 else 's'}, so where loss begins is unknown.")
            next_step = 'Check that ping is available and that the routers answer echo requests, then run the trace again.'
    else:
        silent = sum(1 for r in rows if not r.get('address'))
        if silent:
            answered = len(rows) - silent
            headline = (f"No sustained loss on the {answered} hop{'' if answered == 1 else 's'} that answered, "
                        f"to {target}. {silent} hop{' did' if silent == 1 else 's did'} not answer the trace.")
        else:
            headline = f'No sustained loss on {len(rows)} hops to {target}.'
        next_step = 'If the application still feels slow, compare with a throughput test or a trace at a busier time.'
    if not destination_reached:
        headline += f' The trace did not reach {target}; the last hops may filter probes.'
    return {'headline': headline, 'next_step': next_step}


PING_COUNT = 10
PING_WAIT_S = 1
PING_TIMEOUT_S = PING_COUNT * PING_WAIT_S + 15
TRACE_TIMEOUT_S = 90


def ping_hop(address):
    """Ping one router ten times. Returns (PingResult, loss_basis).

    The timeout outlasts a hop that drops every echo. When ping.exe prints its
    summary in another language, the run finished normally and every echo request
    was sent, so loss is calculated from the echo replies and labelled as such.
    A timed-out run leaves loss unknown.
    """
    import platform
    from . import core
    address = str(ipaddress.ip_address(address))
    if not core.command_exists('ping'):
        return core.PingResult(False, raw='ping command not installed', measured=False), None
    system = platform.system().lower()
    if system == 'windows':
        argv = ['ping', '-n', str(PING_COUNT), '-w', str(PING_WAIT_S * 1000), address]
    else:
        argv = ['ping', '-n', '-c', str(PING_COUNT), '-W', str(PING_WAIT_S), address]
    res = core.run_command(argv, PING_TIMEOUT_S, env={'LC_ALL': 'C'} if system == 'linux' else None)
    result = core._parse_ping_output((res.stdout or '') + '\n' + (res.stderr or ''), system=system,
                                     returncode=res.returncode)
    if res.timed_out:
        return core.PingResult(result.reachable, 0, result.received, None, result.min_ms, result.avg_ms,
                               result.max_ms, result.jitter_ms, result.raw), None
    if result.loss_pct is not None:
        return result, 'reported'
    if system == 'windows' and res.returncode in (0, 1) and (res.stdout or '').strip():
        loss = round((PING_COUNT - result.received) / PING_COUNT * 100, 1)
        return core.PingResult(result.reachable, PING_COUNT, result.received, loss, result.min_ms, result.avg_ms,
                               result.max_ms, result.jitter_ms, result.raw), 'calculated from echo replies'
    return result, None


class PathTraceCollector:
    """Trace the route to the configured target, then ping each responding hop."""
    name = 'path_trace'

    def __init__(self, target, cancelled=None):
        self.target = target
        self.cancelled = cancelled or (lambda: False)

    def collect(self):
        import platform
        from concurrent.futures import ThreadPoolExecutor
        from . import core
        system = platform.system()
        if system not in ('Windows', 'Linux'):
            return {}, [f'Path trace is not implemented for {system}.']
        if not (self.target or '').strip():
            return {}, ['Set a public ping target in Configuration › Network to trace a path.']
        try:
            argv = trace_argv(self.target, system)
        except ValueError as exc:
            return {}, [str(exc)]
        if not core.command_exists(argv[0]):
            return {}, ['tracert/traceroute not installed; path trace not run.']
        started = core.utcnow_iso()
        res = core.run_command(argv, TRACE_TIMEOUT_S)
        destination, hops = (parse_tracert if system == 'Windows' else parse_traceroute)(res.stdout or '')
        notes = []
        if res.timed_out:
            notes.append(f'{argv[0]} stopped after {TRACE_TIMEOUT_S} s; hops after the last line are unknown.')
        if not hops:
            first = next((line.strip() for line in ((res.stdout or '') + '\n' + (res.stderr or '')).splitlines()
                          if line.strip()), 'no output')
            return {}, notes + [f'{argv[0]} returned no hops ({first}); the path remains unknown.']
        addresses = sorted({h['address'] for h in hops if h['address']})

        def measure(address):
            return (core.PingResult(False), None) if self.cancelled() else ping_hop(address)

        if self.cancelled():
            notes.append('Cancelled after the trace; routers were not pinged, so per-hop loss is unknown.')
        with ThreadPoolExecutor(max_workers=8) as pool:
            measured = dict(zip(addresses, pool.map(measure, addresses)))
        results = {address: value[0] for address, value in measured.items()}
        basis = {address: value[1] for address, value in measured.items()}
        reached = destination is not None and destination in addresses
        rows = aggregate(hops, results, basis)
        onset = loss_onset(rows, reached)
        summary = trace_summary(rows, onset, self.target.strip(), reached)
        metrics = {
            'path_trace': {'target': self.target.strip(), 'destination': destination, 'destination_reached': reached,
                           'tool': argv[0], 'started_utc': started, 'rows': rows, 'onset': onset,
                           'summary': summary, 'pings_per_hop': PING_COUNT},
            'path_trace_hops': len(rows),
        }
        if onset['kind'] == 'path':
            metrics['path_trace_loss_onset_hop'] = onset['onset_hop']
        last = next((r for r in reversed(rows) if r['address'] == destination), None) if reached else None
        if last is not None and last['loss_pct'] is not None:
            metrics['path_trace_destination_loss_pct'] = float(last['loss_pct'])
        return metrics, notes
