# Local Codex environment and instruction discovery

Inspected 2026-12-20 for the engineering handoff. This is a safe configuration summary, not a portable dependency specification or a grant of authority. Secrets, authentication files, API key values, server environment variables and executable hook contents are excluded.

## Repository instructions

At audit start there was no root `AGENTS.md` or `CLAUDE.md`, no project `.codex`/`.claude` configuration, and no AGENTS.md found at the checked ancestor locations (`C:\`, `C:\Users`, the user home or `Development Projects`) or `~/.codex/AGENTS.md`. The checked user `.claude` location exposed a state directory, not a shared project instruction document. This is a statement about inspected locations, not proof that another machine or Claude environment has no instructions.

Existing source-of-truth material was README, dated release/verification records, approved `docs/superpowers/specs`, implementation plans and `docs/planning`. In particular, [AGENT_HANDOFF](../planning/AGENT_HANDOFF.md) predates this new root handoff and is retained. The owner's detailed [Desktop direction](../planning/FIELD_WORKSTATION_DIRECTION.md) and [preserved Mobile directive](../planning/MOBILE_MASTER_DIRECTIVE.md) remain product-intent records; old baseline/status headings are not current version claims.

This assignment adds [AGENTS.md](../../AGENTS.md) as the agent-neutral entry point and [CLAUDE.md](../../CLAUDE.md) as a short autoload pointer. It does not replace approved specifications or require Claude to adopt Codex's model/tool settings.

## Safe user-level Codex configuration

The following allowlisted fields were inspected from `C:\Users\floyd\.codex\config.toml`; the file itself is not copied into the repository.

| Setting | Observed value / meaning |
| --- | --- |
| Configured default model | `gpt-6.1-terra` |
| Configured reasoning effort | `ultra` |
| Approval policy | `never` |
| Web search | `live` |
| Windows sandbox setting | `elevated` |
| Desktop follow-up queue | `steer` |
| Desktop conversation detail | `STEPS_PROSE` |
| Ambient suggestions | Enabled |
| Project trust | This project's lowercase Windows path is listed as `trusted` |
| Configured MCP server identifiers | `node_repl`, `solidcraft` — command/env contents deliberately omitted |
| Hook event names | `state` — hook contents not inspected for this summary |

A configured default may differ from the current session's selected runtime model. The active session also reports unrestricted filesystem/network access, approval disabled and PowerShell. Those settings are operational capabilities, not permission to exceed the owner's task. The current task remains documentation-only.

Enabled plugin identifiers found in that configuration:

```text
codex-app-tools@openai-bundled
browser@openai-bundled
unified-computer-use@openai-bundled
visualize@openai-bundled
computer-use@openai-bundled
documents@openai-primary-runtime
pdf@openai-primary-runtime
spreadsheets@openai-primary-runtime
presentations@openai-primary-runtime
template-creator@openai-primary-runtime
design-plugin@codex-my-marketplace
media-plugin@codex-my-marketplace
web-design-plugin@codex-my-marketplace
infra-plugin@codex-my-marketplace
dev-tools-plugin@codex-my-marketplace
plan@openai-bundled
```

Runtime-discovered skills/connectors can differ from these static settings. They are development aids, not runtime application dependencies. Read an applicable skill before using it, preserve owner authorization and do not let generated guidance redefine the product. This handoff used verification-before-completion; repository unit/build commands remain authoritative for reproducibility.

## Reproducible environment versus machine conveniences

- Workspace: `C:\Users\floyd\Development Projects\Veibreaker-Desktop`; user timezone America/Chicago.
- Python environment is local `.venv`; the inspected environment is Python 3.13 with the pins in [pyproject.toml](../../pyproject.toml). Python >=3.11 is the declared supported source floor.
- Android tools were available in `~/.cache/veilbreaker-android-build` (JDK 17.0.16+8, Gradle 8.9, SDK 35/build-tools 35.0.0). This is a local convenience, not a checked-in toolchain.
- ADB is external. The owner previously supplied a Downloads/platform-tools path; its historical presence does not make it a portable or current default.
- Main user evidence, credentials, installer registrations and device data are not source/test fixtures. Use temporary `VEILBREAKER_DATA_DIR`/configuration for automated checks.
- `map-packs`, `offline-input`, `dist`, Android outputs and test logs are ignored local inputs/outputs. A clean clone needs dependency setup and separately staged authorized datasets.

Exact execution, isolation, build and installation commands are in [VALIDATION_AND_BUILD.md](VALIDATION_AND_BUILD.md). No authentication file, external account credential or key-store secret was read or reproduced for this handoff.
