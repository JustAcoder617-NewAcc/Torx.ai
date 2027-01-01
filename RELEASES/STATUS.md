# Torx.ai — Release Status

Last updated: 2027-01-01
Maintained by: AI Releaser (`[ai-releaser]`)

## Current state

| Field | Value |
| --- | --- |
| Latest published version | `1.1.0` |
| Latest Git tag | `v1.1.0` (annotated, tag object `e657a6f`, points to commit `07aedb6`) |
| Latest GitHub Release | <https://github.com/JustAcoder617-NewAcc/Torx.ai/releases/tag/v1.1.0> |
| Release asset | `Torx.ai-v1.1.0.zip` — 136.533 bytes (asset id `981974984`, state `uploaded`) |
| SHA-256 of the asset | `7aa4b7c639f976231aab13bf174ee6cb1c158af93d6e32027ee73849379c62e9` |
| Declared version file | `VERSION` (`1.1.0`) |
| Previous release | `v1.0.0` — 2026-12-31, commit `41cf8f2` |
| Next version to prepare after this one | `1.1.1` for fixes, `1.2.0` for new features |

A release is only reported as published here after the tag, the GitHub Release and a
real download of the ZIP asset have been verified.

## Publication checklist — v1.1.0

| Step | State |
| --- | --- |
| Version calculated | done — `1.1.0`, increment `MINOR` over `1.0.0` |
| `main` validated | done — 246 tests, 92,77% coverage, all functional CI gates green |
| Release metadata written | done — `VERSION`, `RELEASES/` |
| Release metadata merged into `main` | done — pull request #30, squash commit `07aedb6` |
| Tag created locally | done — annotated tag `v1.1.0` |
| Tag pushed to GitHub | done — tag object `e657a6f`, commit `07aedb6` |
| ZIP generated from the tag | done — `git archive` from `v1.1.0` |
| ZIP validated | done — 60 files identical to the tag tree, no secrets |
| ZIP uploaded to the GitHub Release | done — asset id `981974984`, state `uploaded` |
| GitHub Release published | done — published 2027-01-01T05:14:01Z, not a draft |
| Release URL, tag, notes and download verified | done — downloaded asset reproduces the SHA-256 above |
| Release documentation updated | done — this file |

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
  known vulnerabilities, `python -m build --wheel` produced `torx_ai-1.1.0`, and a clean
  `gcc -O2 -Wall -Wextra` build of `Run.c` produced a binary identical to the committed
  `TorxApp`.
- 2027-01-01 — Release metadata merged into `main` as `07aedb6` (pull request #30). 20 of
  the 23 CI checks on the pull request head passed; the three that failed are the
  pre-existing style gates listed under blockers, and this pull request introduced no new
  markdown violations.
- 2027-01-01 — Annotated tag `v1.1.0` created on `07aedb6` and pushed (tag object
  `e657a6f`).
- 2027-01-01 — `Torx.ai-v1.1.0.zip` generated from the tag and verified file by file
  against the tag tree (60 files, identical blob SHA-256 per file, no `.git`, `.venv`,
  caches, `.env` or credentials). The archive preserves the executable bit on `TorxApp`,
  `rebase.sh` and the two entry scripts.
- 2027-01-01 — GitHub Release `v1.1.0` published with the notes and the ZIP asset.
- 2027-01-01 — Publication verified: the tag resolves to `07aedb6`, the asset is in state
  `uploaded`, and a fresh download of the asset reproduces the SHA-256 above and validates
  file by file. Extracting it and restoring the executable bit of `TorxApp` makes its own
  suite pass with 246 tests.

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
  3.11/3.12/3.13 — passed on both `ff86514` and `07aedb6`.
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
- Extractors that discard Unix mode bits (for example Python's `ZipFile.extractall`) leave
  `TorxApp`, `rebase.sh` and the two entry scripts non-executable, which makes four
  launcher tests fail until the bit is restored. Use `unzip` or the GitHub source archive
  if the launcher must run straight from the extracted tree.
