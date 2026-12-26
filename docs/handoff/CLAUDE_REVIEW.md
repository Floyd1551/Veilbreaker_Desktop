# Review of the supplied Claude revision

Reviewed 2026-12-20 against actual fetched Git objects. This is a handoff review, not an integration or product-fix task. The owner's statement that Claude made “regressive improvements” prompted inspection; it is not evidence that every proposed change regresses behavior.

## Revisions and verification

- Checked-out main: `f4f1c68a759d44b13da1c9fc0478a7cf79b739e7`.
- Owner-supplied candidate: `643b31315a3ca93514fd02b46e0559269cbe5b23`, `origin/claude/sleepy-maxwell-cb546k`.
- Candidate is eight commits beyond main, changes 20 files, and is **unmerged**. It changes no Android files, application version or persisted storage schema.
- Main's additional commit relative to the audit's starting `9ce54e1` only corrects README/coordination prose and a Windows canonical-path test assertion. Source behavior is unchanged. Main was fast-forwarded to that already remote-main commit during this audit.
- Full isolated candidate run: **831 tests across 135 modules passed**, no failures/skips, explicitly using the candidate's exported `src` and build runner. The active source was not replaced to run it.
- Remote Desktop workflow at the candidate completed successfully: [run 50734232356](https://github.com/Floyd1551/Veilbreaker_Desktop/actions/runs/50734232356). Main also has successful runs recorded in [VALIDATION_AND_BUILD](VALIDATION_AND_BUILD.md).

Reproduce the static comparison with `git diff f4f1c68..643b313`. Test logs are local ignored artifacts, summarized in the verification document. Neither a full test pass nor this limited review establishes universal correctness or physical hardware qualification.

## Commit-by-commit intent

| Commit | Proposed change | Review boundary |
| --- | --- | --- |
| `676eceb` | Full audit, coverage baseline and proposed plan in existing agent log | Historical/attributed findings; not a new owner directive. Coverage percentages are Claude's reported Linux run, not independently remeasured here. |
| `9e2ae19` | Scrollable survey-placement controls and production-style layout tests | Consistent with 720-pixel requirement; changes a shared spatial UI hotspot. Retain canvas usability and Windows scaling checks. |
| `605eb3e` | Heuristic-score wording and supporting/contradicting evidence in text/HTML | Consistent with evidence principles; JSON shape retained. It changes report language, so preserve fixtures/consumer expectations. |
| `94c988b` | Separate implemented modem adapters from physical qualification; hardware document | Useful distinction; two documentation qualifications below need reconciliation with existing records. |
| `1bd40e9` | Explicit collector/evidence failure outcomes and synthetic failure tests | Contains the reproduced AT note/data inconsistency below. Socket cleanup and evidence-copy notes are useful changes; do not infer total failure coverage. |
| `2dfa7a6` | Literal ampersand tab label, disabled primary styling and unclipped wordmark | Focused GUI repairs. Layout/accessibility qualification is still broader than string tests. |
| `f59f6f4` | Route workspace callers by name | Reduces scattered numeric callers. Still relies on a fixed named order matching constructed pages; not proof of arbitrary reorder safety or a complete navigation-registry architecture. |
| `643b313` | Repair two legacy Markdown encodings and update progress checklist | Preserve authored content and the separate local `SA34Ez` edit. The checklist still omits or understates some implemented workflows. |

## Reproduced inconsistency: AT timeout note versus accepted values

**Location:** candidate `src/veilbreaker/core.py`, `CellularModemCollector.collect()`, introduced message behavior in `1bd40e9`.

The serial command path adds a timeout note stating that fields from a command remain unknown when it receives no final result code. It nevertheless retains the partial response in the response map passed to the modem parser.

Targeted synthetic reproduction, using the candidate's own fake-serial fixture:

```text
AT+CSQ response:  \r\n+CSQ: 15,99\r\n
Final OK:         absent
Timeout:          0.05 s
Returned fields:  csq_rssi_code = 15, rssi = -83
Added note:       AT+CSQ: no final result code within 0.05s;
                  fields from this command remain unknown
```

The values and the note contradict each other. The new failure-path test uses a silent command rather than a parseable, non-final partial response, so the complete suite still passes.

**Historical distinction:** baseline already allowed a partial response to reach the parser. This review demonstrates inaccurate new messaging/incomplete timeout handling, rather than a newly introduced fabricated-RSSI regression. No product fix was made. The next collector owner should decide whether a bounded partial response remains usable with an accurate completeness warning or is excluded, and add a regression fixture that enforces that chosen rule. Preserve unknown/missing semantics and do not present a command-completeness failure as a measured hardware fault.

## Documentation discrepancies to resolve before relying on the candidate

1. Candidate [hardware-support.md](https://github.com/Floyd1551/Veilbreaker_Desktop/blob/643b31315a3ca93514fd02b46e0559269cbe5b23/docs/hardware-support.md) understates Android validation as discovery rather than a complete user-confirmed run. [The existing 0.35.0rc2 release record](../history/release-0.35.0rc2.md) explicitly records a completed diagnostic from the phone. Retain that dated evidence while leaving broad OEM/device/field qualification open.
2. A general “all acquisition is read-only/receive-only” description is too broad. Serial modem telemetry is read-only and SDR is receive-only; explicitly started ping/DNS/throughput tests generate network traffic. An external adapter is an executable under the current user, not intrinsically read-only.
3. Generic modem/JSON adapters mean an unlisted family is not automatically impossible to use. Distinguish driver availability, generic fallback, missing native depth and physically qualified equipment.
4. The candidate checklist still describes some observation/calculation, per-cell or batch-terrain capabilities as pending despite source implementation. See the [feature matrix reconciliation](../../FEATURE_MATRIX.md#historical-document-reconciliation). Do not erase implemented behavior based on that prose.
5. Claude's reported 81% overall / 58% core coverage and past Linux results are attributed to its log. They were not recreated as coverage measurements during this audit. The current source-test counts supersede the old initial log's inconsistent arithmetic.

## Coordination and acceptance

The later [candidate agent log](https://github.com/Floyd1551/Veilbreaker_Desktop/blob/643b31315a3ca93514fd02b46e0559269cbe5b23/docs/planning/AGENT_HANDOFF.md) records owner approval for the scrollable dialog, retaining historical `codex/*` branches, planning-document updates and the main fast-forward. The direct Claude conversation is unavailable here; these are attributed repository records. The log also lists broader work as a proposal and identifies high-conflict shared files.

Before integration, assign a single owner for the collector follow-up, reconcile those documentation claims, review the final diff and rerun relevant/full tests if the candidate changes. Do not redo the named-navigation, styling or report work independently on main in parallel. Root handoff documents are introduced by this separate documentation delivery and must be preserved when integrating the candidate. Product/schema changes and release publication are not part of this handoff assignment.
