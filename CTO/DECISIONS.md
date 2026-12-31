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

## 2026-12-31 — Context budgets and launcher artifact

### D6. Rebuild and commit `TorxApp` from `Run.c`

- Decision: rebuild the tracked launcher binary (`gcc -O2 -o TorxApp Run.c`) and turn the
  two `xfail` integration tests into real assertions, plus a new test that compares the
  committed binary against a fresh build of the source.
- Rationale: the committed ELF was built before the `Run.c` fixes, so it swallowed the
  child exit status (`256` truncated to 8 bits became success). `./TorxApp 1` reported
  success even when Torx-Chat failed. The tests encoded the correct behavior and were
  parked as expected failures; keeping them parked hides a real defect in the artifact
  users download.
- Compatibility: the rebuilt binary only requires `GLIBC_2.7` (the stale one required
  `GLIBC_2.34`), so it is more portable, not less.
- Consequence: `Run.c` and `TorxApp` must stay in sync. The new test fails if the binary
  is not recompiled after a source change.

### D7. Budget the Torx-Code history by characters, compacting before dropping

- Decision: add `AgentCore.apply_context_budget()` with `MAX_CONTEXT_CHARS` (default
  60000, override `AGENT_MAX_CONTEXT_CHARS`). Two stages: (1) replace old tool results
  with a short marker, keeping the last `KEEP_RECENT_TOOL_RESULTS` intact; (2) only if
  still over budget, delete the oldest user turns.
- Rationale: the agent loop appended every assistant message, every tool call and every
  tool result forever. Long tasks overflowed the model window and failed at the HTTP
  layer with an opaque Ollama error. Compaction first preserves the conversation
  structure (an assistant tool call always keeps a tool message), which is what Ollama
  templates expect; deleting messages first could orphan tool results.
- Never drop the current turn: the in-flight tool results are what the model needs.
- Alternatives rejected: (a) sliding window only — destroys tool/result pairing;
  (b) truncate the whole prompt at request time — loses the system prompt ordering and is
  invisible to the agent.

### D8. Locate the temporary nudge message by identity, not by index

- Decision: keep a reference to the nudge message and delete it with
  `_discard_message()` instead of storing `len(self.messages) - 1`.
- Rationale: `apply_context_budget()` can delete messages from the front of the history,
  which shifts every index. The old index-based deletion would then remove an unrelated
  message (or raise `IndexError`) on the following iteration. The regression test
  `test_nudge_instruction_is_removed_even_after_context_trimming` fails with the old
  index-based code.

### D9. Same budget for Torx-Chat, with a different strategy

- Decision: `TorxChatApp.trim_history()` drops the oldest exchanges when the conversation
  exceeds `CHAT_MAX_CONTEXT_CHARS` (default 24000), always keeping the current question
  and never leaving a reply without its question.
- Rationale: the chatbot had no limit at all; long conversations would eventually fail
  with an HTTP error instead of degrading gracefully. The chat has no tool messages, so
  simple turn removal is enough — no compaction stage is needed.
- The system prompt is counted in the budget because it is re-sent on every request.
