# Torx.ai — CTO Plan

Last updated: 2026-12-30

## Mission

Turn Torx.ai into a reliable, modular AI ecosystem with a capable autonomous coding
agent (Torx-Code), while keeping CI green and preserving existing behavior.

## Priorities

- P0 — Broken CI, critical bugs, security.
- P1 — Torx-Code core reliability (planning, tool calling, error recovery, context).
- P2 — Architecture, performance, tests, coverage.
- P3 — New features and refinements.

## This run (P0 focus)

1. Recover failing GitHub Actions: Dependency Audit, Coverage, mypy, Ruff, pytest.
2. Restore the agent's system-prompt / conversation-initialization regression.
3. Fix UI event ordering so progress logs appear before the final answer.
4. Establish CTO documentation.

## Next planned work

1. Re-validate the agent loop end-to-end against a local Ollama model (manual/integration).
2. Harden `rebase.sh` (see BACKLOG) or replace it with a documented sync procedure.
3. Raise test coverage for `Torx_Coder/tools.py` and `Torx_Coder/torx_coder.py`
   (currently ~50%).
4. Add a `.env.example` documenting required variables (AGENT_MODEL, OLLAMA_BASE_URL,
   TEMPERATURE, MAX_ITERATIONS, AGENT_SYSTEM_PROMPT, LLM_PROVIDER).
5. Evaluate extracting the large `TorxApp` class (file/editor methods) into a dedicated
   module to improve maintainability.

## Constraints

- Work only on `ai-cto`; never push to `main`; deliver via Pull Request.
- Do not weaken security rules, disable workflows, remove tests, or lower thresholds.
- Never expose secrets; never perform irreversible operations.
