"""Local vector icons for the desktop field workspace."""
from pathlib import Path

from PySide6.QtGui import QIcon


ICON_NAMES = frozenset({
    'overview', 'investigate', 'evidence', 'surveys', 'configuration',
    'tools', 'settings', 'network', 'guided', 'cellular', 'starlink',
    'sdr', 'throughput', 'wifi', 'bluetooth',
})
ASSETS = Path(__file__).parent / 'assets'
# Teal icons vanish on the teal #primary button, so primary buttons use <name>-dark.svg in this colour.
PRIMARY_ICON_COLOR = '#07232A'


def ui_icon(name, on_primary=False):
    if name not in ICON_NAMES:
        raise ValueError(f'Unknown workspace icon: {name}')
    return QIcon(str(ASSETS / 'icons' / f"{name}{'-dark' if on_primary else ''}.svg"))


def set_button_icon(widget, name):
    """Give a button its icon, dark on a #primary button. Set the object name first."""
    on_primary = widget.objectName() == 'primary'
    widget.setIcon(ui_icon(name, on_primary))
    widget.setProperty('iconKey', name + ('-dark' if on_primary else ''))


def icon_key(widget):
    """The icon set_button_icon gave the widget, or '' if it set none."""
    return widget.property('iconKey') or ''


def brand_icon():
    return QIcon(str(ASSETS / 'app.svg'))
