# Torx.ai — CTO Status

Last updated: 2026-12-31 (run 5)
Working branch: `ai-cto`

## Snapshot

- `ai-cto` was already checked out and carried run 4's merge commit; `origin/main`
  had advanced to `f87cdc0` (PR #21). `origin/main` was merged into `ai-cto`
  (`ddbe5e3`) resolving conflicts in `.github/workflows/gitleaks.yml`,
  `CTO/BACKLOG.md` and `README.md`. No previous work was lost and the branch was
  not recreated.
- The task brief listed the whole gate set as failing (Ruff, Bandit, Semgrep,
  Markdown/docs, dead-code/vulture, mutation testing, yamllint, actionlint,
  build/packaging, coverage, mypy). The live CI state on `main` was narrower:
  the last failing run was **Semgrep Security Analysis** (run 53024510297,
  `github-actions-mutable-action-tag` on the gitleaks action, which was still on a
  mutable tag). Merging `main` into `ai-cto` exposed two further real defects that
  would have broken the next run:

  | Gate | Real cause found by reproducing it locally |
  | ---- | ------------------------------------------ |
  | Semgrep Security Analysis | `gitleaks/gitleaks-action` still referenced by tag, not SHA |
  | Mutation Testing | `tests/conftest.py` inserted `Torx_Coder/` itself into `sys.path`, so inside `mutants/` the modules were imported as `core`/`workspace` and `import Torx_Coder...` failed |
  | Dead Code Detection (vulture) | unused `exc_info` parameter in `tests/test_ollama_contract.py` |
  | Documentation Quality Check | `README.md` merged from `main` had lines over 120 columns and fenced blocks without surrounding blank lines |

A second round was needed after the first push: `actionlint` and
`actions-workflow-validation` were still red, because CI runs actionlint **with
shellcheck** and every step that appended to `GITHUB_STEP_SUMMARY` line by line raised
`SC2129`. The plain `actionlint` binary in this sandbox has no shellcheck, which is why
the gate looked green locally. Ten workflows now group their echoes into a single
redirect, and shellcheck 0.10 was installed here so the same check can be reproduced.
A third pass merged PR #22 and PR #23 from `main`; PR #22 reintroduced two README
paragraphs above the limit, which were rewrapped. CI on the final head is 23 of 23
green.

## Verified results (run locally, real execution)

Environment: `/workspace/venv` on Python 3.13, `mutmut 3.10.0`, `semgrep 1.190.0`,
`actionlint 1.7.7`, `shellcheck 0.10.0` (added this run so actionlint runs the same
checks as CI).

| Check | Command | Result |
| ----- | ------- | ------ |
| pytest | `pytest -q` | Pass — 246 passed (after merging PR #22) |
| Coverage | `pytest -q --cov=. --cov-fail-under=85` | Pass — 92.77% total (floor 85) |
| Ruff | `ruff check .` | Pass — All checks passed |
| mypy | `mypy --ignore-missing-imports Torx_Chat/torx_chat.py Torx_Coder` | Pass — 6 files, no issues |
| Bandit | `bandit -r Torx_Chat/torx_chat.py Torx_Coder --severity-level medium` | Pass — 0 issues |
| Vulture | `vulture Torx_Chat Torx_Coder tests --min-confidence 90` | Pass — exit 0 |
| markdownlint | `npx markdownlint-cli2 "**/*.md"` | Pass — 0 issues |
| pymarkdown | `pymarkdown -c .pymarkdown.json scan --recurse "**/*.md"` | Pass — exit 0 |
| Docs links | link check from `documentation-check.yml` | Pass — all local links valid |
| yamllint | yamllint over `.github/workflows/` with the workflow config | Pass — exit 0 |
| actionlint | `actionlint` with shellcheck on `PATH` | Pass — exit 0 (fails without the grouped echoes) |
| Semgrep | `semgrep scan --config p/python --config p/security-audit --config p/owasp-top-ten --error` | Pass — 0 findings in 244 rules / 51 files |
| mutmut | `mutmut run` | Ran to completion — 2097 mutants, 1007 killed, 1075 not killed, 11 timeout, 4 survived |
| Build | `python -m build --outdir dist` | Pass — sdist + wheel |
| Twine | `twine check dist/*` | Pass — both artifacts PASSED |
| pip-audit | `pip-audit -r requirements.txt` | Pass — no known vulnerabilities |

## What changed this run

1. **CI recovery (P0).** gitleaks action pinned to
   `gitleaks/gitleaks-action@e0c47f4f8be36e29cdc102c57e68cb5cbf0e8d1e # v3.0.0`, which
   clears the `github-actions-mutable-action-tag` finding without disabling the rule.
2. **Mutation Testing root cause.** `tests/conftest.py` no longer appends `Torx_Coder/`
   to `sys.path`; the tests import the package by name (`Torx_Coder.core`,
   `Torx_Coder.workspace`, ...). mutmut copies the sources into `mutants/`, where the
   old flat imports resolved to the unmutated originals or failed outright, so the run
   never completed. `mutants/` and `.mutmut-cache` were added to `.gitignore`.
3. **Vulture.** The unused `exc_info` parameter of
   `tests/test_ollama_contract.py::__exit__` became `*_exc_info`.
4. **Documentation.** The `README.md` lines merged from `main` that exceeded 120
   columns were rewrapped and the fenced blocks got the blank lines both linters
   require; no wording changed.
5. **Torx-Code: explicit model window (P1).** `AgentCore` now sends `num_ctx` in every
   `/api/chat` request (`AGENT_NUM_CTX`, default 4096 — the value of
   `Torx_Configs/Torx_Coder_Configs`). Previously the agent sent no window at all, so
   Ollama used the model default (up to 32768) or silently truncated the prompt, and
   the agent's own context budget (60000 characters, ~15k tokens) could never be
   honoured. The default budget is now derived from the window
   (`num_ctx × 3 chars/token × 75%` = 9216); an explicit `AGENT_MAX_CONTEXT_CHARS`
   still wins.
6. **Torx-Code: self-correction on failed edits (P1).** A failed `edit_file` now
   returns the closest matching lines with their line number
   (`Workspace._closest_snippet_hint`) instead of only "Trecho não encontrado". The
   hint is bounded (200k-character scan, 4k-character pattern, 400-character snippet)
   so a large file cannot turn an error path into a slow one.
7. **Torx-Code: bilingual action-prompt detection (P1).** The guard that detects "the
   model announced an action instead of calling the tool" only knew Portuguese
   phrases. Models answer in the user's language, so English promises
   ("I will create...", "Let me update...") now trigger the same nudge.
8. **Tests.** 5 new tests for the context window (defaults, env scaling, explicit
   override, invalid values, request payload), 3 for the edit hint and 1 for the
   English action-promise detection.
9. **Workflow linter (P0, second round).** The ten `GITHUB_STEP_SUMMARY` steps that
   tripped `SC2129` now write through a single grouped redirect. No rule was disabled.
10. **README lint regression.** PR #22 reintroduced two single-line paragraphs above the
    120-column limit; both were rewrapped word for word.
11. **`AGENTS.md`.** The gate commands and the traps that cost time in this run
    (`mutants/` breaking `pytest` collection, package-qualified imports, shellcheck in
    CI, SHA pins, the Markdown limit, the `TorxApp` rebuild rule).

## Deliberate non-changes

- No workflow was disabled, no test removed, no severity or confidence lowered, and the
  85% coverage floor is untouched.
- `AGENT_NUM_CTX` defaults to 4096 rather than a larger window on purpose: the project
  targets machines with 8 GB of RAM, and raising `num_ctx` multiplies the KV cache.
  Users with more memory raise it through the environment.
- `Torx_Chat` still sends no `num_ctx`; its request path is a separate streaming client
  and changing it is a separate, testable step (see backlog).

## Known limitations / remaining issues

- Mutation score is 48% (1007 killed of 2097) with the current focused selection
  (`tests/test_agent_core.py`). The workflow reports the score but does not gate on it;
  widening the selection is the prerequisite.
- `mutmut run` leaves a `mutants/` tree whose copied tests share basenames with
  `tests/`, so a later `pytest` run aborts with "import file mismatch" until it is
  deleted. Documented in `AGENTS.md`; not fixed in configuration because mutmut needs
  those paths to stay collectable inside `mutants/`.
- `Torx_Chat/torx_chat.py` UI paths remain around 60% coverage.
- No real Ollama smoke test in this sandbox: the model integration is covered by a stub
  server that speaks the same NDJSON protocol, not by a live model.
- `AGENT_NUM_CTX` and the Modelfile `num_ctx` must be kept in sync by hand.

## Publication status

- Implemented locally: yes
- Committed locally: yes
- Pushed to GitHub: yes
- Pull Requests: #23 (merged) and #27 (`ai-cto` → `main`) for the second round
- CI on #27 head `60a7f4d`: 23 of 23 checks pass
- Merged into `main`: #23 yes; #27 awaiting the owner's review
