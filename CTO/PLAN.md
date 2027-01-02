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

## Run 4 (2026-12-31) — P0 focus, this run

The task brief listed pytest, Ruff, mypy, Coverage and Dependency Audit as failing. The
live CI state on `main` was different: those five were already green (recovered in run 1,
PR #5). The workflows actually failing were **Build & Package Validation**, **Dead Code
Detection (vulture)**, **Documentation Quality Check (markdownlint)**, **GitHub Actions
Workflow Linter**, **Mutation Testing (mutmut)** and **Semgrep Security Analysis**. Each
one was reproduced locally from its real job log before any change. No workflow was
disabled, no test removed and no threshold lowered.

1. Build & Package Validation: `python -m build` aborted with "does not appear to be a
   Python project: no pyproject.toml or setup.py". Added `pyproject.toml` (setuptools,
   version read from `VERSION`, no license declared because `license.md` states the
   license is unpublished) and `Torx_Chat/__init__.py`, which the package layout
   required. `python -m build` and `twine check` now pass for both artifacts.
2. Dead Code Detection: vulture was pointed at `Torx_Configs` (two Modelfiles, not
   Python) and at `TorxApp` (a committed ELF binary), so the scan aborted before
   analysing anything. It now scans `Torx_Chat`, `Torx_Coder` and `tests` with the same
   `--min-confidence 90`.
3. Mutation Testing: `mutmut run --paths-to-mutate=Torx_Coder/core.py` aborted because
   mutmut 3 moved that option to `setup.cfg`. Added a `[mutmut]` section
   (`source_paths=Torx_Coder/`, `also_copy=Torx_Chat/`, test selection) and the workflow
   calls plain `mutmut run`. Verified with a full local run of 1884 mutants.
4. Documentation Quality Check: the job installed `markdownlint-cli2` with pip, but that
   package only exists on npm, so the install failed before any linting ran. The install
   was corrected, `.markdownlint-cli2.yaml` and `.pymarkdown.json` were added with the
   same 120-column limit and identical code/table/heading exemptions, and the real
   documentation defects were fixed in the documents themselves: multiple H1s in
   `SECURITY.md`, `license.md` and `README.md`, heading-level jumps, list/fence/quote
   spacing and emphasis used as a heading. About 200 over-long prose lines were
   rewrapped without changing a single word.
5. GitHub Actions Workflow Linter: yamllint rejected the `on:` keys (YAML 1.1 reads them
   as `true`) and eleven workflow files began with a blank line; actionlint rejected the
   deprecated `fail_on_error` input of `reviewdog/action-actionlint`. The config, the
   inputs and the leading blank lines were fixed, and the `github-check` reporter got the
   `checks: write` permission it requires.
6. Semgrep Security Analysis: 43 `github-actions-mutable-action-tag` findings, one
   missing dependabot `cooldown`, and one `insecure-use-scanf-fn` finding in `Run.c`.
   Every `uses:` reference is now pinned to a commit SHA (tag kept as a comment),
   dependabot waits 7 days before proposing a brand-new release, and `Run.c` reads the
   menu with `fgets` plus newline trimming instead of a bounded `scanf`. `TorxApp` was
   rebuilt so the committed binary still matches its source.

## Run 5 (2026-12-31) — P0 focus, this run

The brief listed every gate as failing. The live CI state was narrower: the only
failing workflow on `main` was **Semgrep Security Analysis** (run 53024510297), and
merging `main` into `ai-cto` brought in two defects that would have failed the next
run. Every gate was reproduced locally before any change; none was disabled and no
threshold was lowered.

1. Semgrep: the gitleaks action was still referenced by tag. Pinned to
   `gitleaks/gitleaks-action@e0c47f4f…` (`v3.0.0`) like every other `uses:`.
2. Mutation Testing: the tests reached the sources through a `sys.path` entry pointing
   at `Torx_Coder/` itself, so inside mutmut's `mutants/` tree the modules were imported
   flat (`core`, `workspace`) and `import Torx_Coder...` failed. The tests now import
   the package by name, which is what mutmut needs. `mutants/` and `.mutmut-cache` were
   ignored.
3. Vulture: unused `exc_info` parameter in `tests/test_ollama_contract.py`.
4. Documentation: the `README.md` merged from `main` had lines over 120 columns and
   fenced blocks without blank lines; both were fixed without changing wording.
5. Torx-Code P1 — explicit model window: `AgentCore` sends `num_ctx`
   (`AGENT_NUM_CTX`, default 4096) in every request and derives the default context
   budget from it (9216 characters), closing backlog item "align the context budget
   with the Ollama `num_ctx`". Before this, the agent sent no window, Ollama used the
   model default or truncated silently, and the 60000-character budget was fiction.
6. Torx-Code P1 — error recovery: a failed `edit_file` now returns the closest matching
   lines with their line number, so the model can correct a mis-copied `old_string`
   instead of repeating it. Bounded in scan size, pattern size and snippet length.
7. Torx-Code P1 — bilingual nudge: the "you announced an action instead of calling the
   tool" guard now also matches English promises, since the model replies in the user's
   language.

## Run 6 (2026-01-01) — P0/P1 focus, this run

The brief again listed Dependency Audit, Coverage, mypy, Ruff and pytest (plus
`dependabot.yml`) as failing. Live state: on `main` those five are green; the only two red
checks on `main` head `232f9b9` are **GitHub Actions Workflow Linter** (shellcheck
`SC2129` in ten summary steps) and **Documentation Quality Check** (two `README.md` lines
over 120 columns). Both are already fixed on `ai-cto` (commits `1378408` and `60a7f4d`,
PR #27, 23/23 green), and the dependabot PRs #24-#26 plus #28/#29 inherit the same two
`main` defects, which is why they look red for reasons unrelated to their own diffs.

1. Merged `origin/main` (PR #22/#30/#31) into `ai-cto` again and re-verified every gate on
   the merged tree, so PR #27 keeps fixing the two failing checks on `main`.
2. Torx-Chat P1 — explicit model window: `CHAT_NUM_CTX` (default 2048, the
   `Torx_Configs` Modelfile value) is now sent as `num_ctx` on every request and the
   default conversation budget is derived from it (4608 characters). The old fixed
   24000-character budget was about four times the shipped 2048-token window, so the
   server trimmed the prompt without the chat knowing. Backlog item closed.
3. Torx-Code P1 — failed tasks no longer poison the history: `AgentCore.chat()` removes
   the whole turn (request, partial assistant message and tool results) when the request
   fails. Before, an orphan user message stayed in the history, so the next task was sent
   with an unanswered request attached and the dead turn burned context budget.
4. Tests: 5 for the chat window/budget plus 4 regression tests for the rollback, and a
   new guard that keeps every `num_ctx` default, its Modelfile and `.env.example` in sync
   (this was listed as a manual sync limitation in run 5). 246 → 258 tests, coverage
   92.77% → 93.00%.

## Run 7 (2027-01-02) — P0 focus, this run

`main` head `4c9634f` ("FUDGING GRANDE UPDATE") broke five checks with a single commit:
it translated every user-visible string of `Torx_Coder/tools.py` to English and added a
`web_search` tool, without updating the suite or passing Ruff. `mypy` and
`Dependency Audit` were green — the brief was wrong about those two.

1. P0 — CI recovery: the 22 tests that still asserted Portuguese were updated to the
   English contract the tools now speak; five of them were made language-neutral so they
   test the error, not the prose. pytest, Coverage, the Python 3.11/3.12/3.13 matrix and
   Mutation Testing all follow from the same fix.
2. P0 — real regression: `AgentCore._is_error_result()` only knew the `erro:` prefix, so
   after the translation every failed tool call was reported as a success to the UI.
   `_ERROR_RESULT_PREFIXES` now covers both languages, with tests in both directions.
3. P0 — Ruff: import order fixed and the two blind `except Exception` documented as
   `# noqa: BLE001` at the tool boundary (the convention `core.py` already used); the
   catch-all now names the exception type.
4. P1 — `web_search` hardened: the hardcoded `1.1.1.1:443` reachability probe is gone,
   `ddgs` is imported lazily, `max_results` rejects booleans, results are normalized and
   the description is clipped to 300 characters so a search cannot eat the context budget.
5. P1 — `ddgs` added to `pyproject.toml` (it was only in `requirements.txt`), so an
   installed package can actually use the tool.
6. P1 — 21 tests for `web_search` through a fake `ddgs` module in `sys.modules`; the whole
   suite was also run with external network blocked to prove it needs no internet.
7. P2 — contract tests: a declared tool must be documented in the README and in the
   Modelfile `SYSTEM`, and every tool error must match the agent's error prefix.
8. Docs: README (tool + network note), `AGENTS.md` (two-language contract, lazy import,
   `sys.modules` fixture), CTO status/backlog/decisions. 258 → 311 tests, coverage
   93.00% → 93.93%.

## Next planned work

1. Keep the pinned action SHAs current: dependabot now proposes updates with a 7-day
   cooldown, but the tag comment next to each SHA has to be updated with the SHA.
2. Raise coverage for the remaining UI/CLI paths of `Torx_Chat/torx_chat.py` (~67%).
3. Split the large `TorxApp` class (`Torx_Coder/torx_coder.py`) into UI, file-explorer
   and session modules; the file is ~958 lines and mixes three responsibilities.
4. (done in run 5) Align the agent context budget with the Ollama `num_ctx`: the agent
   now sends `num_ctx` and derives the budget from it. The variable is `OLLAMA_NUM_CTX`
   and has no default in code since the `.env` config consolidation (`3fea369`).
5. Re-validate the agent loop against a real local Ollama model (manual smoke test).
6. (done in run 6) Send the window to the Torx-Chat streaming client: `CHAT_NUM_CTX`
   feeds `num_ctx` and the history budget is derived from it; retries for that request
   already landed (`CHAT_MAX_RETRIES`, `CHAT_RETRY_BACKOFF`).
7. (done in `3fea369`) The agent now sends `OLLAMA_NUM_PREDICT` as `num_predict` on every
   request, so a runaway generation cannot consume the whole window.
8. Widen the mutation-testing selection beyond `tests/test_agent_core.py` once the run
   fits comfortably inside the job budget, and only then gate on the mutation score.
9. Unify the language of the tool output (`tools.py` answers in English,
   `workspace.py` in Portuguese) in a dedicated change, with the matching assertion
   rewrite.
10. Re-check the stale backlog entries: `AGENT_MAX_TOKENS` (`OLLAMA_NUM_PREDICT`) and the
   chat `num_ctx` are already implemented, and the `TorxApp` split already happened.

## Constraints

- Work only on `ai-cto`; never push to `main`; deliver via Pull Request.
- Do not weaken security rules, disable workflows, remove tests, or lower thresholds.
- Never expose secrets; never perform irreversible operations.
