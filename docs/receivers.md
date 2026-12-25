# Spectrum receivers

Status as of 2026-12-25, Desktop 0.77.0rc1. Veilbreaker sweeps spectrum receive-only through one of three command-line tools. All three write the same CSV format, so the spectrum views, band survey and reports read them in the same way. Levels are **relative dB from an uncalibrated receiver**, not dBm.

Choose the receiver in **Configuration › Spectrum receivers**. **Configuration › RF receiver** holds the capture presets and gain controls, and its **Discover receivers** button runs the receiver's discovery tool. The [hardware catalog](hardware-roadmap.md) lists every family and its qualification status.

| Receiver setting | Tool | Covers | Range Veilbreaker accepts | Gain |
|---|---|---|---|---|
| HackRF (`hackrf`) | `hackrf_sweep`; discovery `hackrf_info` | HackRF One | 1–6000 MHz | LNA 0–40 dB, VGA 0–62 dB; amplifier and antenna power off by default |
| SoapySDR (`soapy_power`) | `soapy_power`; discovery `soapy_power --detect` | Any SoapySDR device: Ettus USRP B200/B210, LimeSDR, bladeRF, Airspy, SDRplay and others | 1–6000 MHz; the device sets the real limit | One overall gain, 0–76 dB |
| RTL-SDR (`rtl_power`) | `rtl_power`; discovery `rtl_test -t` | RTL2832U dongles | 24–1766 MHz | One overall gain, 0–50 dB |

Each sweep writes a `.capture.json` beside the CSV. It records the receiver, the tool and the exact command, so a report can always say which receiver made a trace.

## Installing the tools

- **HackRF:** the HackRF host tools (`hackrf_info`, `hackrf_sweep`). On Windows, set their folder in **Configuration › Spectrum receivers › Tools folder** if they are not on `PATH`.
- **SoapySDR on Windows:** install [radioconda](https://github.com/ryanvolz/radioconda). It includes SoapySDR and the UHD, LimeSuite, bladeRF, Airspy and SDRplay modules, but **not** `soapy_power`. Add it from the radioconda prompt with `pip install soapy_power`. Veilbreaker also looks in radioconda's `Scripts` folder.
- **SoapySDR on Linux:** the distribution's SoapySDR packages and device modules, then `pip install soapy_power`.
- **RTL-SDR:** the `rtl-sdr` package (`rtl_test`, `rtl_power`).

## Choosing a device

When more than one SoapySDR device is attached, put a SoapySDR device string in **Device**. For example:
- `driver=uhd` for a USRP B210;
- `driver=uhd,serial=31XXXXX` for a particular B210;
- `driver=lime` for a LimeSDR.

**Discover receivers** lists what SoapySDR finds. For a HackRF, **HackRF serial** chooses the board. For an RTL-SDR, **Device** is the dongle index (`0`, `1`, …).

## Sharing a radio

A radio that other software is using cannot sweep at the same time. For example, a B210 that serves a private cellular network is busy. Stop that software first. Readiness shows this note for SoapySDR receivers. Use a second receiver, such as the HackRF, to watch a private network's spectrum while it runs.

## Private and test networks

A cell that reports MCC 001 (test), MCC 999 (ITU-T E.212 internal use) or the CBRS shared HNI 315-010 is labelled **private or test network**. Veilbreaker does not look it up in public cell references, and it does not report "no reference match" for it.

## Limits

- No receiver is field-qualified yet. SoapySDR and RTL-SDR support is fixture-tested only; the [field acceptance protocol](qualification/field-acceptance-protocol-1.0.md) §14 has their first real checks.
- Gain is one number for SoapySDR and RTL-SDR. Veilbreaker does not set antenna ports or clock sources on them.
- A HackRF used through SoapySDR keeps its RF amplifier off. SoapySDR's single gain would switch the amplifier on above 51 dB, so when the device string names `driver=hackrf`, Veilbreaker splits the gain into LNA and VGA steps with `AMP=0` (`soapy_power -G`). With no device string set, the first device could be a HackRF, so the gain is limited to 51 dB; set the device (for example `driver=uhd`) to use more.
- Veilbreaker never transmits. It does not load custom FPGA images, and it does not configure the receiver beyond what the sweep command sets: frequency range, bin width, gain, the sweep count (HackRF and SoapySDR; `rtl_power` runs one sweep per call with `-1`) and, for SoapySDR, the sample rate (`-r`, default 2 MHz).
