# Saved field areas

Open **Configuration → Offline data → Regional terrain and structure packs → Area preview**.

1. Enter WGS84 bounds in west, south, east, north order. **Check offline coverage for this area** in Add / download also transfers the current terrain-search bounds.
2. Open **Check options** to choose a terrain sample grid or checksum verification. The collapsed summary shows the selected checks.
3. Choose **Check local data** to inspect the local maps, terrain packs, cell references and structure records.
4. Choose **Save new**, enter an area name and save. The area retains the entered bounds, check options and the displayed result.
5. On a later visit, select the area and choose **Load area**. The saved report shows its original checked time. **Save preview report** exports that report as HTML.
6. Run **Check local data** again when the installed data changes. Choose **Update area** to retain the refreshed result.

Area settings can be saved before checking local data. Changing bounds or check options clears the displayed result. Updating an area in that state saves its settings without a previous check. When another window has updated the same profile, load its latest revision before updating or deleting it.

The profiles are local to the configured application data directory in `field-areas.sqlite3`. Deleting a profile removes that definition and saved check. Dataset files, diagnostic evidence and survey journals have their own management controls.

Each result retains the dataset identities, source metadata, checksums and limitations recorded at the check time. A saved result describes data availability at that time. Check local data again to inspect the current files. Terrain sampling uses the selected sparse grid, which can miss gaps between sample coordinates.

## Mobile survey compatibility

Desktop accepts the audited shared-receipt timing contract from capture versions 0.8.25-dev, 0.8.30-dev, 0.8.39-dev, 0.8.40-dev and 1.0.0 (reviewed 2026-12-26: 0.8.40-dev did not change capture timing; reviewed 2026-12-28: 1.0.0 did not either). The installed Mobile 0.8.39 APK reports 0.8.30-dev in its capture envelope because of a previous hardcoded label. Mobile source now records its build version automatically.

Cellular values still require qualified phone location, complete cell identity and fresh observations within the existing timing limits. Unknown capture versions require an explicit compatibility review.
