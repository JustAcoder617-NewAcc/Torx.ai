# Torx.ai — CTO Decisions

## 2026-12-30 — CI recovery and agent-core restoration

### D1. Remove `hashlib` and `difflib` from `requirements.txt`

- Decision: delete both entries.
- Rationale: they are Python standard-library modules, not installable distributions.
  Keeping them makes `pip install -r requirements.txt` fail with
  `No matching distribution found for hashlib`, which cascaded into failures for
  pytest, mypy, Coverage and Dependency Audit.
- Alternative rejected: pin a shim package or add `--no-deps`. That would mask the
  real error and add supply-chain risk.

### D2. Fix code, not CI configuration

- Decision: repair Ruff/mypy/test failures in source rather than loosening rules.
- Rationale: the task requires preserving passing checks and quality gates. No workflow,
  threshold, test or security rule was weakened.

### D3. Restore the agent system prompt and initialization

- Decision: re-introduce `AgentCore.DEFAULT_SYSTEM_PROMPT`, initialize `messages` with
  a system message, make `reset()` keep that message, and load `AGENT_SYSTEM_PROMPT`
  in `TorxApp`.
- Rationale: commit `58e6f1e` removed these during a refactor, leaving the agent with
  no system prompt at all — a serious correctness/reliability regression for Torx-Code.
  The tests encode the intended behavior; the code had drifted.
- Compatibility: the toolset expansion (10 → 20 tools) is intentional (matches
  `tools.py` and `Torx_Coder_Configs`). We kept all 20 tools and updated the test's
  exact-match list accordingly rather than removing functionality.

### D4. Preserve UI event ordering with `call_from_thread`

- Decision: replace `post_message(AgentProgress(...))` with
  `call_from_thread(self.log_agent_event, event)` for cross-thread events.
- Rationale: queued messages could be drained after `on_input_submitted` resumed,
  logging the final answer before intermediate progress. Applying the log synchronously
  on the UI loop guarantees ordering. Removed the now-unused `AgentProgress` message and
  `Message` import.
- Guard: keep the UI-thread fast path and wrap the cross-thread call in `try/except
  RuntimeError` to tolerate shutdown races.

### D5. Model default and env fallback

- Decision: `AGENT_MODEL` first, then `LLM_MODEL`, then `qwen2.5-coder:3b`.
- Rationale: restores constructibility without a `.env` (used by tests and first-run
  users) and keeps backward compatibility with the older `LLM_MODEL` variable.
