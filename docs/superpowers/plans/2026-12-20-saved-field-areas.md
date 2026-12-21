# Saved field areas implementation plan

**Goal:** Retain named field areas and their last explicitly saved offline-data check across reopening.

**Architecture:** Keep profile persistence in a small SQLite store under the configured data directory. A compact panel in Area preview manages profiles. Fresh and restored reports share the existing coverage renderer and export path.

**Spec:** This increment follows Phase A of `docs/planning/V1_FIELD_PLATFORM.md` and the approved in-app regional-pack direction.

## Tasks

- [x] Validate and persist area names, exact WGS84 bounds, sample-grid and verification options, and optional coverage snapshots.
- [x] Guard updates and removal with stored revisions so a stale dialog cannot overwrite newer profile data.
- [x] Add explicit load, save-new, update and delete actions to Area preview.
- [x] Restore original report provenance and checked time. Require an explicit action to recheck local data or update a stored profile.
- [x] Invalidate the displayed result when bounds, check options or local pack state change.
- [x] Retain existing HTML export for restored checks.
- [x] Cover reopen, precision, rejected inputs, stale writes, failed reads, snapshot/options mismatch and narrow windows.
- [x] Check the current Mobile timestamp contract and correct Desktop compatibility for the installed development build.
- [x] Verify the complete Windows release and create its installer.

## Verification

The Windows release passed 794 source tests across 129 modules and its packaged CLI, GUI, terrain and map checks. The Android source compiled and passed 317 unit tests. An additional local-data check saved, reopened and exported a Huntsville snapshot with the original provenance intact. That check sampled 121 terrain points with no missing elevations and reported 313 cell-reference records and two overlapping structure packs.

## Review focus

Profiles describe an operator-selected rectangle. Each saved check keeps its original timestamp, dataset identities, hashes and coverage limits. Report loading must not initiate data checks or downloads. Inputs must round-trip exactly, and update/delete conflicts must preserve the newer profile. Existing profiles must remain recoverable when one operation fails.
