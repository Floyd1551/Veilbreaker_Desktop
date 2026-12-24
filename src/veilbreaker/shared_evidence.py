"""Shared copies of run evidence for survey exports.

A survey export is made to be handed to other people, so it leaves Bluetooth device
names out (owner decision, 2026-12-24). The run's own evidence ZIP is never changed:
when it holds advertised names, the export carries a shared copy with the names
removed, a fresh integrity manifest that records the original's SHA-256, and a note.
The complete original stays in Veilbreaker (History › Export test evidence).
"""
import hashlib
import json
import tempfile
import zipfile
from pathlib import Path

from .evidence import MANIFEST, verify_bundle, write_manifest

NAMED_FILES = ('metrics.json', 'report.json')
NOTE = 'SHARED-COPY.txt'
SUFFIX = '-shared'


def _without_names(value):
    """(value, changed): every Bluetooth device record loses its advertised name."""
    if isinstance(value, list):
        items = [_without_names(item) for item in value]
        return [item for item, _ in items], any(changed for _, changed in items)
    if not isinstance(value, dict):
        return value, False
    changed = False
    out = {}
    for key, item in value.items():
        out[key], item_changed = _without_names(item)
        changed = changed or item_changed
    # Device records of a passive Bluetooth scan carry a shortened address (ble_scan.summarise).
    if 'short_address' in out and out.get('name'):
        out['name'] = None
        changed = True
    return out, changed


def has_names(zip_path):
    """True when the evidence ZIP's metrics or report hold an advertised Bluetooth name."""
    with zipfile.ZipFile(zip_path) as archive:
        for name in NAMED_FILES:
            if name in archive.namelist():
                try:
                    if _without_names(json.loads(archive.read(name)))[1]:
                        return True
                except ValueError:
                    continue
    return False


def copy_for_export(zip_path, folder):
    """Put the evidence for a survey export into ``folder``.

    Returns (file name or None, note or None). Without names the original is copied
    byte for byte. With names, a verified original becomes a shared copy; an original
    that fails verification is left out, so the export never vouches for it."""
    import shutil
    zip_path, folder = Path(zip_path), Path(folder)
    if not has_names(zip_path):
        shutil.copyfile(zip_path, folder / zip_path.name)
        return zip_path.name, None
    check = verify_bundle(zip_path)
    if check.get('status') != 'verified':
        return None, (f'Evidence ZIP {zip_path.name} failed verification and holds Bluetooth device names, so it was '
                      'left out. Export it from History › Export test evidence to review it.')
    original_sha = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    target = folder / (zip_path.stem + SUFFIX + zip_path.suffix)
    with tempfile.TemporaryDirectory(prefix='veilbreaker-shared-') as temporary:
        work = Path(temporary)
        with zipfile.ZipFile(zip_path) as archive:
            manifest = json.loads(archive.read(MANIFEST))
            for name in archive.namelist():
                if name == MANIFEST:
                    continue
                data = archive.read(name)
                if name in NAMED_FILES:
                    cleaned, changed = _without_names(json.loads(data))
                    if changed:
                        data = (json.dumps(cleaned, indent=2, ensure_ascii=False) + '\n').encode('utf-8')
                (work / name).write_bytes(data)
        (work / NOTE).write_text(
            f'Shared copy of {zip_path.name} (SHA-256 {original_sha}).\n'
            'Bluetooth device names were removed from metrics.json and report.json for sharing. '
            'Every other file is unchanged; shortened addresses remain.\n'
            'The complete original is kept in Veilbreaker: export it from History › Export test evidence '
            'when complete evidence is needed.\n', encoding='utf-8')
        metadata = dict(manifest.get('metadata') or {},
                        derived_from={'file': zip_path.name, 'sha256': original_sha},
                        redaction='Bluetooth device names removed for sharing')
        write_manifest(work, metadata)
        with zipfile.ZipFile(target, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(work.iterdir()):
                archive.write(path, arcname=path.name)
    return target.name, f'Shared copy without Bluetooth device names: {target.name}'
