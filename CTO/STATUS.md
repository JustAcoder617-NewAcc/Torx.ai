# Torx.ai — CTO Status

Last updated: 2026-12-31 (run 3)
Working branch: `ai-cto`

## Snapshot

- `main` head at start of run: `40c182d` (merge of PR #11).
- `ai-cto` had already been merged into `main`; the branch was created/checked out from
  `origin/ai-cto` and fast-forwarded, so no previous work was lost.
- CI on `main` and on `ai-cto` was **already green** at the start of this run (all nine
  checks: pytest, Coverage, Ruff Lint, mypy, Dependency Audit, Bandit Security, Syntax
  Check, autofix.ci, CodeQL). The failing-checks description in the task brief matches
  the state before run 1; that recovery was delivered as PR #5. Nothing was disabled,
  weakened or removed.
- This run therefore worked on P1 (Torx-Code reliability) plus two P2 items that were
  already in the backlog.

## Verified results (run locally, real execution)

Environment: fresh `.venv` on Python 3.13.15 with
`pip install -r requirements.txt pytest pytest-cov mypy ruff bandit pip-audit`.

| Check | Command | Result |
|-------|---------|--------|
| pytest | `pytest -q` | Pass — 181 passed |
| Coverage | `pytest -q --cov=. --cov-report=term --cov-report=html --cov-fail-under=85` | Pass — 91.48% total, floor met |
| Ruff | `ruff check .` | Pass — All checks passed |
| mypy | `mypy --ignore-missing-imports Torx_Chat/torx_chat.py Torx_Coder` | Pass — 6 files, no issues |
| Bandit | `bandit -r Torx_Chat/torx_chat.py Torx_Coder --severity-level medium` | Pass — 0 issues |
| Syntax | `python -m compileall -q Torx_Chat/torx_chat.py Torx_Coder` | Pass |
| Dependency Audit | `pip-audit -r requirements.txt` | Pass — no known vulnerabilities |

Coverage of `Torx_Coder/core.py` moved from 92% to 94%. Total stays at 91% because the
new statements are fully covered while the untouched UI paths remain uncovered.

## What changed this run

1. **A single transient model failure killed a whole task.** `AgentCore.request_model()`
   raised on the first error, so a model still loading into memory, an Ollama restart or
   a `429` destroyed a multi-step task after several successful tool calls. Requests now
   retry up to `AGENT_MAX_RETRIES` times (default 2) with exponential backoff from
   `AGENT_RETRY_BACKOFF` (default 1.0s). Retried: connection errors, timeouts, HTTP
   408/429/500/502/503/504 and truncated/non-JSON bodies. Not retried: any other 4xx,
   including `404` for a missing model, and valid JSON payloads carrying a server error.
2. **The agent could burn every iteration repeating one tool call.** Small local models
   do this often. An identical call (same tool, same arguments, order-insensitive) is
   still executed twice; the third identical attempt is not executed and instead returns
   an error message asking for another strategy. After two ignored corrections the task
   stops with an explicit "loop detected" answer. The history always keeps a tool reply
   for every assistant tool call, so the next request stays valid.
3. **`.env.example`** added with every supported variable, and the README documents the
   two new variables and the loop protections.
4. **CI hardening (no threshold lowered):** the Coverage workflow now fails under 85%
   (`--cov-fail-under=85`), and `ruff==0.17.8` / `mypy==2.5.0` are pinned so lint and
   type results cannot change without a code change.
5. **14 new tests** cover retrying a transient failure, retryable HTTP status, permanent
   HTTP error (no retry), giving up after the last attempt, backoff growth (0.5s → 1.0s),
   truncated-body retry, chat surviving a transient failure, environment defaults and
   validation, argument-order-insensitive signatures, the loop guard, the correction
   message reaching the model, distinct calls all running, and a real repeat after
   progress.

## Behaviour changes to be aware of

- One test (`test_chat_compacts_history_when_it_exceeds_the_budget`) used a fake model
  that answered with the same `list_files()` call every iteration. It now varies the
  argument, because that test is about the context budget, not about repetition.
- `AGENT_MAX_RETRIES=0` disables retries (useful in tests and for debugging).

## Known issues / not addressed this run

- `Torx_Chat/torx_chat.py` still has untested UI paths (60% coverage).
- The Torx-Chat streaming request still fails on the first transient error; it has no
  retry logic.
- The agent context budget (`AGENT_MAX_CONTEXT_CHARS`, ~15k tokens at 4 chars/token) is
  larger than the `num_ctx` configured in `Torx_Configs/Torx_Configs` (2048) and
  `Torx_Configs/Torx_Coder_Configs` (4096). Ollama truncates the prompt silently, so the
  agent's own budget only protects against the smallest failures. Needs a `num_ctx`
  option and a budget derived from it.
- The agent loop has not been smoke-tested against a real Ollama server in this sandbox
  (no model available offline); it is covered by tests against a stubbed HTTP layer.

## Publication status

- Implemented locally: yes
- Committed locally: yes (`d70b829`, `f589a2b`, `1b258ea`, all prefixed `[AI CTO]`)
- Pushed to GitHub: yes — `refs/heads/ai-cto` at `1b258ea`, verified with `git ls-remote`
- Pull Request: https://github.com/JustAcoder617-NewAcc/Torx.ai/pull/12 (`ai-cto` → `main`)
- PR checks on the PR head: all green — test, coverage (91.48%, floor 85), ruff, mypy,
  audit, bandit, syntax-check, autofix, Analyze / CodeQL
- Merged into `main`: no — awaiting the owner's review
