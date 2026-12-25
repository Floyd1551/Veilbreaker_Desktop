"""Connection forms only: editing these controls never opens a device."""
from PySide6.QtWidgets import QWidget, QVBoxLayout, QFormLayout, QLabel, QLineEdit, QComboBox, QSpinBox


BACKEND_EXPLANATIONS = {
    "cellular.backend": {
        "auto": "Automatic uses read-only serial AT commands when available, with a configured JSON adapter as fallback.",
        "serial": "Serial AT queries a modem over the selected port using read-only commands.",
        "json": "External JSON runs the adapter command configured in Advanced JSON; configure that command before saving.",
    },
    "starlink.backend": {
        "auto": "Automatic prefers the Python integration and can fall back to grpcurl when available.",
        "grpcurl": "External grpcurl must be installed and available on the system PATH.",
        "python": "Python integration requires the starlink_grpc module in Veilbreaker's Python environment.",
    },
}


from .receivers import RECEIVER_TYPES
from .modem_vendors import TITLES

class HardwareSettings:
    def __init__(self, tabs, config):
        self.fields = {}
        self.backend_help = {}
        specs = [
            ("Cellular", "Read-only modem connection. Choose Cellular in Investigate to collect. Automatic discovery only probes likely modem ports.", [
                ("cellular.port", "Serial port", "text", "auto, COM5 or /dev/ttyUSB2"),
                ("cellular.driver", "Modem driver", "choice", [("Automatic", "auto"), ("Generic 3GPP", "generic_3gpp"), ("Sierra EM9", "sierra_em9"), ("Quectel RM5xx / RG5xx", "quectel_rm5xx"),
                 *((TITLES[key], key) for key in TITLES)]),
                ("cellular.backend", "Collection backend", "choice", [("Automatic", "auto"), ("Serial AT", "serial"), ("External JSON adapter", "json")]),
            ], "Blank serial port uses automatic discovery. Adapter commands, baud rate, raw responses and device identifiers remain in Advanced JSON."),
            ("Starlink", "Read telemetry from the terminal management endpoint. Choose Starlink in Investigate to collect.", [
                ("starlink.host", "Terminal host", "text", "192.168.100.1"),
                ("starlink.port", "Management port", "port", None),
                ("starlink.backend", "Collection backend", "choice", [("Automatic", "auto"), ("External grpcurl", "grpcurl"), ("Python integration", "python")]),
            ], "Frozen packages use separately installed grpcurl. Location collection stays at its existing setting in Advanced JSON."),
            ("Spectrum receivers", "Choose the receiver type and the local host tools used for receive-only spectrum sweeps. "
             "HackRF uses hackrf_sweep; SoapySDR (Ettus USRP B200/B210, LimeSDR, bladeRF, Airspy, SDRplay) uses soapy_power; "
             "RTL-SDR dongles use rtl_power.", [
                ("sdr.receiver", "Receiver", "choice", [(title, key) for key, title in RECEIVER_TYPES.items()]),
                ("sdr.tools_dir", "Host tools folder", "text", "Blank: discover installed tools"),
                ("sdr.serial", "HackRF serial", "text", "Blank: use the available HackRF"),
                ("sdr.device", "Device", "text", "SoapySDR device string (driver=uhd) or RTL-SDR index; blank: first device"),
            ], "Receive presets, gains and sweep controls are in Configuration › RF receiver. A radio in use by other software "
               "(for example a private network) cannot sweep; stop that software first. Diagnostic sweep ranges and power settings "
               "remain in Advanced JSON. Saving does not change them."),
            ("GPS", "Location source for runs and surveys. Read only: Veilbreaker never writes to a GPS port.", [
                ("gps.source", "Location source", "choice", [("Automatic (gpsd, else serial)", "auto"), ("gpsd", "gpsd"),
                                                           ("USB GPS (NMEA serial)", "serial"), ("Off", "off")]),
                ("gps.port", "GPS serial port", "text", "COM7 or /dev/ttyACM0; blank: none"),
                ("gps.baud", "Baud rate", "choice", [(str(rate), rate) for rate in (4800, 9600, 19200, 38400, 57600, 115200)]),
            ], "Most USB GPS receivers send NMEA at 9600 or 4800 baud. Modem discovery never probes the GPS port. "
               "Without a fix the location stays unknown."),
        ]
        for title, introduction, fields, hint in specs:
            panel = QWidget()
            layout = QVBoxLayout(panel)
            layout.setContentsMargins(18, 18, 18, 18)
            layout.setSpacing(16)
            for text in (introduction,):
                note = QLabel(text)
                note.setWordWrap(True)
                note.setObjectName("muted")
                layout.addWidget(note)
            form = QFormLayout()
            form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
            form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
            for key, name, kind, values in fields:
                if kind == "choice":
                    control = QComboBox()
                    for caption, value in values:
                        control.addItem(caption, value)
                elif kind == "port":
                    control = QSpinBox()
                    control.setRange(1, 65535)
                else:
                    control = QLineEdit()
                    control.setPlaceholderText(values)
                    control.setClearButtonEnabled(True)
                control.setAccessibleName(name)
                self.fields[key] = control
                form.addRow(name, control)
            layout.addLayout(form)
            backend_key = title.lower() + ".backend"
            if backend_key in BACKEND_EXPLANATIONS:
                guidance = QLabel()
                guidance.setObjectName("muted")
                guidance.setAccessibleName(title + " backend guidance")
                guidance.setWordWrap(True)
                self.backend_help[backend_key] = guidance
                control = self.fields[backend_key]

                def update_guidance(_index=None, key=backend_key, field=control, target=guidance):
                    target.setText(BACKEND_EXPLANATIONS[key].get(
                        field.currentData(), "This backend value came from the saved configuration."))

                control.currentIndexChanged.connect(update_guidance)
                update_guidance()
                layout.addWidget(guidance)
            note = QLabel(hint)
            note.setWordWrap(True)
            note.setObjectName("muted")
            layout.addWidget(note)
            layout.addStretch()
            tabs.addTab(panel, title)
        self.sync(config)

    def sync(self, config):
        for key, control in self.fields.items():
            section, name = key.split(".")
            value = getattr(getattr(config, section), name)
            label = str(value)
            if key == "sdr.receiver" and getattr(config.sdr, "receiver_unknown", None):
                value = config.sdr.receiver_unknown
                label = f"Unknown type {value!r} (using HackRF)"
            if isinstance(control, QComboBox):
                index = control.findData(value)
                if index < 0:
                    control.addItem(label, value)
                    index = control.count() - 1
                control.setCurrentIndex(index)
            elif isinstance(control, QSpinBox):
                control.setValue(value)
            else:
                control.setText("" if value is None else str(value))

    def values(self):
        return {key: control.currentData() if isinstance(control, QComboBox)
                else control.value() if isinstance(control, QSpinBox) else control.text()
                for key, control in self.fields.items()}
