# Qualification records

Planned tests and their observed results for Veilbreaker Desktop releases. Historical checklists elsewhere in `docs/` are kept as they are.

- [1.0 field acceptance protocol](field-acceptance-protocol-1.0.md): the planned test, with 97 numbered steps in sections 0–14.
- [Field acceptance results template](field-acceptance-results-template.md): copy it for each run. `tests/test_qualification_docs.py` keeps its rows in step with the protocol.
- [Veilbreaker Mobile 1.0 phone test sheet](mobile-1.0-test-sheet.md): steps to run on a real phone before relying on Mobile 1.0.0, with Desktop 1.1.0 import.
- [1.0 readiness, 2026-12-23](1.0-readiness-2026-12-23.md): the eight 1.0 items with evidence, remaining steps and who can close each.
- [Source, artifact and version audit, 2026-12-22](source-artifact-version-audit-2026-12-22.md).
- [Third-party licensing in the build, 2026-12-22](third-party-licensing-2026-12-22.md): what ships, how notices are generated, open owner items.
- Results: [FA-2026-12-22-win11-upgrade](results/FA-2026-12-22-win11-upgrade.md), a partial run of the installation steps while upgrading the owner's install from 0.68.0rc1 to 0.77.0rc1. [FA-2026-12-22-win11-cli](results/FA-2026-12-22-win11-cli.md), command-line steps with the CI build of `884e041`: self-test, Nearby Wi-Fi, path trace, evidence verification and tamper detection.

Completed result sheets and their evidence belong here or in an owner-chosen archive, one sheet per build. Record the SHA-256 of each sheet and evidence folder. Keep superseded sheets; they are part of the program's history.
