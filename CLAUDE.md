# Veilbreaker shared development context

Read [AGENTS.md](AGENTS.md) first. It is the shared instruction entry point for Claude Code and Codex.

Then read [HANDOFF.md](HANDOFF.md), [PROJECT_STATE.md](PROJECT_STATE.md), [FEATURE_MATRIX.md](FEATURE_MATRIX.md) and [PERMISSIONS.md](PERMISSIONS.md). Detailed architecture, build/test results, the decision register and the 2026-12-20 review of Claude commit `643b313` are linked from the handoff.

Preserve [the existing coordination log](docs/planning/AGENT_HANDOFF.md). Check current refs and file ownership before editing. Both agents implement the same owner-defined product and architecture.

Claude works on branch `claude/sleepy-maxwell-cb546k` toward 1.0.0; the [1.0 review](docs/qualification/1.0-review-2026-12-25.md) and the newest log entries say what is done and what is next. Record each piece of work at the top of the coordination log.
