# Torx.ai — Release Status

Last updated: 2026-12-31
Maintained by: AI Releaser (`[ai-releaser]`)

## Current state

| Field | Value |
| --- | --- |
| Latest published version | `1.0.0` |
| Latest Git tag | `v1.0.0` (annotated, points to commit `41cf8f2`) |
| Latest GitHub Release | <https://github.com/JustAcoder617-NewAcc/Torx.ai/releases/tag/v1.0.0> |
| Release asset | `Torx.ai-v1.0.0.zip` — 93.114 bytes |
| SHA-256 of the asset | `41af43e936c38ff9c3edcec07ba1ec550f4d97a59347226961b1bff4a290e8ca` |
| Declared version file | `VERSION` (`1.0.0`) |
| Next version to prepare after this one | `1.0.1` for fixes, `1.1.0` for new features |

A release is only reported as published here after the tag, the GitHub Release and a
real download of the ZIP asset have been verified.

## Publication checklist — v1.0.0

| Step | State |
| --- | --- |
| Version calculated | done — `1.0.0`, first official release |
| `main` validated | done — 181 tests, 91.48% coverage, nine CI checks green |
| Release metadata written | done — `VERSION`, `RELEASES/` |
| Release metadata merged into `main` | done — PR #13, squash commit `41cf8f2` |
| Tag created locally | done — annotated tag `v1.0.0` |
| Tag pushed to GitHub | done — tag object `2fde67c`, commit `41cf8f2` |
| ZIP generated from the tag | done — `git archive` from `v1.0.0` |
| ZIP validated | done — 44 files identical to the tag tree, no secrets |
| ZIP uploaded to the GitHub Release | done — asset id `977939066`, state `uploaded` |
| GitHub Release published | done — published 2026-12-31T12:29:23Z, not a draft |
| Release URL, tag, notes and download verified | done — downloaded asset matches the SHA-256 above |
| Release documentation updated | done — this file, `CHANGELOG.md`, `HISTORY.md`, `PLAN.md` |

## Publication log

- 2026-12-31 — Repository inspected: `main` at `00f6eaa`, no tags, no releases, no
  open pull requests.
- 2026-12-31 — Local validation passed in a clean Python 3.13 virtualenv with
  `requirements.txt`, `pytest`, `pytest-cov`, `ruff==0.17.8`, `mypy==2.5.0`,
  `bandit` and `pip-audit`: 181 tests passed, coverage 91.48% (floor 85%), Ruff
  clean, mypy clean, Bandit 0 findings at medium or above, syntax check clean,
  `pip-audit` reported no known vulnerabilities, and a clean `gcc -O2 -Wall -Wextra`
  build of `Run.c` produced a binary identical to the committed `TorxApp`.
- 2026-12-31 — Release metadata merged into `main` as `41cf8f2` (PR #13), with all
  ten checks green on the pull request head and all nine on the merge commit.
- 2026-12-31 — Annotated tag `v1.0.0` created on `41cf8f2` and pushed.
- 2026-12-31 — `Torx.ai-v1.0.0.zip` generated from the tag and verified file by file
  against the tag tree (44 files, identical SHA-256 per file, no `.git`, `.venv`,
  caches, `.env` or credentials).
- 2026-12-31 — GitHub Release `v1.0.0` published with the notes and the ZIP asset.
- 2026-12-31 — Publication verified: tag resolves to `41cf8f2`, the asset is in
  state `uploaded`, and a fresh download of the asset reproduces the SHA-256 above
  and extracts to a tree whose own test suite passes (181 tests).

## Blockers and known problems

- No blocker for `v1.0.0`.
- `Torx_Chat/torx_chat.py` remains at 60% coverage; the untested paths are Textual
  UI composition, mount, workers and the error branches of `ask_model`.
- The agent loop is covered only against a stubbed HTTP layer. It has not been
  smoke-tested against a real Ollama server in the CI sandbox.
- Only the `ollama` provider is supported; any other value of `LLM_PROVIDER`
  terminates the application with an error.
- The project has no finalized open-source license; `license.md` states the current
  terms of use.
- `git archive` stores the executable bit for `TorxApp`, `rebase.sh` and the two
  entry scripts; extractors that discard Unix mode bits (for example Python's
  `ZipFile.extractall`) will leave them non-executable. Use `unzip` or the GitHub
  source archive if the launcher must run straight from the extracted tree.
