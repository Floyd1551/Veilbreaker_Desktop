# Regional terrain and structure packs

Open **Configuration → Regional terrain and structure packs**. The **Add / download** tab can copy a local file or download one explicit HTTPS URL. The **Installed packs** tab shows coverage bounds, provider, source date, license/terms, SHA-256, install time and integrity status. Use **Verify SHA-256** after moving or restoring the data directory.

The **Area preview** tab compares a WGS84 bounding box with registered maps,
installed terrain and structure extents, and the active cell-reference records.
Choose the Huntsville preset or enter west, south, east and north, then select
**Check local data**. Select each layer for source details, example terrain
extent gaps, or cell-record counts grouped by radio and network. This is an
offline check. Terrain bounds do not expose internal no-data holes or establish
compatible datums; map bounds do not guarantee detail; and cell records are
estimated locations, not a complete tower inventory. Pack availability is
based on file presence and size, not a fresh checksum verification.

For a check for missing elevations, enable **Also check terrain for no-data** and
select an 11 × 11, 21 × 21, or 41 × 41 grid, or **Every pixel · full resolution**.
The grids are quick previews. The preview inspects cell centers using
available overlapping rasters and reports valid, outside-raster and no-data
counts, examples of missing coordinates, and declared datums and units. It
falls back to an overlapping raster where possible. This sparse check can miss
holes between points; it does not verify checksums, establish full coverage, or
replace an actual path assessment. Incompatible datum or unit declarations are
shown and cannot be combined for a terrain path. The check opens local files
only and can be cancelled.

The full-resolution scan reads every pixel of each overlapping terrain pack whose
centre lies inside the area. It counts valid and no-data pixels and checks each
hole against the other overlapping packs; a hole one of them fills is reported as
filled by overlap. Counts are per pack pixel, so shared areas count once per pack.
Areas outside every pack are the extent gaps above. The scan is limited to 16
packs and 50 million pixels (about a 0.6° square of 1/3 arc-second data); choose a
smaller area beyond that. It does not verify checksums, terrain accuracy or datum
compatibility, and it stops if a pack file changes during the scan.

After checking an area, choose **Save preview report** to save a standalone
HTML snapshot with the displayed layer statuses, sources, sample counts and
limitations. It is an area-preparation record, not a line-of-sight assessment.

## Huntsville preparation

Choose **Huntsville, AL area**, then **Find USGS terrain for area**. The preset `[-87.2, 34.3, -86.2, 35.2]` is a search box covering Huntsville and nearby areas, not a promise that any one product covers the whole box. Select a result, inspect its provider metadata, and enter the confirmed vertical datum and elevation units before downloading. Install adjacent products separately where necessary. In a path assessment, **Use installed path coverage** samples across compatible installed rasters. Missing data remains missing; the app does not interpolate terrain through gaps.

The catalog suggests tiles using reported bounds and publication dates. The
summary includes estimated remaining download size, already installed URLs and
extent gaps. Choose **All catalog results** to inspect older products. Suggested
tiles are a planning aid: reported extents, publication dates and a URL match
do not validate raster contents, datum or internal no-data gaps. If a result set
is truncated or bounds are missing, review the gaps and search a smaller area.

The catalog searches the [USGS National Map API](https://tnmaccess.nationalmap.gov/api/v1/docs) for 1/3 arc-second terrain GeoTIFFs. USGS [3DEP information](https://data.usgs.gov/datacatalog/data/USGS%3A3a81321b-c153-416f-98b7-cc8e5f0e17c3) identifies the source dataset. The catalog's product date is kept separate from download/install time. Veilbreaker does not infer a vertical datum or unit from a product title.

For a physical-structure pack, select **Physical structures · GeoJSON** and provide an authorized regional WGS84 Point FeatureCollection. Required properties: `structure_id`; optional: `owner`, `height_agl_m`. Enter the source's declared extent, provider, terms and date. Example:

```json
{"type":"FeatureCollection","features":[{"type":"Feature","geometry":{"type":"Point","coordinates":[-86.59,34.73]},"properties":{"structure_id":"SOURCE-123","owner":"Example","height_agl_m":30}}]}
```

The declared bounds describe the supplied records, not their completeness. A structure is not automatically a cellular transmitter, carrier site or the serving tower. The manager does not currently fetch or translate an FCC tower feed, connect a structure to OpenCellID, or show structure markers on the survey map. Tower records must be supplied as documented GeoJSON from a source the operator may use. Treat `owner` as source metadata, not carrier attribution.

Downloads are bounded, cancellable and installed only after validation. An optional published SHA-256 can be entered; otherwise the app computes one and labels it accordingly. Download URL query parameters are not retained in the manifest. Data files are stored under the app data directory's `regional-packs` folder, separately from the installed program, so they persist across upgrades. Downloads do not resume if interrupted. A download that ends before its declared length is rejected ("ended early") even without a published SHA-256, and terrain installs read every raster block once, so a truncated or damaged GeoTIFF whose header survived is refused instead of being recorded as an available pack (the progress line shows "Checking raster data"). A failed or cancelled download or install leaves existing packs unchanged. Staging folders and partial downloads left by a crash are ignored by the pack list and removed by the next install once untouched for 24 hours. The installed-pack status compares file size only; same-size damage is found by **Verify SHA-256**, and LOS and structure queries check the hash before use.

For LOS/Fresnel, open a selected cell reference candidate's path assessment and choose **Use installed terrain** for one file or **Use installed path coverage** for adjacent files. All selected rasters must declare the same vertical datum and elevation units. The resulting assessment lists the contributing raster checksums, source dates, bounds and sample counts. This is still conditional on the selected reference endpoint, antenna heights and terrain coverage; it is not a proof of serving-cell identity. Bare-earth terrain omits buildings and vegetation.
