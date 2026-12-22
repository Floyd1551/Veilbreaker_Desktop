# Source, artifact and version audit — 2026-12-22

Handoff task F, first pass. Read-only: no version number, installer, packaging script or installed program was changed. Existing manifests and artifacts are kept as historical evidence. Every value below was read on 2026-12-22 from the place named; nothing is inferred from file names alone unless the row says so.

## What exists where

| Place | Identity read | How it was read |
|---|---|---|
| Source, branch `claude/sleepy-maxwell-cb546k` | Desktop `0.77.0rc1` (`pyproject.toml`, `src/veilbreaker/__init__.py`); Android `versionName 0.8.39-dev`, `versionCode 48` | Files at `9495c4e` |
| Source, owner's Windows checkout (`main`) | `90a4e7a`, Desktop `0.77.0rc1`, one uncommitted documentation edit | `git` on the owner's PC |
| Installed Windows program, `%LOCALAPPDATA%\Programs\Veilbreaker` | `veilbreaker 0.68.0rc1`; `veilbreaker.exe` SHA-256 `0d937de063b5495a7ebcf2c3d97af73230ee3bd0f4e8f5d322543a76f947726c`, written 2026-11-18 13:00; three uninstaller generations (`unins000`–`unins002`) | `veilbreaker.exe --version`, file hash, folder listing, its `build-manifest.json` |
| Owner's latest local Windows build, `dist\` | `0.77.0rc1`, built 2026-12-20 18:07–18:12. Setup `8e8fa466fa8753e790065856b66d923fd3133a92c57b78a39685a3e74a5d34b0` (588,724,616 bytes); ZIP `b3f86664f43c3b25377b463cd2d9d41baeb097373640a9137820ba6bb0bb7936` (686,668,772 bytes) | `.sha256` sidecars and `dist\Veilbreaker\build-manifest.json` |
| Previous "complete download" ZIP | `0.76.0rc1`, `0d3072517070f083cd0bde931d20b3169bb2abc12335757fefacde5741074165` | `.sha256` sidecar |
| Latest APK in `dist\` | `Veilbreaker-Mobile-0.8.30-dev-debug.apk`, SHA-256 `cd4493381015bf70b9ca9a6eabe554e98919a670c1d854081b8797259a3601f6`, 2026-11-17 | File hash. No 0.8.39 APK is in `dist\`; the 0.8.39 APK named in the handoff was not located in this pass. |
| CI, run 50936999657 (`dfda25a`) | Artifacts `Veilbreaker-Windows` (458,628,721 bytes, digest `sha256:0bd280c1…cf65d`), `Veilbreaker-Linux` (708,706,475, `sha256:f1b6bc03…952dc`), `Qualification-Windows`, `Qualification-Linux`; all expire 2027-03-22 | GitHub Actions API. The digest is of the artifact archive, not of the installer inside it. |
| GitHub releases and tags | None | GitHub API: both lists empty |

Capture formats agree across the shipped readers: Desktop and Android both accept only `schema_version` 1 of `veilbreaker.android.cellular`, `veilbreaker.mobile.survey` and `veilbreaker.mobile.walk`, and the USB bridge uses `protocol` 1. The reported app version inside a capture is separate. `VALIDATION_AND_BUILD.md` records that the distributed 0.8.39 APK reports `0.8.30-dev`, and Desktop accepts the audited timing versions 0.8.25-dev, 0.8.30-dev and 0.8.39-dev.

## Findings

1. **Build manifests misreport the app package.** Both manifests read (installed 0.68.0rc1 and dist 0.77.0rc1) list `"veilbreaker-desktop": "0.10.0rc1"` under `packages`, while their top-level `version` is correct. `build_release.py` records `importlib.metadata.distributions()`. On the owner's PC that metadata comes from an editable install last refreshed at 0.10, so every later manifest carries the stale number. The frozen program reports the correct version; only the manifest's package list is wrong. Re-running `setup.ps1` refreshes it.
2. **No manifest records the source commit.** A manifest identifies a build by version string, Python, platform and package list. It gives neither the commit nor whether the tree was clean. The 0.77.0rc1 build on the owner's PC was made from a checkout with an uncommitted edit, and its commit cannot be confirmed from the artifact. CI builds can be traced through the run's `head_sha`, but the manifest inside them does not carry it.
3. **The same version string names different builds.** `0.77.0rc1` is the version of the owner's 2026-12-20 build, of `main`, and of every CI build on this branch since, which carry two days of fixes. Nothing in the version or the file name tells them apart.
4. **Installed program is nine release candidates behind** (0.68.0rc1 against 0.77.0rc1), and the folder also holds user evidence. An upgrade over it, with evidence kept, has not been tried.
5. **No release is published or tagged.** CI artifacts are the only off-machine copies, and they expire after 90 days.
6. **Setup omitted the terrain extra** that the release build needs. Fixed on 2026-12-22 in `9495c4e`; see the agent log.

## Proposed next-release delivery (owner decision)

These are proposals. Changing release scripts, version numbers or installation is outside this first pass.

1. **One identity per build.** Add `source_commit` and `source_clean` (from `git rev-parse HEAD` and `git status --porcelain`) to `build-manifest.json`. Fail a release build whose package metadata for `veilbreaker-desktop` differs from `__version__`.
2. **One version per candidate.** Bump the release-candidate number whenever a build leaves the developer machine. The 1.0 candidate should be cut from one owner-approved commit on `main`, tagged, and built by CI. Installer and ZIP hashes are taken from that run.
3. **Record the build alongside its hashes.** Publish the CI-built Windows installer, Windows ZIP, Linux archive and `.deb` with their `.sha256` files and `build-manifest.json`. Use a draft GitHub release or another owner-chosen store, so artifacts outlive the 90-day expiry.
4. **Name the compatible companion.** State in the release notes which APK (by hash) and which reported versions Desktop accepts. Leave the capture `schema_version` at 1 unless a format actually changes.
5. **Qualify the upgrade path.** Before replacing the installed 0.68.0rc1, back up its evidence folder. Then try the 1.0 installer on a separate Windows account or machine, upgrading 0.68.0rc1 → candidate. Check that evidence, settings and regional packs survive, and record that as an acceptance result.
6. **Clean up old builds deliberately.** `dist\` on the owner's PC holds every Windows build from 0.10 to 0.77, at about 1.2 GB per version for 0.70 onward, plus 37 APKs. Keep the hashes and manifests in the qualification record; deleting binaries is the owner's call.

## Not checked

Signing (no build is code-signed; strategy undecided), the 0.8.39 APK's location and hash, the Linux `.deb` contents, the contents of the CI installer compared with the local one, and clean-machine installation.
