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

## Next planned work

1. Keep the pinned action SHAs current: dependabot now proposes updates with a 7-day
   cooldown, but the tag comment next to each SHA has to be updated with the SHA.
2. Raise coverage for the remaining UI/CLI paths of `Torx_Chat/torx_chat.py` (~60%).
3. Split the large `TorxApp` class (`Torx_Coder/torx_coder.py`) into UI, file-explorer
   and session modules; the file is ~755 lines and mixes three responsibilities.
4. Align the agent context budget with the Ollama `num_ctx` of the model: the default
   budget (~15k tokens) is larger than the `num_ctx` in `Torx_Configs/*`, so Ollama
   silently truncates the prompt before the agent's own budget kicks in.
5. Re-validate the agent loop against a real local Ollama model (manual smoke test).
6. Consider retries for the Torx-Chat streaming request, which today fails on the first
   transient error.
7. Widen the mutation-testing selection beyond `tests/test_agent_core.py` once the run
   fits comfortably inside the job budget.

## Constraints

- Work only on `ai-cto`; never push to `main`; deliver via Pull Request.
- Do not weaken security rules, disable workflows, remove tests, or lower thresholds.
- Never expose secrets; never perform irreversible operations.
