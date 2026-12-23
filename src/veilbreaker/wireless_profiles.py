"""Band profiles for the wireless survey: what each HackRF sweep covers and its channel grids.

Receive-only. A profile names the sweep ranges (whole MHz, as ``hackrf_sweep``
requires), a bin width suited to the band's channels, and the channel grids drawn
over the result. Grids are nominal channel plans from public standards and FCC
rules; activity in a channel shows energy there, not which device made it.

Grids are formulas, not hand-typed frequency lists. Each profile names the
bundled US band-plan entries it belongs to (``plan_labels``); the band-plan file
itself is not changed by channel detail.

Land-mobile radio (police, fire and other public-safety users) is band-level
only by the owner's decision: no channel grid exists for it here.
"""
from dataclasses import dataclass
from typing import Dict, List, Sequence, Tuple

# Sweep labels of band-survey captures. Recovery uses it to keep them out of the SDR report.
SWEEP_LABEL_PREFIX = 'survey_'


def is_band_survey_label(label):
    return str(label or '').startswith(SWEEP_LABEL_PREFIX)


@dataclass(frozen=True)
class Grid:
    label: str
    first_mhz: float
    spacing_mhz: float
    width_mhz: float
    count: int
    names: Tuple[str, ...] = ()
    first_number: int = 1
    number_step: int = 1


@dataclass(frozen=True)
class Channel:
    name: str
    centre_mhz: float
    low_mhz: float
    high_mhz: float
    grid: str


@dataclass(frozen=True)
class Profile:
    key: str
    title: str
    ranges: Tuple[Tuple[int, int], ...]
    bin_width_hz: int
    grids: Tuple[Grid, ...]
    weight: int
    band_level_only: bool
    plan_labels: Tuple[str, ...]


def _ble_names():
    # RF index 0, 12 and 39 are the advertising channels 37, 38 and 39.
    names, data = [], 0
    for rf in range(40):
        if rf in (0, 12, 39):
            names.append({0: 'BLE 37', 12: 'BLE 38', 39: 'BLE 39'}[rf])
        else:
            names.append(f'BLE {data}')
            data += 1
    return tuple(names)


def _tv_grids():
    grids = [Grid('TV', 57.0, 6.0, 6.0, 3, first_number=2),     # ch 2-4: 54-72 MHz
             Grid('TV', 79.0, 6.0, 6.0, 2, first_number=5),     # ch 5-6: 76-88 MHz
             Grid('TV', 177.0, 6.0, 6.0, 7, first_number=7),    # ch 7-13: 174-216 MHz
             Grid('TV', 473.0, 6.0, 6.0, 23, first_number=14)]  # ch 14-36: 470-608 MHz
    return tuple(grids)


_NOAA = ('WX2', 'WX4', 'WX5', 'WX3', 'WX6', 'WX7', 'WX1')

PROFILES: Dict[str, Profile] = {p.key: p for p in (
    Profile('noaa', 'NOAA Weather Radio', ((162, 163),), 5000,
            (Grid('NOAA', 162.400, 0.025, 0.025, 7, names=_NOAA),), 2, False,
            tuple(f'NOAA Weather Radio {n} (162.{400 + 25 * i:03d} MHz)' for i, n in enumerate(_NOAA))),
    Profile('ism433', '433 MHz devices', ((433, 435),), 10_000,
            (Grid('433 MHz band', 433.92, 0.0, 1.74, 1, names=('433.05–434.79 MHz band',)),
             Grid('433.92 MHz', 433.92, 0.0, 0.2, 1, names=('433.92 MHz',))), 1, False,
            ('433 MHz ISM (Region 2 amateur / Part 15)',)),
    Profile('ism915', '902–928 MHz ISM', ((902, 928),), 25_000,
            (Grid('LoRa uplink 125 kHz', 902.3, 0.2, 0.125, 64, first_number=0),
             Grid('LoRa uplink 500 kHz', 903.0, 1.6, 0.5, 8, first_number=64),
             Grid('LoRa downlink', 923.3, 0.6, 0.5, 8, first_number=0),
             Grid('Z-Wave', 908.42, 0.0, 0.2, 1, names=('Z-Wave 908.42 MHz',)),
             Grid('Z-Wave', 916.0, 0.0, 0.2, 1, names=('Z-Wave 916 MHz',))), 1, False,
            ('902-928 MHz ISM / Part 15', 'LoRaWAN US915 - Uplink', 'LoRaWAN US915 - Downlink',
             'Z-Wave US 908.42 MHz', 'Z-Wave US 916 MHz')),
    Profile('ism2400', '2.4 GHz', ((2400, 2484),), 100_000,
            (Grid('Zigbee/Thread', 2405.0, 5.0, 2.0, 16, first_number=11),
             Grid('BLE', 2402.0, 2.0, 2.0, 40, names=_ble_names()),
             Grid('Wi-Fi', 2412.0, 5.0, 20.0, 13, first_number=1)), 2, False,
            ('IEEE 802.15.4 / Zigbee 2.4 GHz Channels 11-26', 'Bluetooth / BLE 2.4 GHz',
             'Wi-Fi 2.4 GHz Channel 1 (center 2412 MHz)')),
    Profile('ism5800', '5.8 GHz ISM', ((5725, 5895),), 250_000,
            (Grid('Wi-Fi', 5745.0, 20.0, 20.0, 8, first_number=149, number_step=4),), 1, False,
            ('Wi-Fi 5 GHz Channel 149 (center 5745 MHz)', 'Wi-Fi 5 GHz Channel 177 (center 5885 MHz)')),
    Profile('fm', 'FM broadcast', ((88, 108),), 25_000,
            (Grid('FM', 88.1, 0.2, 0.2, 100, names=tuple(f'FM {88.1 + 0.2 * k:.1f}' for k in range(100))),), 1, False,
            ('FM broadcast',)),
    Profile('tv', 'Broadcast TV', ((54, 88), (174, 216), (470, 608)), 100_000, _tv_grids(), 1, False,
            ('Broadcast TV VHF low (ch 2–6)', 'Broadcast TV VHF high (ch 7–13)', 'Broadcast TV UHF (ch 14–36)')),
    Profile('aviation', 'ADS-B / UAT', ((1085, 1095), (975, 981)), 25_000,
            (Grid('ADS-B', 1090.0, 0.0, 2.0, 1, names=('ADS-B 1090 MHz',)),
             Grid('UAT', 978.0, 0.0, 2.0, 1, names=('UAT 978 MHz',))), 1, False,
            ('ADS-B 1090 MHz', 'UAT 978 MHz')),
    Profile('land_mobile', 'Land-mobile radio', ((150, 174), (450, 470)), 100_000, (), 1, True,
            ('Land mobile VHF', 'Land mobile UHF')),
)}

DURATIONS = {'quick': 30, 'standard': 120, 'thorough': 300}


def channels(profile: Profile) -> List[Channel]:
    """Every channel of a profile's grids, in grid order."""
    result = []
    for grid in profile.grids:
        for index in range(grid.count):
            centre = round(grid.first_mhz + grid.spacing_mhz * index, 6)
            name = grid.names[index] if grid.names else f'{grid.label} {grid.first_number + grid.number_step * index}'
            half = grid.width_mhz / 2
            result.append(Channel(name, centre, round(centre - half, 6), round(centre + half, 6), grid.label))
    return result


def budget_seconds(keys: Sequence[str], duration: str) -> Dict[str, float]:
    """Split the chosen survey length across the selected profiles by weight."""
    if duration not in DURATIONS:
        raise ValueError(f'Unknown survey length: {duration}')
    unknown = [key for key in keys if key not in PROFILES]
    if unknown or not keys:
        raise ValueError('Unknown band profile: ' + ', '.join(unknown) if unknown else 'No band profiles selected')
    total = sum(PROFILES[key].weight for key in keys)
    return {key: DURATIONS[duration] * PROFILES[key].weight / total for key in keys}
