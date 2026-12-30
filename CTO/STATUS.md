# Torx.ai — CTO Status

Last updated: 2026-12-30
Working branch: `ai-cto`

## Snapshot

- `main` head at start of run: `08a5426` (Add rebase script for Git synchronization)
- CI checks failing on `main`: Dependency Audit, Coverage, mypy, Ruff Lint, pytest
- CI checks passing on `main`: CodeQL, autofix.ci, Bandit, Syntax Check
- After fixes on `ai-cto`: all local equivalents of the failing checks pass.

## Verified results (run locally, real execution)

| Check | Command | Result |
|-------|---------|--------|
| Ruff | `ruff check .` | Pass — All checks passed |
| pytest | `pytest -q` | Pass — 80 passed |
| mypy | `mypy --ignore-missing-imports Torx_Chat/torx_chat.py Torx_Coder` | Pass — no issues in 6 files |
| Bandit | `bandit -r Torx_Chat/torx_chat.py Torx_Coder --severity-level medium` | Pass |
| Syntax | `python -m compileall -q Torx_Chat/torx_chat.py Torx_Coder` | Pass |
| Coverage | `pytest --cov=.` | Pass — 75% total |
| Dependency Audit | `pip-audit -r requirements.txt` | Pass — no known vulnerabilities |

These were executed in a fresh `.venv` built from the fixed `requirements.txt`.

## GitHub Actions results (PR #5, branch `ai-cto`)

All checks pass on the PR head:

- Dependency Audit — pass
- Coverage — pass
- mypy — pass
- Ruff Lint — pass
- pytest — pass
- Bandit — pass
- Syntax Check — pass
- CodeQL (Analyze) — pass
- autofix.ci — pass

## Root causes fixed

1. `requirements.txt` listed `hashlib` and `difflib` (Python standard library, not on PyPI).
   `pip install -r requirements.txt` failed, which broke pytest, mypy, Coverage and
   Dependency Audit at the install step. Removed both.
2. Ruff findings in `Torx_Coder/torx_coder.py` and `Torx_Coder/workspace.py`:
   - `hashlib`/`difflib` used in `torx_coder.py` but not imported (F821).
   - `hashlib`/`difflib` imported but unused in `workspace.py` (F401 + I001).
   - Nested `if` in `read_lines` (SIM102).
3. Regression in the agent core (introduced by commit `58e6f1e`, "Rápida refactor"):
   the default system prompt, the system-message initialization, `reset()`
   preserving the system message, the model default and `AGENT_SYSTEM_PROMPT`
   loading were all removed. Restored.
4. UI event-ordering bug: progress events emitted from the agent worker thread were
   queued via `post_message` and could be logged *after* the final answer. Switched
   to `call_from_thread` so logs are applied in order on the UI loop.
5. Stale test contract: `test_tool_definitions` asserted the old 10-tool set while the
   agent intentionally exposes 20 tools. Updated the exact-match assertion to the real
   toolset (no tools were removed).

## Known issues / not addressed this run

- `rebase.sh` (added on `main` in `08a5426`) is malformed: statements are concatenated
  on single lines, the glob `"REMOTE_URL"!="*EXPECTED_REPO"*` is corrupted, and the
  shebang line merges with the next statement. It is not exercised by CI, so it does
  not affect checks, but it will fail if executed. See BACKLOG.
- `rebase.sh` configures sparse-checkout that excludes `CTO/`. The CTO docs live in
  git but may be hidden from the owner's working tree after running that script.

## Publication status

- Implemented locally: yes
- Committed locally: yes (`45a83f7`, prefix `[AI CTO]`)
- Pushed to GitHub: yes — `refs/heads/ai-cto` verified on origin
- Pull Request opened: yes — https://github.com/JustAcoder617-NewAcc/Torx.ai/pull/5
- PR checks: all 9 green
- Merged into `main`: yes — merge commit `226ddfd`
