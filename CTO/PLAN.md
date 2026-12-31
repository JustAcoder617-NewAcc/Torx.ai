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

## Run 3 (2026-12-31) — P1 focus, this run

CI was already green when the run started (all nine checks on `main` and on the PR
head), so the run continued on Torx-Code reliability instead of redoing the P0 work.

1. Bounded retries with exponential backoff for every model request of the agent
   (`AGENT_MAX_RETRIES`, `AGENT_RETRY_BACKOFF`): transient connection errors, timeouts,
   HTTP 408/429/500/502/503/504 and truncated bodies no longer abort a multi-step task.
2. Loop protection for repeated tool calls: an identical call is executed at most twice,
   the third attempt returns a correction to the model, and the task stops with a clear
   message if the model keeps insisting instead of burning every iteration.
3. Added `.env.example` with every supported variable and updated the README.
4. Enforced a coverage floor (85%) in the Coverage workflow and pinned `ruff`/`mypy` in
   CI so lint and type results do not drift between runs.
5. Added 14 tests covering retries, backoff growth, permanent-error behaviour, the loop
   guard and the new configuration validation.

## Next planned work

1. Raise coverage for the remaining UI/CLI paths of `Torx_Chat/torx_chat.py` (~60%).
2. Split the large `TorxApp` class (`Torx_Coder/torx_coder.py`) into UI, file-explorer
   and session modules; the file is ~755 lines and mixes three responsibilities.
3. Align the agent context budget with the Ollama `num_ctx` of the model: the default
   budget (~15k tokens) is larger than the `num_ctx` in `Torx_Configs/*`, so Ollama
   silently truncates the prompt before the agent's own budget kicks in.
4. Re-validate the agent loop against a real local Ollama model (manual smoke test).
5. Consider retries for the Torx-Chat streaming request, which today fails on the first
   transient error.

## Constraints

- Work only on `ai-cto`; never push to `main`; deliver via Pull Request.
- Do not weaken security rules, disable workflows, remove tests, or lower thresholds.
- Never expose secrets; never perform irreversible operations.
