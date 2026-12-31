# Torx.ai — CTO Plan

Last updated: 2026-12-31

## Mission

Turn Torx.ai into a reliable, modular AI ecosystem with a capable autonomous coding
agent (Torx-Code), while keeping CI green and preserving existing behavior.

## Priorities

- P0 — Broken CI, critical bugs, security.
- P1 — Torx-Code core reliability (planning, tool calling, error recovery, context).
- P2 — Architecture, performance, tests, coverage.
- P3 — New features and refinements.

## Run 1 (2026-12-30) — P0 focus, completed and merged

1. Recovered failing GitHub Actions (Dependency Audit, Coverage, mypy, Ruff, pytest).
2. Restored the agent's system-prompt / conversation-initialization regression.
3. Fixed UI event ordering so progress logs appear before the final answer.
4. Established CTO documentation.
5. Delivered as PR #5 (merged, merge commit `226ddfd`).

## Run 2 (2026-12-31) — P1 focus, this run

CI was already green at the start of the run (all nine checks passed on `main` and on
the open PRs), so the work moved to P1/P2: agent context management and a stale
launcher artifact.

1. Rebuilt the committed `TorxApp` ELF from `Run.c` so the distributed binary matches
   its source (it lost the child exit status and reported 0 for a failing child).
2. Added a context budget to Torx-Code (`AgentCore`): compaction of old tool results
   followed by removal of old turns, never the current one.
3. Added a context budget to Torx-Chat (`TorxChatApp`): the conversation no longer grows
   without limit and silently breaks the model window mid-conversation.
4. Made the temporary "nudge" instruction removal independent of message indexes, so
   history trimming cannot delete the wrong message.
5. Documented the new configuration variables and covered everything with tests.

## Next planned work

1. Raise coverage for the remaining UI/CLI paths of `Torx_Chat/torx_chat.py` (~60%).
2. Add a `.env.example` documenting every supported variable with safe defaults.
3. Split the large `TorxApp` class (`Torx_Coder/torx_coder.py`) into UI, file-explorer
   and session modules; the file is ~750 lines and mixes three responsibilities.
4. Pin `ruff`/`mypy` versions in CI for reproducible lint results.
5. Re-validate the agent loop against a real local Ollama model (manual smoke test).
6. Consider a coverage floor in the `Coverage` workflow now that the suite is stable.

## Constraints

- Work only on `ai-cto`; never push to `main`; deliver via Pull Request.
- Do not weaken security rules, disable workflows, remove tests, or lower thresholds.
- Never expose secrets; never perform irreversible operations.
