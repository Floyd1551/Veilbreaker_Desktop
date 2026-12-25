"""Validation for everyday network target settings."""
import ipaddress
import re
from .core import AppConfig, INSTRUMENT_MODELS, InstrumentConfig, MODEM_DRIVERS


def target(value, name, optional=False):
    value = value.strip()
    if not value and optional:
        return None
    try:
        ipaddress.ip_address(value)
        return value
    except ValueError:
        pass
    try:
        ascii_name = value.rstrip(".").encode("idna").decode("ascii")
    except UnicodeError:
        ascii_name = ""
    if not ascii_name or len(ascii_name) > 253 or any(not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", part) for part in ascii_name.split(".")):
        raise ValueError(f"{name}: enter a hostname or IP address, without a URL, port or spaces")
    return ascii_name


def apply_network_settings(raw, ping, dns, server, port):
    cfg = AppConfig.from_dict(raw)
    cfg.public_ping_target = target(ping, "Ping target")
    cfg.dns_test_host = target(dns, "DNS test host")
    cfg.iperf3_server = target(server, "Throughput server", optional=True)
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("Throughput port must be between 1 and 65535")
    cfg.iperf3_port = port
    return cfg


def apply_hardware_settings(raw, values):
    """Merge only exposed connection fields, preserving acquisition and privacy choices."""
    cfg = AppConfig.from_dict(raw)
    cfg.cellular.port = values["cellular.port"].strip() or "auto"
    if any(ord(char) < 32 for char in cfg.cellular.port):
        raise ValueError("Serial port must not contain control characters")
    for section, name, choices in (
        ("cellular", "driver", {"auto", *MODEM_DRIVERS}),
        ("cellular", "backend", {"auto", "serial", "json"}),
        ("starlink", "backend", {"auto", "python", "grpcurl"}),
    ):
        value = values[f"{section}.{name}"]
        original = getattr(getattr(cfg, section), name)
        if value not in choices and value != original:
            raise ValueError(f"Unknown {section} {name}")
        setattr(getattr(cfg, section), name, value)
    if cfg.cellular.backend == "json" and not cfg.cellular.json_command:
        raise ValueError("Configure the cellular JSON adapter command in Advanced JSON before selecting that backend")
    cfg.starlink.host = target(values["starlink.host"], "Starlink host")
    port = values["starlink.port"]
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("Starlink port must be between 1 and 65535")
    cfg.starlink.port = port
    from .core import GPS_SOURCES
    if "gps.source" in values:
        if values["gps.source"] not in GPS_SOURCES:
            raise ValueError("Unknown GPS location source")
        port = (values.get("gps.port") or "").strip()
        if any(ord(char) < 32 for char in port):
            raise ValueError("GPS port must not contain control characters")
        baud = values.get("gps.baud", cfg.gps.baud)
        if type(baud) is not int or not 1200 <= baud <= 921600:
            raise ValueError("Unknown GPS baud rate")
        cfg.gps.source, cfg.gps.port, cfg.gps.baud = values["gps.source"], port or None, baud
    from .receivers import RECEIVER_TYPES
    receiver = values.get("sdr.receiver", cfg.sdr.receiver)
    unknown = getattr(cfg.sdr, "receiver_unknown", None)
    if not (unknown and receiver == unknown):
        if receiver not in RECEIVER_TYPES:
            raise ValueError("Unknown spectrum receiver type")
        cfg.sdr.receiver = receiver
        for name in ("receiver_unknown", "receiver_note"):
            cfg.sdr.__dict__.pop(name, None)
    for name in ("tools_dir", "serial", "device"):
        if f"sdr.{name}" not in values:
            continue
        value = values[f"sdr.{name}"].strip()
        if any(ord(char) < 32 for char in value):
            raise ValueError(f"SDR {name} must not contain control characters")
        setattr(cfg.sdr, name, value or None)
    return cfg


def apply_instrument_settings(raw, rows):
    """Merge the four Instruments rows; unused rows (model '') are dropped. JSON commands are kept by position."""
    cfg = AppConfig.from_dict(raw)
    existing = {index: item for index, item in enumerate(cfg.instruments)}
    result = []
    for index, row in enumerate(rows):
        model = row.get("model") or ""
        if not model:
            continue
        label = f"Device {index + 1}"
        if model not in INSTRUMENT_MODELS:
            raise ValueError(f"{label}: unknown instrument model")
        name = (row.get("name") or "").strip() or label
        port = (row.get("port") or "").strip()
        if any(ord(char) < 32 for char in name + port):
            raise ValueError(f"{label}: name and serial port must not contain control characters")
        baudrate = row.get("baudrate", 0)
        if type(baudrate) is not int or not 0 <= baudrate <= 4_000_000:
            raise ValueError(f"{label}: baud rate must be 0 (model default) to 4,000,000")
        mounting = row.get("mounting") if row.get("mounting") in ("wall", "ceiling") else "wall"
        # Rows are shown in saved order, so a row keeps the command saved at its position.
        command = existing[index].json_command if model == "json_lines" and index in existing else None
        if not port and not command:
            raise ValueError(f"{label}: choose a serial port" + (" or set instruments[n].json_command in Advanced JSON" if model == "json_lines" else ""))
        result.append(InstrumentConfig(name=name, model=model, port=port, baudrate=baudrate, mounting=mounting,
                                       json_command=command))
    cfg.instruments = result
    return cfg
