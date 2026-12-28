# Veilbreaker Mobile consolidation

Veilbreaker Mobile is the single Android field application. Its first
consolidation phase builds on the current companion because that app implements
Desktop's established USB pairing, cellular evidence and optional location
contract. The recovered Veilbreaker Mobile v0.3.0 source is a separate earlier
project; it contains Wi-Fi, diagnostics, a local survey database and PDF/GeoJSON
reporting. Bring those capabilities forward in independently verified slices.

## Compatibility and evidence

- Preserve Android application ID `com.veilbreaker.companion`, the existing
  USB protocol and Desktop capture schema while developing the unified app.
- Keeping an ID alone does not guarantee an in-place upgrade: Android also
  requires a compatible signing identity. Current APKs are debug builds.
- The older Mobile app used `com.outpostrelay.veilbreakermobile`. Its private
  database is not automatically accessible to this app. A future migration
  needs an explicit export and import flow; do not claim data has migrated.
- Cellular values are what Android's public APIs expose, not a complete modem
  decode. Do not infer unreported identities or claim a channel-derived band
  is confirmed by the modem.
- Distinguish observed data, operator input, cached samples, calculated values
  and estimates. Location remains explicitly opted in. Wi-Fi scans and their
  timestamps can be cached or unavailable due to permissions, platform
  throttling, radio state, or manufacturer behavior.
- Desktop USB connection remains foreground-only, locally bound and explicitly
  approved. Switching away from that connection must not silently interrupt an
  active capture.

## Phased delivery

1. **One Android entry point and Wi-Fi inspection.** Retain the companion's
   working cellular/location USB transport, and add a standalone, read-only
   view of connected Wi-Fi and cached nearby observations. This view is not yet
   a Desktop collector or part of the cellular export schema.
2. **Standalone diagnostics.** An operator can run a bounded HTTPS download
   on a selected cellular or Wi-Fi network. It does not measure upload, jitter,
   packet loss, or sustained capacity. Further diagnostic work must retain
   explicit endpoints, cancellation and data-quality limits.
3. **Mobile surveys and migration.** Phone-only surveys can group up to 20
   explicitly selected captures and export the original survey as JSON.
   Desktop Surveys can review a mobile survey JSON, including operator notes,
   and save an individual capture as a new JSON file for the existing Android
   diagnostic-input workflow, or save and attach it through the existing cell
   selection dialog. A batch export creates a new folder with the original
   survey bytes, separate captures, and a manifest of hashes and point notes.
   Neither action starts a diagnostic. The extracted capture preserves its data, but
   survey point notes stay in the original mobile survey file. Capture JSON is
   re-encoded during extraction, so the standalone file has its own hash; retain
   the original survey for source context. This review does
   does not create a Desktop survey or automatically attach its points.
   Desktop's separate Imported mobile surveys library can retain exact source
   files under a content hash and reopen them offline. Its recoverable Trash
   hides copies without modifying the evidence and checks the hash on restore.
   A separately confirmed permanent-delete action removes only an intact copy
   already in that Trash; source files outside the library are unaffected.
   Open Desktop surveys also support explicitly attaching an exported mobile
   survey as a separate source, preserving its original bytes and point notes.
   Desktop map and floor-plan placement remain operator annotations separate
   from GPS. If one attachment is unavailable, unaffected evidence can still
   be viewed with a warning. Use “Recover mobile source” and select the exact
   original JSON. A missing copy can be restored; for a damaged copy, the
   original remains untouched and a separate hash-verified copy is recorded.
   Reports and bundles disclose recovery. Export and spatial edits require all
   attached sources to pass integrity checks.
   A read-only map preview shows recorded receiver locations and
   their quality, with notes kept as operator observations. Eligible cellular
   readings can appear in their time-checked observation's details; this does not
   establish a tower location or assign readings to manual positions. GeoJSON exports retain mobile
   capture and survey identifiers and the source survey hash.
   Design versioned, user-controlled interchange for prior Mobile survey data
   and Desktop surveys. Preserve GPS
   quality, source and capture timestamps; never convert manual positions into
   GPS evidence. Separate measured points from interpolated surfaces.
4. **Reports and tools.** The latest phone capture can be exported as a PDF
   field summary or as original JSON. Bring over further reports and calculators
   after verifying their calculations, evidence labels and offline behavior.
   Reassess the old position score, heatmap and automatic recommendations
   before reuse; they are not validated Desktop conclusions.
5. **Field qualification and release.** Exercise permission denial, cached and
   redacted data, SIM changes, USB disconnects and lifecycle changes on supported
   devices. Establish reproducible release signing and an upgrade/migration
   procedure before distributing a production APK.

## Mobile projects

A project on the phone groups captures, surveys and walks from one site, with
an optional site name, location and notes. A location is either typed by the
operator or taken from a capture's recorded fix, and it stays labelled that way.

**Export on the phone.** In Projects, open a project and choose **Export
project**, or choose **Export everything** for every project and every stored
capture, survey and walk. The Android file picker chooses where the bundle is
saved; Veilbreaker does not send it anywhere. The bundle is a ZIP file holding a
manifest and each item exactly as the phone stored it, each with its SHA-256
fingerprint. If an item is no longer on the phone, cannot be read, or is a walk
that is still recording, the export names it as left out instead of failing.

**Restore on the phone.** **Restore from bundle…** checks the whole bundle
before changing anything. It adds what is missing and never replaces what is
already there: an item or project that differs from the phone's copy is kept as
it is on the phone, and the result names it.

**Import on Desktop.** In Surveys, choose **Mobile projects…**, then **Import
project bundle…**. Every item is checked against its fingerprint, its own
format and the bundle's limits before anything is written; if any check fails,
nothing is imported and the reason is shown. Desktop keeps exact copies in its
own Mobile projects library, named by fingerprint, so importing the same bundle
again adds nothing. "Already present" counts items and project records that the
library already holds byte for byte. Surveys in the bundle are also added to
**Imported mobile surveys**. Items that no project references appear under
**Unfiled items**. A referenced item that was never imported shows "Not in this
bundle". Keep the original bundle as a backup.

**Nothing is analysed automatically.** Importing only stores copies. To use an
item, select it: **Use capture as diagnostic input** hands a capture to the
existing Android diagnostic-input workflow, and **Open survey** opens the
existing mobile survey review. To attach a walk, open a Desktop survey and
choose **Attach walk from Mobile projects…**; the walk is attached through the
existing walk-evidence path, and its radio timing and positions remain
unverified.

## Upgrading to Mobile 1.0.0

Mobile 1.0.0 is signed with the owner's release key. Development builds, such
as 0.8.40-dev, were signed with a debug key. Android installs an update only
when both are signed with the same key, so a development build cannot be
updated to 1.0.0 in place, and 1.0.0 cannot be replaced by a development build.
Uninstalling the app deletes everything it stores, so move the data out first:

1. On the development build, open **Projects** and choose **Export everything**.
   Save the bundle with the file picker. The result names anything left out;
   deal with it before going on.
2. Optional check: in Desktop 1.1.0, choose Surveys → **Mobile projects…** →
   **Import project bundle…** and import the bundle. A bundle that imports
   cleanly is complete and readable.
3. Copy the bundle off the phone, to the PC or other storage. Uninstalling does
   not delete files saved through the file picker in shared storage, but a copy
   elsewhere is the backup.
4. Uninstall the development build. This deletes its captures, surveys, walks,
   projects and settings.
5. Install Mobile 1.0.0 and grant the permissions again when asked.
6. In **Projects**, choose **Restore from bundle…** and pick the bundle. The
   latest capture, the archive, surveys, walks and projects are restored; the
   result says how many.

Settings such as the chosen SIM, tool favourites and an OpenCellID key are not
in the bundle; set them again. Later 1.x versions signed with the same key
install over 1.0.0 and keep the data.

The recovered source is in the user's local Veilbreaker backup under
`Mobile/Latest_Available_Source/VeilbreakerMobile_v0.3.0`; the implementation
in this repository remains the maintained source for the unified application.
