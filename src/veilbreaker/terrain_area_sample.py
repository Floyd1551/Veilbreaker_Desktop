"""Optional checks of installed terrain cells over a survey area: a sparse grid preview or a full-resolution scan."""
import math
from contextlib import ExitStack

from .area_coverage import _intersection
from .regional_packs import _bounds
from .terrain_raster import _metadata, _path

MAX_PACKS = 16
MAX_SCAN_PIXELS = 50_000_000
MAX_CROSS_CHECKS = 200_000
STRIP_PIXELS = 1_000_000


def _checker(cancelled, message):
    def check():
        if cancelled():
            raise ValueError(message)
    return check


def _overlapping(store, area):
    rows = []
    for row in store.list_packs():
        if row.get('kind') != 'terrain' or row.get('status') != 'available':
            continue
        try:
            if _intersection(area, _bounds(row.get('bounds_wgs84'))):
                rows.append(row)
        except ValueError:
            continue
    if len(rows) > MAX_PACKS:
        raise ValueError(f'Terrain checks support at most {MAX_PACKS} overlapping packs; choose a smaller area.')
    return rows


def _open(stack, store, rows, check):
    import rasterio
    from pyproj import Transformer, network
    network.set_network_enabled(False)
    stack.enter_context(rasterio.Env(GDAL_PAM_ENABLED='NO', GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR', PROJ_NETWORK='OFF'))
    datasets = []
    for row in rows:
        check()
        path = _path(store.data_path(row['pack_id']))
        before = path.stat()
        ds = stack.enter_context(rasterio.open(path, driver='GTiff'))
        metadata = _metadata(ds, path, dict(source=row['source'], vertical_datum=row['vertical_datum'], units=row['units']))
        transformer = Transformer.from_crs('EPSG:4326', ds.crs, always_xy=True, allow_ballpark=False, only_best=True)
        datasets.append((row, path, before, ds, metadata, transformer))
    return datasets


def _valid_at(datasets, lon, lat):
    """``(inside, found)``: whether any raster covers the point, and whether one has a finite value there."""
    import numpy as np
    from rasterio.windows import Window
    inside = False
    for row, _path_, _before, ds, _metadata_, transformer in datasets:
        extent = row['bounds_wgs84']
        if not (extent[0] <= lon <= extent[2] and extent[1] <= lat <= extent[3]):
            continue
        x, y = transformer.transform(lon, lat, errcheck=True)
        pixel_row, pixel_col = ds.index(x, y)
        if not (0 <= pixel_row < ds.height and 0 <= pixel_col < ds.width):
            continue
        inside = True
        value = ds.read(1, window=Window(pixel_col, pixel_row, 1, 1), masked=True)
        if value.size and not bool(np.ma.getmaskarray(value)[0, 0]) and math.isfinite(float(value[0, 0])):
            return True, True
    return inside, False


def _unchanged(datasets):
    for _row, path, before, *_rest in datasets:
        after = path.stat()
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise ValueError('A terrain pack changed during the check. Retry with stable files.')


def _declarations(rows):
    datums = sorted({row['vertical_datum'] for row in rows})
    units = sorted({row['units'] for row in rows})
    return dict(datums=datums, units=units, compatible=len(datums) == 1 and len(units) == 1)


def sample_area(store, bounds, cancelled, grid_size=11):
    """Inspect grid-cell centers. Results never establish full raster coverage."""
    area = _bounds(bounds)
    if type(grid_size) is not int or not 2 <= grid_size <= 41:
        raise ValueError('Terrain preview grid must be between 2 and 41 points per side.')
    check = _checker(cancelled, 'Terrain preview cancelled.')
    check()
    note = ('Sparse grid sample only; unsampled no-data holes may exist. '
            'Terrain is bare earth. Checksums were not reverified by this preview.')
    rows = _overlapping(store, area)
    if not rows:
        return dict(status='no terrain packs', total=0, valid=0, missing=0, note=note, examples=[])
    west, south, east, north = area
    points = [(west+(east-west)*(x+.5)/grid_size, south+(north-south)*(y+.5)/grid_size)
              for y in range(grid_size) for x in range(grid_size)]
    valid = missing = outside = nodata = 0
    examples = []
    with ExitStack() as stack:
        datasets = _open(stack, store, rows, check)
        for lon, lat in points:
            check()
            inside, found = _valid_at(datasets, lon, lat)
            if found:
                valid += 1
                continue
            missing += 1
            if inside:
                nodata += 1
            else:
                outside += 1
            if len(examples) < 10:
                examples.append([round(lon, 6), round(lat, 6)])
        _unchanged(datasets)
    return dict(status='sampled', grid_size=grid_size, total=len(points), valid=valid, missing=missing,
                outside=outside, nodata=nodata, examples=examples, pack_count=len(rows), note=note, **_declarations(rows))


def _scan_window(ds, area, row):
    from rasterio.warp import transform_bounds
    from rasterio.windows import Window, from_bounds
    west, south, east, north = _intersection(area, _bounds(row['bounds_wgs84']))
    left, bottom, right, top = transform_bounds('EPSG:4326', ds.crs, west, south, east, north, densify_pts=21)
    window = from_bounds(left, bottom, right, top, transform=ds.transform)
    col0, row0 = max(0, math.floor(window.col_off)), max(0, math.floor(window.row_off))
    col1 = min(ds.width, math.ceil(window.col_off + window.width))
    row1 = min(ds.height, math.ceil(window.row_off + window.height))
    return Window(col0, row0, max(0, col1 - col0), max(0, row1 - row0))


def scan_area(store, bounds, cancelled):
    """Read every pixel of each overlapping terrain pack whose centre lies inside the area.

    Counts are per pack pixel. A no-data pixel counts as filled when another overlapping pack has a finite
    value at its centre. Areas outside every pack's extent are reported separately as extent gaps.
    """
    import numpy as np
    from pyproj import Transformer
    from rasterio.windows import Window
    area = _bounds(bounds)
    check = _checker(cancelled, 'Terrain scan cancelled.')
    check()
    note = ('Every terrain pixel whose centre lies inside the area was read at full resolution. '
            'No-data counts exclude holes filled by another overlapping pack. Areas outside every pack are '
            'reported as extent gaps. Terrain is bare earth. Checksums were not reverified by this scan.')
    rows = _overlapping(store, area)
    if not rows:
        return dict(status='no terrain packs', mode='full', pixels=0, valid=0, nodata=0, filled_by_overlap=0,
                    unchecked=0, examples=[], note=note)
    west, south, east, north = area
    pixels = valid = nodata = filled = unchecked = 0
    cross_checks = 0
    examples = []
    with ExitStack() as stack:
        datasets = _open(stack, store, rows, check)
        windows = [_scan_window(ds, area, row) for row, _p, _b, ds, _m, _t in datasets]
        total = sum(window.width * window.height for window in windows)
        if total > MAX_SCAN_PIXELS:
            raise ValueError(f'A full-resolution scan of this area would read {total:,} pixels; the limit is '
                             f'{MAX_SCAN_PIXELS:,}. Choose a smaller area or use a sample grid.')
        for index, (entry, window) in enumerate(zip(datasets, windows)):
            _row, _path_, _before, ds, _metadata_, _transformer = entry
            others = datasets[:index] + datasets[index + 1:]
            to_wgs84 = Transformer.from_crs(ds.crs, 'EPSG:4326', always_xy=True, allow_ballpark=False, only_best=True)
            columns = np.arange(window.col_off, window.col_off + window.width) + 0.5
            strip_rows = max(1, STRIP_PIXELS // max(1, window.width))
            for start in range(window.row_off, window.row_off + window.height, strip_rows):
                check()
                height = min(strip_rows, window.row_off + window.height - start)
                strip = ds.read(1, window=Window(window.col_off, start, window.width, height), masked=True)
                invalid = np.ma.getmaskarray(strip) | ~np.isfinite(np.ma.getdata(strip))
                grid_cols, grid_rows = np.meshgrid(columns, np.arange(start, start + height) + 0.5)
                a, b, c, d, e, f = tuple(ds.transform)[:6]
                xs, ys = a * grid_cols + b * grid_rows + c, d * grid_cols + e * grid_rows + f
                lons, lats = to_wgs84.transform(xs, ys, errcheck=True)
                inside = (lons >= west) & (lons <= east) & (lats >= south) & (lats <= north)
                pixels += int(inside.sum())
                valid += int((inside & ~invalid).sum())
                for lon, lat in zip(lons[inside & invalid], lats[inside & invalid]):
                    lon, lat = float(lon), float(lat)
                    if others:
                        if cross_checks >= MAX_CROSS_CHECKS:
                            unchecked += 1
                            continue
                        cross_checks += 1
                        if cross_checks % 1000 == 0:
                            check()
                        if _valid_at(others, lon, lat)[1]:
                            filled += 1
                            continue
                    nodata += 1
                    if len(examples) < 10:
                        examples.append([round(lon, 6), round(lat, 6)])
        _unchanged(datasets)
    if unchecked:
        note += (f' {unchecked:,} no-data pixels were not cross-checked against other packs '
                 f'(limit {MAX_CROSS_CHECKS:,}); treat them as missing.')
    return dict(status='scanned', mode='full', pixels=pixels, valid=valid, nodata=nodata, filled_by_overlap=filled,
                unchecked=unchecked, examples=examples, pack_count=len(rows), note=note, **_declarations(rows))
