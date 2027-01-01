# Torx.ai — Release Status

Last updated: 2027-01-01
Maintained by: AI Releaser (`[ai-releaser]`)

## Current state

| Field | Value |
| --- | --- |
| Latest published version | `1.0.0` |
| Version being prepared | `1.1.0` (`MINOR`) |
| Latest Git tag | `v1.0.0` (annotated, points to commit `41cf8f2`) |
| Latest GitHub Release | <https://github.com/JustAcoder617-NewAcc/Torx.ai/releases/tag/v1.0.0> |
| Latest release asset | `Torx.ai-v1.0.0.zip` — 93.114 bytes |
| Declared version file | `VERSION` (`1.1.0` after this preparation) |
| `main` at preparation start | `ff86514` — merge of pull request #22 |
| Next version after `1.1.0` | `1.1.1` for fixes, `1.2.0` for new features |

A release is only reported as published here after the tag, the GitHub Release and a
real download of the ZIP asset have been verified.

## Publication checklist — v1.1.0

| Step | State |
| --- | --- |
| Version calculated | done — `1.1.0`, increment `MINOR` over `1.0.0` |
| `main` inspected | done — `ff86514`, 47 commits since `v1.0.0`, no tag or release for `1.1.0` |
| Local validation | done — 246 tests, 92,77% coverage, Ruff, mypy, Bandit, syntax, `pip-audit` and the launcher build |
| Release metadata written | done — `VERSION`, `RELEASES/` |
| Release metadata merged into `main` | pending — `ai-releaser/v1.1.0` branch and pull request |
| Tag created locally | pending |
| Tag pushed to GitHub | pending |
| ZIP generated from the tag | pending |
| ZIP validated | pending |
| ZIP uploaded to the GitHub Release | pending |
| GitHub Release published | pending |
| Release URL, tag, notes and download verified | pending |
| Release documentation updated | in progress — this file records preparation only |

## Publication log

- 2027-01-01 — Repository inspected: `main` at `ff86514`, one tag (`v1.0.0`) and one
  published release, six open pull requests (#24 to #29), 47 commits since `v1.0.0`.
- 2027-01-01 — Increment decided: `MINOR` (`1.0.0` → `1.1.0`), because the interval adds
  backward-compatible functionality: Torx-Code streaming responses, live reasoning
  display, Torx-Chat retry policy, `AGENT_NUM_CTX`, packaging metadata and ten new CI
  workflows.
- 2027-01-01 — Local validation passed in a clean Python 3.13.15 virtualenv created from
  `requirements.txt`: 246 tests passed, coverage 92,77% (floor 85%), Ruff clean, mypy
  clean, Bandit 0 findings at medium or above, syntax check clean, `pip-audit` reported no
  known vulnerabilities, and a clean `gcc -O2 -Wall -Wextra` build of `Run.c` produced a
  binary identical to the committed `TorxApp`.
- 2027-01-01 — Release metadata prepared on branch `ai-releaser/v1.1.0`: `VERSION` set to
  `1.1.0`, `CHANGELOG.md`, `HISTORY.md`, `STATUS.md` and `PLAN.md` updated.

## Blockers and known problems

- **Three style gates are red on `main`**, none of them functional:
  - `actionlint` and `actions-workflow-validation` fail with shellcheck `SC2129` in the ten
    workflows that append to `GITHUB_STEP_SUMMARY` line by line.
  - `documentation-quality` fails with `MD013` on two `README.md` paragraphs above 120
    columns, a regression introduced by pull request #22.

  Both are fixed in pull request #27, which is still a draft and therefore was not merged.
  The AI Releaser does not mark other agents' pull requests ready nor modify their files.
  Every functional gate — `test`, `coverage`, `ruff`, `mypy`, `bandit`, `semgrep`,
  `gitleaks`, `codeql`, `mutation-testing`, `dead-code-analysis`, `architecture`,
  `license-compliance`, `audit`, `syntax-check`, `build-and-package` and Python
  3.11/3.12/3.13 — passed on `ff86514`.
- Five other pull requests (#24, #25, #26 dependabot bumps; #28 `ai-bughunter`; #29
  `ai-revisor`) remain open and are **not** part of `v1.1.0`.
- `Torx_Chat/torx_chat.py` is at 67% coverage; the untested paths are Textual UI
  composition, mount, workers and some error branches of `ask_model`.
- The agent loop is covered against a stubbed HTTP layer and has not been smoke-tested
  against a real Ollama server in the CI sandbox.
- Only the `ollama` provider is supported; any other value of `LLM_PROVIDER` terminates
  the application with an error.
- The project has no finalized open-source license; `license.md` states the current terms
  of use.
- `git archive` stores the executable bit for `TorxApp`, `rebase.sh` and the two entry
  scripts; extractors that discard Unix mode bits (for example Python's
  `ZipFile.extractall`) leave them non-executable. Use `unzip` or the GitHub source
  archive if the launcher must run straight from the extracted tree.
