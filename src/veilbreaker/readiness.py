"""Selected-run prerequisite checks; never acquire telemetry or send test traffic."""
import platform
import tempfile
from . import core


def check_selected(config, options):
    rows = []
    def add(item, state, detail):
        rows.append({'item': item, 'state': state, 'detail': detail})
    def executable(name):
        add(name, 'Available' if core.command_exists(name) else 'Missing',
            'Local executable lookup only; no command executed.')
    try:
        config.root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryFile(dir=config.root) as stream:
            stream.write(b'check')
        add('Evidence storage', 'Available', str(config.root))
    except OSError as exc:
        add('Evidence storage', 'Missing', str(exc))
    add('Host platform', 'Available' if platform.system() in ('Windows', 'Linux') else 'Untested', platform.system())
    if options.get('active') or options.get('guided'):
        executable('ping')
        add('Ping / DNS targets', 'Configured' if config.public_ping_target and config.dns_test_host else 'Missing',
            f'Ping: {config.public_ping_target or "unset"}; DNS: {config.dns_test_host or "unset"}. Reachability and DNS resolution untested.')
    if options.get('throughput'):
        executable('iperf3')
        add('Throughput server', 'Configured' if config.iperf3_server else 'Missing',
            f'{config.iperf3_server or "Set server in Configuration"}:{config.iperf3_port}. Server reachability and permission untested.')
    if options.get('path_trace'):
        if platform.system() == 'Windows':
            executable('tracert')
        elif platform.system() == 'Linux':
            executable('traceroute')
        executable('ping')
        add('Trace target', 'Configured' if config.public_ping_target else 'Missing',
            config.public_ping_target or 'Set a public ping target in Configuration › Network.')
    if options.get('wifi_scan'):
        if platform.system() == 'Windows':
            executable('netsh')
        elif platform.system() == 'Linux':
            executable('nmcli')
        add('Wi-Fi scan', 'Untested', 'Windows may require location permission; the Wi-Fi adapter must be enabled. No scan run by this checklist.')
    def receiver_rows():
        collector = core._make_receiver(config.sdr, config.artifacts_dir / 'readiness')
        for name in dict.fromkeys(collector.tool_names):
            if not any(row['item'] == name for row in rows):
                path = collector.tool_path(name)
                add(name, 'Available' if path else 'Missing',
                    path or f'Set the {collector.receiver_title} tools folder in Configuration › Spectrum receivers.')
        return collector

    def receiver_connection(collector):
        if any(row['item'] == 'Receiver connection' for row in rows):
            return
        detail = (f'{collector.receiver_title}: use Discover receivers in Configuration › RF receiver; verify antenna and '
                  'receiver settings. No device opened by this checklist.')
        if getattr(config.sdr, 'receiver', 'hackrf') == 'soapy_power':
            from .receivers import SHARED_RADIO_NOTE
            detail += ' ' + SHARED_RADIO_NOTE
        add('Receiver connection', 'Untested', detail)

    if options.get('sdr'):
        collector = receiver_rows()
        add('SDR ranges', 'Configured' if config.sdr.ranges else 'Missing',
            ', '.join(f'{r.label}: {r.min_mhz}–{r.max_mhz} MHz' for r in config.sdr.ranges) or 'Configure receive ranges.')
        receiver_connection(collector)
    if options.get('band_survey'):
        from .wireless_profiles import PROFILES
        collector = receiver_rows()
        chosen = [PROFILES[key].title for key in PROFILES if key in config.wireless.profiles]
        add('Band profiles', 'Configured' if chosen else 'Missing',
            f"{', '.join(chosen)}; survey length {config.wireless.duration}.")
        receiver_connection(collector)
    if options.get('ble_scan'):
        import importlib.util
        add('Bluetooth library', 'Available' if importlib.util.find_spec('bleak') else 'Missing',
            'bleak (optional bluetooth extra). Import lookup only; no adapter opened.')
        system = platform.system()
        if system == 'Windows':
            add('Bluetooth adapter', 'Untested', 'Passive scanning is supported by Windows; the adapter must be on.')
        elif system == 'Darwin':
            add('Bluetooth adapter', 'Missing', 'macOS does not support passive Bluetooth scanning.')
        else:
            add('Bluetooth adapter', 'Untested', 'Needs BlueZ 5.56 or later with experimental features enabled (bluetoothd --experimental) and kernel 5.10 or later.')
    if options.get('cellular'):
        available = core._pyserial_available() or platform.system() == 'Linux'
        add('Modem serial support', 'Available' if available else 'Missing', 'pyserial or Linux serial fallback; driver/device compatibility untested.')
        add('Modem configuration', 'Configured', f'Port: {config.cellular.port}; backend: {config.cellular.backend}. Review Settings.')
        add('Modem connection', 'Untested', 'No port probed. Verify the connected modem and selected port before acquisition.')
    if options.get('starlink'):
        availability = core.StarlinkCollector(config.starlink).backend_availability()
        backend = config.starlink.backend
        available = any(availability.values()) if backend == 'auto' else bool(availability.get(backend))
        add('Starlink backend', 'Available' if available else 'Missing', f'Selected: {backend}. Review backend dependencies in Configuration.')
        add('Starlink endpoint', 'Untested', f'{config.starlink.host}:{config.starlink.port}. No management request sent.')
    add('Scope', 'Information', 'Only selected diagnostic prerequisites were checked. Unselected hardware is optional. Available/configured does not mean connected or qualified. Recheck after changing settings or devices.')
    return {'checked_utc': core.utcnow_iso(), 'site_id': config.site_id, 'scenario': config.scenario,
            'selected': sorted(k for k,v in options.items() if v), 'rows': rows}
