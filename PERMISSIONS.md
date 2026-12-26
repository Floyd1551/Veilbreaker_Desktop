# Authorization and scope register

Audit date 2026-12-20, America/Chicago; owner decisions added through 2026-12-26. This register records available evidence, not additional authority. A runtime permission setting controls tools, while the user's request defines the task.

## Current assignment

The owner explicitly requested a comprehensive shared engineering handoff and review of Claude's existing work. Creating or updating AGENTS.md, PROJECT_STATE.md, FEATURE_MATRIX.md, PERMISSIONS.md and HANDOFF.md is authorized. The owner explicitly excluded new product functionality from this assignment.

Read-only repository/history inspection, comparison with supplied commit `643b313`, documentation edits and verification tests support that request. No new release build, installation, hardware collection or product-branch integration is required by it. Claude's feature branch remains a reviewed, unmerged candidate.

On 2026-12-21 the owner explicitly instructed: “Commit the documents. I’m ready to get moving.” This authorizes committing the prepared handoff and its documentation indexes. It does not include the unrelated pre-existing progress-checklist edit or merge Claude's product changes.

## Directly recorded prior user authorizations

| Authorization | Evidence in the available owner conversation | Applicable scope |
| --- | --- | --- |
| Develop and enhance Veilbreaker Desktop and Mobile incrementally | Repeated requests to continue the roadmap, then detailed Desktop/Mobile direction | Ordinary implementation and verification within the assigned increment. Neither agent acquires authority to redefine the product. |
| Use the specified GitHub repository | “send it to my github” with `https://github.com/Floyd1551/Veilbreaker_Desktop`; later “Commit to github when finished” and “Make sure to commit the most recent build to Github” | Establishes the intended repository and prior task-specific pushes. It does not authorize force-pushing, branch deletion, public releases or arbitrary external messages. |
| Build Windows installers and install development builds | “Build the installer”, “Do the installer”, “Compile and install the new desktop build as well” | Prior build/install tasks. Identify the artifact and current application/device state before repeating an installation. Existing qualification records have their own dates and versions. |
| Clean the project directory | Request to remove unwanted backup/remnant files before publishing source | Previous source cleanup. Original recovery archives were retained outside the checkout. This is not a continuing request to delete arbitrary user data. |
| Operate the user's connected HackRF for the agreed workflow | User confirmed possession/connection and accepted a short receive-only 2400–2500 MHz sweep with antenna power off | Bounded receive workflows. No recorded authorization for RF transmission, firmware changes or arbitrary device reconfiguration. |
| Use the phone for development and live tests | Repeated connection/unlock confirmations, SIM 1 selection for a verification run | Authorized-device/foreground application workflows. Historical readiness does not establish that a device is connected today. SIM 1 was a task-specific test choice. |
| Implement the live USB design | Explicit approval of `2026-10-13-android-usb-input-design.md` | Explicit ADB device selection, phone-armed foreground collection, sessions capped at five minutes, disconnect/partial retention and no Wi-Fi listener for this USB design. |
| Inspect reference applications and their source | User named Network Survey, G-MoN-Pro, Net Analyzer, Network Analyzer, Wi-Fi Analyzer and All Radio Tools | Research and permitted reuse with license/provenance review. This does not establish permission to redistribute proprietary assets, private application data or third-party credentials. |
| Use online resources when appropriate | User specifically allowed online resources, including OpenCellID, while preferring offline capability | User-initiated provider features with clear provenance and terms. No blanket authorization for bulk scraping, background uploads or provider-license violations. |
| Use supplied offline data | User supplied a CONUS PMTiles file and `311.csv`, confirmed OpenCellID country-export provenance, requested base deployment/testing and CONUS expansion | Incorporation through the verified data/provenance workflows. Preserve the distinction between estimated cells and physical towers. |
| Manage saved diagnostics and surveys in the application | Explicit delete, complete/reopen, report management and Clear workspace requests | Existing application actions, dependency checks, recoverable Trash and confirmations. Clearing the workspace does not delete captured evidence. |
| Create a complete downloadable project archive | “Put everything into a zip for download” | The delivered dated bundle. No standing external sharing permission is inferred. |
| Use Claude as an additional peer development agent | Current owner request | Shared objectives, architecture and source of truth. Neither agent independently overrides the owner or the other agent's assigned files. |

The user supplied an OpenCellID key during earlier work and confirmed saving it on the phone. Its value is intentionally absent from this documentation. That event authorizes the described application integration, rather than publication of a credential.

## Owner decisions, 2026-12-21 to 2026-12-26

Recorded in the coordination log as given in the owner's conversation with Claude:

| Decision | Scope |
| --- | --- |
| Install development builds over the existing Veilbreaker install whenever needed | Keep run history and offline data (CONUS map, cell references, structures). Verify them before and after each install |
| Copyright holder is Jesse C. Floyd; licensing is proprietary | `LICENSE`, About box, report footers, installer metadata. Outpost Relay is not a set-up organisation and is not named |
| Version stays 0.77.0rc1 until the planned cycle is complete, then 1.0.0 | No other version changes |
| Unsigned builds for personal use; Microsoft Artifact Signing once others install it | Code signing is not set up now |
| D-1: personal-use release with no licence page in setup | `installer/LICENSE-AGREEMENT.txt` waits for attorney review |
| D-2: the contact address for licence requests is in `legal.CONTACT_EMAIL` | LGPL written offer, `.deb` maintainer, installer contact, About box. Do not repeat it in logs or commit messages |
| D-3: update Veilbreaker Mobile to match the Desktop work | `android-companion/` changes are authorised for that work |
| D-4: "live" means merging to main; the repository stays private | Merge at 1.0.0, then a consistency review. No public release |
| D-5: the owner stages OpenCellID exports for MCC 310 and 312–316 | The owner's account token is never handled by an agent or stored in the repository |
| FreeXL and SpatiaLite under MPL-1.1 (2026-12-26: "Go for the best licensing option") | Chosen from their MPL-1.1 / GPL / LGPL options; recorded in the licensing record and the notices |
| Hardware: a HackRF now, a B210 later, three cellular routers | Receive-only use; equipment in `docs/planning/OWNER_HARDWARE.md` |

A tag build creates a **draft** GitHub release; publishing it remains the owner's action.

## Repository-recorded owner decisions with secondary evidence

[The later entry in Claude's candidate coordination log](https://github.com/Floyd1551/Veilbreaker_Desktop/blob/643b31315a3ca93514fd02b46e0559269cbe5b23/docs/planning/AGENT_HANDOFF.md) records that the owner approved a scrollable survey-placement dialog, keeping historical `codex/*` branches, allowing Claude planning-document updates, and fast-forwarding main to `f4f1c68`. The checked-out main copy contains only the earlier assessment. The corresponding direct Claude conversation is unavailable in this Codex chat. Treat those entries as attributed repository records, preserving their stated scope.

The log's Desktop-only assignment and owner-coordinated main integration are existing working conventions. The overall project also includes Mobile, which requires an assigned task and contract coordination.

## Requests that were local exceptions

- “Don't worry about testing” applied to a low-usage advanced-band-plan delivery. The owner subsequently requested more tests and accuracy checks. It is not a global instruction to skip verification.
- “Don't worry about SDR on this very next run” scoped one Mobile increment. SDR remains part of the Desktop roadmap.
- “Skip satellite check” scoped one GNSS device check. It does not qualify the satellite workflow.
- Usage percentages and time windows were scheduling context for individual work sessions, not enduring technical requirements.

## Boundaries and unavailable authorizations

No direct authorization was found for root/private-modem access, bypassing phone permissions, RF transmission, destructive history rewrites, deleting historical branches, silently discarding uncommitted changes, publishing secrets or sending messages to third parties. Evaluate any such future request from its actual scope rather than interpreting an unattended tool setting as permission.

The local Codex configuration has `approval_policy = "never"` and this session has unrestricted filesystem access. Those settings are operational capabilities. They do not expand the owner's authorization.

The handoff does not infer a new permission question for ordinary reversible development that is already assigned. Significant product, contract, destructive-operation or publication decisions still need the owner's direction where it has not already been given.
