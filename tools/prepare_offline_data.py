"""Prepare optional, attributed offline deployment files from local downloads."""
import csv
import gzip
import hashlib
import json
import re
import shutil
import uuid
from pathlib import Path

from veilbreaker.cell_reference import COLUMNS, import_reference
from veilbreaker.map_pack import inspect_pack


def _hash(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


_EXPORT = re.compile(r'([0-9]{3})\.csv(\.gz)?')


def cell_exports(folder):
    """OpenCellID country exports staged as ``<MCC>.csv`` or ``<MCC>.csv.gz``, each with a
    ``<MCC>.json`` sidecar (source, license, date), in MCC order."""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    found = {}
    for path in folder.iterdir():
        match = _EXPORT.fullmatch(path.name)
        if not match or not path.is_file():
            continue
        mcc = match.group(1)
        if mcc in found:
            raise ValueError(f'MCC {mcc} is staged twice; keep one of {found[mcc].name} and {path.name}.')
        found[mcc] = path
    exports = []
    for mcc in sorted(found):
        sidecar = folder / f'{mcc}.json'
        if not sidecar.is_file():
            raise ValueError(f'{found[mcc].name} needs {sidecar.name} with its source, license and date.')
        exports.append((found[mcc], json.loads(sidecar.read_text(encoding='utf-8-sig'))))
    return exports


def _open_export(path):
    return gzip.open(path, 'rt', encoding='utf-8-sig', newline='') if path.name.endswith('.gz') else \
        path.open('r', encoding='utf-8-sig', newline='')


def combine_cell_exports(exports, work):
    """Return ``(cell_file, metadata, inputs)`` for ``prepare``.

    One export is used as staged. Several are written to ``work`` as one file with a
    single heading, and their sources and dates are listed together. ``inputs`` records
    each export's file name, MCC and SHA-256.
    """
    if not exports:
        raise ValueError('No OpenCellID country export is staged.')
    inputs = [{'file': path.name, 'mcc': int(path.name[:3]), 'sha256': _hash(path)} for path, _meta in exports]
    if len(exports) == 1:
        return exports[0][0], exports[0][1], inputs
    licences = {meta.get('license') for _path, meta in exports}
    if len(licences) != 1:
        raise ValueError('Staged cell exports carry different licences; bundle them separately.')
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    combined = work / 'cell-exports-combined.csv'
    with combined.open('w', encoding='utf-8', newline='') as out:
        out.write(','.join(COLUMNS) + '\n')
        for path, _meta in exports:
            with _open_export(path) as stream:
                first = stream.readline()
                values = next(csv.reader([first.strip()]), [])
                is_heading = values == COLUMNS
                if not is_heading and (len(values) != len(COLUMNS) or not re.fullmatch('[0-9]{3}', values[1])):
                    raise ValueError(f'{path.name} does not start with an OpenCellID heading or record.')
                if not is_heading:
                    out.write(first if first.endswith('\n') else first + '\n')
                shutil.copyfileobj(stream, out)
    mccs = ', '.join(path.name[:3] for path, _meta in exports)
    dates = {meta.get('date') for _path, meta in exports}
    metadata = {
        'source': f'OpenCellID MCC {mccs} country exports (operator supplied)',
        'license': licences.pop(),
        'date': dates.pop() if len(dates) == 1 else
        '; '.join(f"MCC {path.name[:3]}: {meta.get('date')}" for path, meta in exports),
    }
    for key, value in metadata.items():
        if not isinstance(value, str) or not value.strip() or len(value) > 500:
            raise ValueError(f'Combined cell reference {key} is missing or too long.')
    return combined, metadata, inputs


def prepare(map_file, map_sidecar, cell_file, destination, cell_metadata, *, fcc_archive=None, fcc_date=None,
            cell_inputs=None):
    map_file, map_sidecar, cell_file, destination = map(Path, (map_file, map_sidecar, cell_file, destination))
    if destination.exists():
        raise ValueError('Offline deployment destination already exists.')
    sidecar = json.loads(map_sidecar.read_text(encoding='utf-8'))
    actual_map_hash = _hash(map_file)
    if sidecar.get('sha256') != actual_map_hash:
        raise ValueError('CONUS map checksum does not match its sidecar.')
    map_info = inspect_pack(map_file)
    for key in ('source', 'license', 'date'):
        if not isinstance(cell_metadata.get(key), str) or not cell_metadata[key].strip():
            raise ValueError('Cell reference source, license and date are required.')
    staging = destination.with_name('.offline-data-' + uuid.uuid4().hex)
    try:
        staging.mkdir(parents=True)
        maps = staging / 'maps'
        maps.mkdir()
        staged_map = maps / 'CONUS-overview.pmtiles'
        shutil.copy2(map_file, staged_map)
        if _hash(staged_map) != actual_map_hash:
            raise ValueError('Copied CONUS map checksum does not match.')
        (maps / 'CONUS-overview.json').write_text(json.dumps(sidecar, indent=2), encoding='utf-8')
        reference = import_reference(staging / 'cell-reference', cell_file, cell_metadata,
                                     lambda: False, lambda _progress: None)
        db = staging / 'cell-reference' / reference['dataset_id'] / 'cells.sqlite'
        manifest = {
            'schema_version': 1, 'map_sha256': actual_map_hash,
            'map_source': sidecar.get('source_url'), 'map_source_build': sidecar.get('source_build'),
            'map_attribution': map_info['attribution'], 'map_bounds': map_info['bounds'],
            'cell_source_sha256': _hash(cell_file), 'cell_database_sha256': _hash(db),
            'cell_dataset_id': reference['dataset_id'], 'cell_rows': reference['accepted'],
            'cell_rejected': reference['rejected'], 'cell_unsupported': reference['unsupported'],
            'cell_source': cell_metadata['source'], 'cell_license': cell_metadata['license'],
            'cell_date': cell_metadata['date'],
            'cell_coverage': reference.get('coverage'),
            'cell_attribution': reference['attribution'],
            'limitations': ('Map bounds are not proof of detail at every zoom. OpenCellID positions are '
                            'community estimates, not verified physical towers or complete cell coverage.'),
        }
        if cell_inputs is not None:
            manifest['cell_inputs'] = cell_inputs
        if fcc_archive is not None:
            from veilbreaker.fcc_asr import install_conus_fcc_asr
            from veilbreaker.regional_packs import RegionalPackStore
            structures = install_conus_fcc_asr(RegionalPackStore(staging / 'regional-structures'),
                                               fcc_archive, fcc_date, lambda: False)
            manifest.update(structure_packs=[dict(pack_id=row['pack_id'],
                manifest_sha256=_hash(staging / 'regional-structures' / row['pack_id'] / 'manifest.json'))
                for row in structures['packs']],
                structure_record_count=structures['record_count'], structure_source_date=fcc_date,
                structure_archive_sha256=structures['archive_sha256'],
                structure_bounds_wgs84=structures['bounds_wgs84'],
                structure_coverage_note='Bounding rectangle; incomplete FCC reference, not serving-cell identity.')
        (staging / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
        staging.rename(destination)
        return manifest
    finally:
        if staging.exists():
            shutil.rmtree(staging)
