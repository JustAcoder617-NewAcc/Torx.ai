# Torx.ai — Release Status

Last updated: 2026-12-31
Maintained by: AI Releaser (`[ai-releaser]`)

## Current state

| Field | Value |
|---|---|
| Latest published version | none yet — `1.0.0` is being prepared |
| Latest Git tag | none |
| Latest GitHub Release | none |
| Declared version file | `VERSION` (`1.0.0`) |
| Release base commit | `00f6eaa` (merge of PR #12) on `main` |
| Release asset | `Torx.ai-v1.0.0.zip` |
| Next version to prepare after this one | `1.0.1` for fixes, `1.1.0` for new features |

A release is only reported as published here after the tag, the GitHub Release and a
real download of the ZIP asset have been verified.

## Publication checklist — v1.0.0

| Step | State at this commit |
|---|---|
| Version calculated | done — `1.0.0`, first official release |
| `main` validated | done — 181 tests, 91.48% coverage, nine CI checks green on `00f6eaa` |
| Release metadata written | done — `VERSION`, `RELEASES/CHANGELOG.md`, `HISTORY.md`, `STATUS.md`, `PLAN.md` |
| Release metadata merged into `main` | in progress — delivered through a pull request |
| Tag created locally | not started |
| Tag pushed to GitHub | not started |
| ZIP generated from the tag | not started |
| ZIP validated | not started |
| ZIP uploaded to the GitHub Release | not started |
| GitHub Release published | not started |
| Release URL, tag, notes and download verified | not started |

## Publication log

- 2026-12-31 — Repository inspected: `main` at `00f6eaa`, no tags, no releases, no
  open pull requests.
- 2026-12-31 — Local validation passed in a clean Python 3.13 virtualenv with
  `requirements.txt`, `pytest`, `pytest-cov`, `ruff==0.17.8`, `mypy==2.5.0`,
  `bandit` and `pip-audit`: 181 tests passed, coverage 91.48% (floor 85%), Ruff
  clean, mypy clean, Bandit 0 findings at medium or above, syntax check clean,
  `pip-audit` reported no known vulnerabilities, and a clean `gcc -O2 -Wall -Wextra`
  build of `Run.c` produced a binary identical to the committed `TorxApp`.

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
