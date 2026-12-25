"""Vendor modem drivers built from the vendors' AT manuals.

Formats, sources, scaling and examples: docs/qualification/modem-at-formats-2026-12-25.md.
Every command here is a query or a documented read form; nothing changes modem state.
A value is set only from a field its manual defines, with the manual's scaling; fields
without a stated unit or radix are kept raw under a vendor-prefixed key. Personal
identifiers in these responses (IMSI, TMSI, MME identity) are never stored.
None of these drivers has been run against a physical modem.
"""
import re

TITLES = {
    "quectel_lte": "Quectel LTE (EC2x/EG2x/EC9x/EM05)",
    "simcom": "SIMCom SIM82xx/SIM83xx",
    "telit": "Telit LE910Cx",
    "fibocom": "Fibocom FM350",
    "cinterion": "Cinterion/Thales PLS62/ELS62",
    "ublox": "u-blox SARA-R4/SARA-R5/LARA-R6",
}

MATRIX_ROWS = [
    {"family": "Quectel EC2x/EG2x/EC9x/EM05 LTE (QENG)", "driver": "quectel_lte"},
    {"family": "SIMCom SIM82xx/SIM83xx 5G (CPSI)", "driver": "simcom"},
    {"family": "Telit LE910Cx LTE (#RFSTS)", "driver": "telit"},
    {"family": "Fibocom FM350 5G (GTCCINFO)", "driver": "fibocom"},
    {"family": "Cinterion/Thales PLS62/ELS62 (^SMONI)", "driver": "cinterion"},
    {"family": "u-blox SARA-R4/SARA-R5/LARA-R6 (UCGED, mode 2 only)", "driver": "ublox"},
]

_PATTERNS = {
    # The digit lookahead keeps the EC200/EG200 series (a separate AT manual) on the generic driver.
    "quectel_lte": r"\b(?:ec2\d|eg2\d|ec9\d|eg9\d|em05)(?!\d)",
    "simcom": r"\bsim8[23]\d\d",
    "telit": r"\ble910c",
    "fibocom": r"\bfm350",
    "cinterion": r"\b(?:pls62|els62)",
    "ublox": r"\b(?:sara-r[45]|lara-r6)",
}


def register(drivers):
    """Add the vendor drivers to core.MODEM_DRIVERS. Imports core lazily to avoid a cycle."""
    from . import core
    _at_lines, _csv_fields, _num, _intnum = core._at_lines, core._csv_fields, core._num, core._intnum

    def tenth(value):
        v = _num(value)
        return round(v / 10.0, 1) if v is not None else None

    def index(value, low, high):
        v = _intnum(value)
        return v if v is not None and low <= v <= high else None

    def band(prefix, value):
        mm = re.search(r"(\d+)\s*$", str(value or ""))
        return prefix + mm.group(1) if mm else None

    def lines(responses, command, prefix):
        return [_csv_fields(line, prefix) for line in _at_lines(responses.get(command, ""), command)
                if line.upper().startswith(prefix.upper())]

    class VendorDriver(core.ModemDriver):
        command = ""

        def matches(self, identity):
            return bool(re.search(_PATTERNS[self.driver_id], identity.lower()))

        def commands(self, capture_neighbors=True):
            return super().commands(capture_neighbors) + [self.command]

        def parse(self, responses):
            m = super().parse(responses)
            m["cellular_driver"] = self.driver_id
            m["cellular_adapter_level"] = "native_vendor"
            self.vendor(responses, m)
            return core.apply_canonical_rf(m)

        def vendor(self, responses, m):
            raise NotImplementedError

    class QuectelLTE(VendorDriver):
        driver_id, command = "quectel_lte", 'AT+QENG="servingcell"'

        def vendor(self, responses, m):
            for vals in lines(responses, self.command, "+QENG"):
                vals = [v.strip('"') for v in vals]
                if len(vals) >= 17 and vals[0].lower() == "servingcell" and vals[2].upper() == "LTE":
                    m.update(technology="LTE", cellular_rrc_state=vals[1], duplex_mode=vals[3], mcc=vals[4], mnc=vals[5],
                             cell_id=vals[6], tac=vals[12])
                    m["lte_pci"] = m["pci"] = _intnum(vals[7])
                    m["lte_earfcn"] = m["earfcn"] = _intnum(vals[8])
                    m["lte_band"] = band("B", vals[9])
                    m["lte_rsrp"], m["lte_rsrq"], m["lte_rssi"], m["lte_sinr"] = map(_num, vals[13:17])

    class SIMCom(VendorDriver):
        driver_id, command = "simcom", "AT+CPSI?"

        def vendor(self, responses, m):
            for vals in lines(responses, self.command, "+CPSI"):
                mode = vals[0].upper() if vals else ""
                if mode == "LTE" and len(vals) >= 14 and "-" in vals[2]:
                    m["technology"] = m.get("technology") if m.get("technology") == "5G NSA" else "LTE"
                    m["mcc"], m["mnc"] = vals[2].split("-", 1)
                    m["tac"] = re.sub(r"^0x", "", vals[3], flags=re.I)
                    m["cell_id"] = vals[4]
                    m["lte_pci"] = m["pci"] = _intnum(vals[5])
                    m["lte_band"] = band("B", vals[6])
                    m["lte_earfcn"] = m["earfcn"] = _intnum(vals[7])
                    m["lte_rsrq"], m["lte_rsrp"], m["lte_rssi"] = tenth(vals[10]), tenth(vals[11]), tenth(vals[12])
                    m["lte_sinr"] = _num(vals[13])
                elif mode == "NR5G_NSA" and len(vals) >= 7:
                    m.update(technology="5G NSA", nr_connectivity_mode="NSA")
                    m["nr_pci"] = _intnum(vals[1])
                    m["nr_band"] = band("n", vals[2])
                    m["nr_nrarfcn"] = m["nrarfcn"] = _intnum(vals[3])
                    m["nr_rsrp"], m["nr_rsrq"], m["nr_sinr"] = tenth(vals[4]), tenth(vals[5]), tenth(vals[6])
                    if len(vals) > 7: m["nr_scs_code"] = _intnum(vals[7])
                elif mode == "NR5G_SA" and len(vals) >= 11 and "-" in vals[2]:
                    m.update(technology="5G SA", nr_connectivity_mode="SA")
                    m["mcc"], m["mnc"] = vals[2].split("-", 1)
                    m["tac"] = re.sub(r"^0x", "", vals[3], flags=re.I)
                    m["cell_id"] = vals[4]
                    m["nr_pci"] = m["pci"] = _intnum(vals[5])
                    m["nr_band"] = band("n", vals[6])
                    m["nr_nrarfcn"] = m["nrarfcn"] = _intnum(vals[7])
                    m["nr_rsrp"], m["nr_rsrq"], m["nr_sinr"] = tenth(vals[8]), tenth(vals[9]), tenth(vals[10])

    class Telit(VendorDriver):
        driver_id, command = "telit", "AT#RFSTS"

        def vendor(self, responses, m):
            for vals in lines(responses, self.command, "#RFSTS"):
                plmn = vals[0].strip('"').split() if vals else []
                # The LTE form has exactly 16 fields; WCDMA and GSM forms differ and are left to the generic driver.
                if len(vals) != 16 or len(plmn) != 2 or not all(p.isdigit() for p in plmn):
                    continue
                m["technology"] = "LTE"
                m["mcc"], m["mnc"] = plmn
                m["lte_earfcn"] = m["earfcn"] = _intnum(vals[1])
                m["lte_rsrp"], m["lte_rssi"], m["lte_rsrq"] = _num(vals[2]), _num(vals[3]), _num(vals[4])
                m["tac"] = vals[5]
                if vals[6]: m["modem_tx_power_dbm"] = tenth(vals[6])
                m["telit_cell_id"] = vals[10]
                m["lte_band"] = band("B", vals[14])
                sinr = index(vals[15], 0, 250)
                m["lte_sinr"] = round(sinr / 5.0 - 20, 1) if sinr is not None else None

    class Fibocom(VendorDriver):
        driver_id, command = "fibocom", "AT+GTCCINFO?"

        def vendor(self, responses, m):
            body = _at_lines(responses.get(self.command, ""), self.command)
            if not body or not body[0].upper().startswith("+GTCCINFO"):
                return
            lte = nr = False
            for line in body[1:]:
                vals = _csv_fields(line)
                if len(vals) < 14 or vals[0] != "1":
                    continue
                if vals[1] == "4":
                    lte = True
                    m["mcc"], m["mnc"], m["tac"], m["fibocom_cell_id"] = vals[2], vals[3], vals[4], vals[5]
                    m["lte_earfcn"] = m["earfcn"] = _intnum(vals[6])
                    m["lte_pci"] = m["pci"] = _intnum(vals[7])
                    m["lte_band"] = band("B", vals[8])
                    snr = index(vals[10], -100, 100)
                    m["lte_sinr"] = snr / 2.0 if snr is not None else None
                    m["fibocom_lte_rsrp_index"] = _intnum(vals[12])  # only index 0 (< -140 dBm) is defined
                    rsrq = index(vals[13], 0, 34)
                    m["lte_rsrq"] = (rsrq - 40) / 2.0 if rsrq is not None else None
                elif vals[1] == "9":
                    nr = True
                    m.setdefault("mcc", vals[2]); m.setdefault("mnc", vals[3])
                    m["nr_nrarfcn"] = m["nrarfcn"] = _intnum(vals[6])
                    m["nr_pci"] = _intnum(vals[7])
                    m.setdefault("pci", m["nr_pci"])
                    m["nr_band"] = band("n", vals[8])
                    sinr, rsrp, rsrq = index(vals[10], 0, 127), index(vals[12], 0, 126), index(vals[13], 0, 126)
                    m["nr_sinr"] = (sinr - 47) / 2.0 if sinr is not None else None
                    m["nr_rsrp"] = float(rsrp - 157) if rsrp is not None else None
                    m["nr_rsrq"] = (rsrq - 87) / 2.0 if rsrq is not None else None
            if lte or nr:
                m["technology"] = "5G NSA" if lte and nr else "LTE" if lte else "5G"

    class Cinterion(VendorDriver):
        driver_id, command = "cinterion", "AT^SMONI"

        def vendor(self, responses, m):
            for vals in lines(responses, self.command, "^SMONI"):
                if len(vals) < 15 or vals[0].upper() != "4G":
                    continue
                state = next((v for v in vals[14:16] if v.upper() in {"CONN", "LIMSRV", "NOCONN", "SEARCH"}), None)
                m["technology"] = "LTE"
                m["lte_earfcn"] = m["earfcn"] = _intnum(vals[1])
                m["lte_band"] = band("B", vals[2])
                m["duplex_mode"], m["mcc"], m["mnc"], m["tac"], m["cell_id"] = vals[5], vals[6], vals[7], vals[8], vals[9]
                m["lte_pci"] = m["pci"] = _intnum(vals[10])
                if state == "CONN":
                    m["modem_tx_power_dbm"] = tenth(vals[11])
                m["lte_rsrp"], m["lte_rsrq"] = _num(vals[12]), _num(vals[13])
                if state: m["cellular_rrc_state"] = state
                if len(vals) >= 19 and vals[18] != "":
                    m["cinterion_rs_sinr"] = vals[18]  # unit not stated in the manual

    class UBlox(VendorDriver):
        driver_id, command = "ublox", "AT+UCGED?"

        def vendor(self, responses, m):
            body = _at_lines(responses.get(self.command, ""), self.command)
            if not body or not body[0].upper().startswith("+UCGED:"):
                return
            mode = _csv_fields(body[0], "+UCGED")[:1]
            if mode != ["2"]:
                m["ublox_note"] = (f"u-blox UCGED reporting is in mode {mode[0] if mode else 'unknown'}; the detailed report "
                                   "needs mode 2, which Veilbreaker does not set (read-only). Values remain unknown.")
                return
            model = (responses.get("AT+GMM", "") + " " + responses.get("ATI", "")).lower()
            rows = [_csv_fields(line) for line in body[1:3]]
            if len(rows) < 2:
                return
            ident, cell = rows
            # <rat> per all three manuals: 2 2G, 3 3G, 4 4G, 5 unknown, 6 LTE Cat M1, 7 NB-IoT.
            # Only 4, 6 and 7 use the LTE layout read below.
            rat = ident[0] if ident else ""
            if rat not in ("4", "6", "7"):
                name = {"2": "2G", "3": "3G", "5": "unknown"}.get(rat, f"unrecognised ({rat or 'missing'})")
                m["ublox_note"] = (f"u-blox UCGED reports radio access technology {name}; Veilbreaker reads only the "
                                   "LTE layout (4G, LTE Cat M1, NB-IoT). Values remain unknown.")
                return
            if "sara-r4" in model:
                if len(ident) < 3 or len(cell) < 9:
                    return
                m["mcc"], m["mnc"] = ident[1], ident[2]
                m["lte_earfcn"] = m["earfcn"] = _intnum(cell[0])
                m["lte_band"] = band("B", cell[1])
                m["tac"] = cell[4]
                m["lte_pci"] = m["pci"] = _intnum(cell[5])
                m["lte_rsrp"], m["lte_rsrq"] = _num(cell[6]), _num(cell[7])
                sinr = index(cell[8], 0, 250)
                m["lte_sinr"] = round(sinr / 5.0 - 20, 1) if sinr is not None else None
                return
            if len(ident) < 4 or len(cell) < 13:
                return
            m["mcc"], m["mnc"] = ident[2], ident[3]
            m["lte_earfcn"] = m["earfcn"] = _intnum(cell[0])
            m["lte_band"] = band("B", cell[1])
            m["tac"], m["cell_id"] = cell[4], cell[5]
            m["lte_pci"] = m["pci"] = _intnum(cell[6])
            rsrp = index(cell[10], 1, 96)
            m["lte_rsrp"] = float(rsrp - 141) if rsrp is not None else None
            if "lara-r6" in model:
                rsrq = index(cell[11], 0, 34)
                m["lte_rsrq"] = rsrq * 0.5 - 19.5 if rsrq is not None else None
            else:
                m["ublox_rsrq_index"] = _intnum(cell[11])  # SARA-R5 extended RSRQ: no mapping stated
            sinr = _num(cell[12])
            m["lte_sinr"] = sinr if sinr is not None and _intnum(cell[12]) != 255 else None

    for cls in (QuectelLTE, SIMCom, Telit, Fibocom, Cinterion, UBlox):
        cls.title = TITLES[cls.driver_id]
        drivers[cls.driver_id] = cls()
