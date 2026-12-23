"""Configuration → Instruments: up to four read-only instrument connections. Editing never opens a device."""
from PySide6.QtWidgets import QComboBox, QGridLayout, QLabel, QLineEdit, QSpinBox, QVBoxLayout, QWidget

from .core import MAX_INSTRUMENTS
from .radar_protocols import MODELS

GUIDANCE = ('Veilbreaker only listens to these devices. Mounting is your statement of how the sensor is installed; '
            'it sets the live view. A JSON-lines command is set in Advanced JSON (instruments[n].json_command).')


class InstrumentSettings:
    def __init__(self, tabs, config):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(16)
        intro = QLabel('Radar modules and other instruments that report over a serial port. Open Investigate → '
                       'Radar and instruments to connect. Baud rate 0 uses the model default (LD2450 256000, '
                       'LD6004 115200).')
        intro.setWordWrap(True)
        intro.setObjectName('muted')
        layout.addWidget(intro)
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)
        for column, title in enumerate(('Name', 'Model', 'Serial port', 'Baud rate', 'Mounting')):
            heading = QLabel(title)
            heading.setObjectName('muted')
            grid.addWidget(heading, 0, column)
        self.rows = []
        for index in range(MAX_INSTRUMENTS):
            label = f'Device {index + 1}'
            name = QLineEdit()
            name.setPlaceholderText(label)
            name.setAccessibleName(f'{label} name')
            model = QComboBox()
            model.addItem('Not used', '')
            for key, caption in MODELS.items():
                model.addItem(caption, key)
            model.setAccessibleName(f'{label} model')
            port = QLineEdit()
            port.setPlaceholderText('COM7 or /dev/ttyUSB0')
            port.setAccessibleName(f'{label} serial port')
            port.setClearButtonEnabled(True)
            baud = QSpinBox()
            baud.setRange(0, 4_000_000)
            baud.setSpecialValueText('Model default')
            baud.setAccessibleName(f'{label} baud rate')
            mounting = QComboBox()
            mounting.addItem('Wall', 'wall')
            mounting.addItem('Ceiling', 'ceiling')
            mounting.setAccessibleName(f'{label} mounting')
            widgets = {'name': name, 'model': model, 'port': port, 'baudrate': baud, 'mounting': mounting}
            for column, key in enumerate(('name', 'model', 'port', 'baudrate', 'mounting')):
                grid.addWidget(widgets[key], index + 1, column)
            model.currentIndexChanged.connect(lambda _=None, w=widgets: self._enable(w))
            self.rows.append(widgets)
        grid.setColumnStretch(0, 2)
        grid.setColumnStretch(1, 3)
        grid.setColumnStretch(2, 2)
        layout.addLayout(grid)
        self.guidance = QLabel(GUIDANCE)
        self.guidance.setWordWrap(True)
        self.guidance.setObjectName('muted')
        self.guidance.setAccessibleName('Instrument guidance')
        layout.addWidget(self.guidance)
        layout.addStretch()
        tabs.addTab(panel, 'Instruments')
        self.sync(config)

    @staticmethod
    def _enable(widgets):
        used = bool(widgets['model'].currentData())
        for key in ('name', 'port', 'baudrate'):
            widgets[key].setEnabled(used)
        widgets['mounting'].setEnabled(used and widgets['model'].currentData() != 'json_lines')

    def sync(self, config):
        for index, widgets in enumerate(self.rows):
            item = config.instruments[index] if index < len(config.instruments) else None
            widgets['name'].setText(item.name if item else '')
            widgets['model'].setCurrentIndex(max(0, widgets['model'].findData(item.model if item else '')))
            widgets['port'].setText(item.port if item else '')
            widgets['baudrate'].setValue(item.baudrate if item else 0)
            widgets['mounting'].setCurrentIndex(max(0, widgets['mounting'].findData(item.mounting if item else 'wall')))
            self._enable(widgets)

    def values(self):
        return [{'name': w['name'].text(), 'model': w['model'].currentData() or '', 'port': w['port'].text(),
                 'baudrate': w['baudrate'].value(), 'mounting': w['mounting'].currentData()} for w in self.rows]

    def signals(self):
        result = []
        for widgets in self.rows:
            result += [widgets['name'].textChanged, widgets['model'].currentIndexChanged, widgets['port'].textChanged,
                       widgets['baudrate'].valueChanged, widgets['mounting'].currentIndexChanged]
        return result
