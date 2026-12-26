"""Spectrum receivers: one setting chooses the host tool that sweeps.

``hackrf`` uses the HackRF host tools (unchanged). ``soapy_power`` drives any SoapySDR
device (Ettus USRP B200/B210 through UHD, LimeSDR, bladeRF, Airspy, SDRplay, RTL-SDR).
``rtl_power`` drives an RTL-SDR dongle. All three write the rtl_power CSV format, so
parsing, summaries, the band survey and reports are shared. Receive-only: the argument
lists below carry no transmit option, and no shell is used.
"""
import os
import re
import uuid
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import core
from .core import HackRFCollector, SDRRange, SweepSummary, run_command, utcnow_iso

RECEIVER_TYPES: Dict[str, str] = {
    "hackrf": "HackRF",
    "soapy_power": "SoapySDR (soapy_power)",
    "rtl_power": "RTL-SDR (rtl_power)",
}

# (discovery tool, sweep tool, lowest MHz, highest MHz, bin Hz range, gain dB range)
_LIMITS = {
    "soapy_power": ("soapy_power", "soapy_power", 1, 6000, (1_000, 5_000_000), (0, 76)),
    "rtl_power": ("rtl_test", "rtl_power", 24, 1766, (1_000, 2_800_000), (0, 50)),
}

# SoapyHackRF's overall gain switches the HackRF RF amplifier on above LNA max/2 + VGA max/2
# (20 + 31 dB). Veilbreaker keeps the amplifier off: a HackRF gets per-element gains with
# AMP=0, and with no device named the overall gain stays at or below this limit.
HACKRF_SOAPY_AMP_THRESHOLD_DB = 51


def _soapy_names_hackrf(device) -> bool:
    return bool(re.search(r"(?:^|,)\s*driver\s*=\s*hackrf\b", str(device or ""), re.I))


def hackrf_element_gains(total_db: int) -> str:
    """Split an overall gain into HackRF LNA (0-40, 8 dB steps) and VGA (0-62, 2 dB steps), amplifier off."""
    total = max(0, int(total_db))
    lna = min(40, (total // 2) // 8 * 8)
    vga = min(62, (total - lna) // 2 * 2)
    return f"AMP=0,LNA={lna},VGA={vga}"


SHARED_RADIO_NOTE = ("A radio in use by other software (for example a private network) cannot sweep; "
                     "stop that software first.")


def receiver_title(config) -> str:
    return RECEIVER_TYPES.get(getattr(config, "receiver", "hackrf"), RECEIVER_TYPES["hackrf"])


def normalise_receiver(value) -> Tuple[str, Optional[str]]:
    """(receiver type, note): unknown values fall back to HackRF with a note naming them."""
    text = str(value or "hackrf").strip().lower()
    if text in RECEIVER_TYPES:
        return text, None
    return "hackrf", f"Unknown receiver type {value!r} in the configuration; using HackRF."


class SweepToolCollector(HackRFCollector):
    """rtl_power-format sweep tools other than hackrf_sweep."""

    def __init__(self, config, artifact_dir: Path):
        super().__init__(config, artifact_dir)
        self.receiver = config.receiver
        (self.discovery_tool, self.sweep_tool, self.min_mhz, self.max_mhz,
         self.bin_limits, self.gain_limits) = _LIMITS[self.receiver]
        self.receiver_title = RECEIVER_TYPES[self.receiver]
        # Recorded in each capture for before/after comparison; None when no device is named.
        from .sdr_assessment import receiver_identity
        self.device_serial = receiver_identity(config, {})

    @property
    def tool_names(self) -> Tuple[str, str]:
        return self.discovery_tool, self.sweep_tool

    def tool_path(self, name: str) -> Optional[str]:
        found = super().tool_path(name)
        if found or self.config.tools_dir or os.name != "nt":
            return found
        # pip installs soapy_power into the environment's Scripts folder on Windows.
        for root in (Path(os.environ.get("ProgramData", "C:/ProgramData")) / "radioconda",
                     Path.home() / "radioconda", Path.home() / "AppData/Local/radioconda"):
            candidate = root / "Scripts" / (name + ".exe")
            if candidate.is_file():
                return str(candidate)
        return None

    def tools_available(self) -> bool:
        return bool(self.tool_path(self.discovery_tool) and self.tool_path(self.sweep_tool))

    def info(self) -> Tuple[Dict[str, Any], List[str]]:
        executable = self.tool_path(self.discovery_tool)
        if not executable:
            return {}, [f"{self.discovery_tool} not installed"]
        argv = [executable, "--detect"] if self.receiver == "soapy_power" else [executable, "-t"]
        res = run_command(argv, self.INFO_TIMEOUT_S * 2)
        base = {"sdr_backend": self.sweep_tool, "sdr_receiver": self.receiver, "sdr_tool_path": executable}
        if res.timed_out:
            return {}, [f"{self.discovery_tool} timed out; receiver presence remains unknown."]
        text = (res.stdout or "") + "\n" + (res.stderr or "")
        if self.receiver == "soapy_power":
            devices = [line.strip() for line in text.splitlines() if "driver=" in line]
            if devices:
                return dict(base, sdr_present=True, sdr_devices=devices, sdr_device_count=len(devices)), []
            if res.returncode == 0:
                return dict(base, sdr_present=False, sdr_device_count=0), ["soapy_power --detect found no SoapySDR devices."]
        else:
            found = re.search(r"Found\s+(\d+)\s+device", text)
            if found and int(found.group(1)) > 0:
                return dict(base, sdr_present=True, sdr_device_count=int(found.group(1))), []
            if "No supported devices found" in text:
                return dict(base, sdr_present=False, sdr_device_count=0), ["rtl_test found no RTL-SDR devices."]
        detail = self._tool_error(res.stderr) or self._tool_error(res.stdout)
        return {}, [f"{self.discovery_tool} failed rc={res.returncode}: {detail}; receiver presence remains unknown."]

    def _validate(self, r: SDRRange) -> None:
        import math
        if (not all(math.isfinite(v) and float(v).is_integer() for v in (r.min_mhz, r.max_mhz))
                or r.min_mhz < self.min_mhz or r.max_mhz > self.max_mhz or r.min_mhz >= r.max_mhz):
            raise ValueError(f"{self.receiver_title} range {r.label} requires whole MHz inside "
                             f"{self.min_mhz}-{self.max_mhz} MHz and min < max")
        if not 1 <= int(self.config.sweeps) <= 10000:
            raise ValueError("Sweep count must be 1..10000")
        low, high = self.bin_limits
        if not low <= int(self.config.bin_width_hz) <= high:
            raise ValueError(f"{self.sweep_tool} bin width must be {low}..{high} Hz")
        if self.receiver == "soapy_power" and int(self.config.bin_width_hz) * 2 > int(self.config.sample_rate_hz or 0):
            raise ValueError(f"soapy_power bin width {int(self.config.bin_width_hz)} Hz needs a sample rate of at least "
                             f"{int(self.config.bin_width_hz) * 2} Hz (two FFT bins); the sample rate is "
                             f"{int(self.config.sample_rate_hz or 0)} Hz.")
        low, high = self.gain_limits
        if not low <= int(self.config.gain_db) <= high:
            raise ValueError(f"{self.sweep_tool} gain must be {low}..{high} dB")
        if (self.receiver == "soapy_power" and not str(self.config.device or "").strip()
                and int(self.config.gain_db) > HACKRF_SOAPY_AMP_THRESHOLD_DB):
            raise ValueError(f"With no SoapySDR device set, gain above {HACKRF_SOAPY_AMP_THRESHOLD_DB} dB would switch on "
                             "a HackRF's RF amplifier if one is the first device. Set the device (for example "
                             f"driver=uhd) or use {HACKRF_SOAPY_AMP_THRESHOLD_DB} dB or less.")

    def argv(self, executable: str, r: SDRRange, out: Path) -> List[str]:
        span = f"{r.min_mhz:g}M:{r.max_mhz:g}M"
        if self.receiver == "soapy_power":
            gain = (["-G", hackrf_element_gains(self.config.gain_db)] if _soapy_names_hackrf(self.config.device)
                    else ["-g", str(int(self.config.gain_db))])
            argv = [executable, "-f", span, "-B", str(int(self.config.bin_width_hz)),
                    "-u", str(max(1, int(self.config.sweeps)))] + gain + [
                    "-r", str(int(self.config.sample_rate_hz)), "-F", "rtl_power", "-O", str(out), "-q"]
            if self.config.device:
                argv += ["-d", str(self.config.device)]
            return argv
        argv = [executable, "-f", f"{span}:{int(self.config.bin_width_hz)}", "-g", str(int(self.config.gain_db)), "-1"]
        if self.config.device:
            argv += ["-d", str(self.config.device)]
        return argv + [str(out)]

    def sweep_range(self, r: SDRRange, *, timeout_s: Optional[float] = None) -> SweepSummary:
        self._validate(r)
        executable = self.tool_path(self.sweep_tool)
        if not executable:
            raise RuntimeError(f"{self.sweep_tool} is not installed")
        safe_label = re.sub(r"[^A-Za-z0-9_.-]+", "_", r.label)
        out = self.artifact_dir / f"{self.receiver}_{safe_label}_{uuid.uuid4().hex[:10]}.csv"
        argv = self.argv(executable, r, out)
        span = max(1.0, r.max_mhz - r.min_mhz)
        timeout = max(15.0, min(120.0, 15.0 + span / 40.0 * max(1, self.config.sweeps)))
        if timeout_s is not None:
            timeout = max(10.0, min(120.0, float(timeout_s)))
        from .recovery import atomic_json
        capture = {"timestamp": utcnow_iso(), "receiver": self.receiver, "tool": self.sweep_tool, "command": argv,
                   "settings": asdict(self.config), "range": asdict(r), "device": self.config.device, "state": "running"}
        atomic_json(out.with_suffix(".capture.json"), capture)
        res = run_command(argv, timeout)
        out.with_suffix(".log.txt").write_text((res.stdout or "") + "\n" + (res.stderr or ""), encoding="utf-8")
        capture.update(returncode=res.returncode, timed_out=res.timed_out, state="finished")
        atomic_json(out.with_suffix(".capture.json"), capture)
        if res.timed_out:
            raise RuntimeError(f"{self.sweep_tool} timed out after {timeout:g} s; any partial capture was discarded")
        if res.returncode != 0:
            detail = self._tool_error(res.stderr) or self._tool_error(res.stdout)
            raise RuntimeError(f"{self.sweep_tool} failed rc={res.returncode}: {detail}")
        if not out.exists():
            raise RuntimeError(f"{self.sweep_tool} exited 0 but wrote no output file")
        bins = self.parse_sweep_csv(out, r.min_mhz * 1e6, r.max_mhz * 1e6)
        return self.summarize(r.label, r, bins, out)


def make_receiver(config, artifact_dir: Path) -> HackRFCollector:
    receiver, _note = normalise_receiver(getattr(config, "receiver", "hackrf"))
    if receiver == "hackrf":
        return HackRFCollector(config, artifact_dir)
    return SweepToolCollector(config, artifact_dir)
