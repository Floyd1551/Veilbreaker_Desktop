# Veilbreaker Desktop 1.1.0 release notes

**1.1.0, 2026-12-28.** Not tagged or published; the owner decides when.

Desktop 1.1.0 pairs with Veilbreaker Mobile 1.0.0. It adds the Mobile projects library and accepts Mobile 1.0.0 captures. Everything else is as in [1.0.0](release-notes-1.0.0.md). Release history is in the [changelog](history/CHANGELOG.md).

## What is new

**Mobile projects** (Surveys → **Mobile projects…**)
- **Import project bundle…** reads a project bundle exported from Veilbreaker Mobile 1.0.0. Every item is checked against its SHA-256 fingerprint, its own format and the bundle's limits before anything is written; if any check fails, nothing is imported and the reason is shown.
- Desktop keeps exact copies in its own Mobile projects library, named by fingerprint, so importing the same bundle again adds nothing. When two bundles hold different copies of one project, the newest bundle's copy is shown.
- Importing only stores copies; nothing is analysed automatically. A capture can be used as diagnostic input, a survey opened in the mobile survey review, and a walk attached to a Desktop survey with **Attach walk from Mobile projects…**. Walk timing and positions remain unverified.

**Mobile 1.0.0 captures.** Captures labelled `1.0.0` keep their survey timing on import, like 0.8.25-dev to 0.8.40-dev. Mobile 1.0.0 records the modem and location ages exactly as 0.8.40-dev does; this was checked against the source. Other labels, such as `1.0.0-dev` or `1.0.1`, are not given that timing. The label is reported by the phone and does not prove which build made a capture.

## Compatible Veilbreaker Mobile

Veilbreaker Mobile **1.0.0** (version code 100, application ID `com.veilbreaker.companion`), signed with the owner's release key. A development build is signed with a different key, so it cannot be updated to 1.0.0 in place: export everything, uninstall, install 1.0.0 and restore. The steps are under "Upgrading to Mobile 1.0.0" in the [Mobile guide](android-mobile-unification.md).

## Known limits

The [1.0.0 known limits](release-notes-1.0.0.md#known-limits) still apply. Nothing is field-qualified yet, and passing tests are not hardware validation. A bundle from an older development build of Mobile without the projects feature cannot be imported, because those builds cannot export one.

## Licence

Copyright © 2026 Jesse C. Floyd. All rights reserved. Proprietary; see `LICENSE.txt` in the build and `THIRD-PARTY-NOTICES.txt` for open-source components.
