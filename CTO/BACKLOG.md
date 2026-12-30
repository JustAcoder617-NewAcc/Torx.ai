# Torx.ai — CTO Backlog

Last updated: 2026-12-30

Priority legend: P0 (critical) → P3 (nice to have).

## P0

- (done) Remove stdlib packages (`hashlib`, `difflib`) from `requirements.txt` so
  dependency installation, pytest, mypy, Coverage and Dependency Audit succeed.
- (done) Fix Ruff findings (missing/unused imports, import order, SIM102).
- (done) Restore agent system prompt, message initialization, `reset()` semantics,
  model default and `AGENT_SYSTEM_PROMPT` loading.
- (done) Fix UI progress-event ordering relative to the final answer.

## P1

- `rebase.sh` is malformed and will fail if executed (concatenated statements,
  corrupted glob, broken shebang). Rewrite it as valid Bash or remove it and document
  the sync procedure. Not covered by CI today.
- Add an integration test that drives `AgentCore.chat` against a stubbed multi-step
  tool sequence to guard planning/error-recovery regressions.
- Add `.env.example` with all supported variables and safe defaults.

## P2

- Increase coverage for `Torx_Coder/tools.py` (~52%) and `Torx_Coder/torx_coder.py`
  (~50%). Target: exercise file operations and command-result formatting paths.
- Split `TorxApp` file/editor methods (`read_lines`, `tree_directory`, `compare_files`,
  `get_file_hash`, ...) into a focused module; `torx_coder.py` is ~989 lines.
- Consider pinning `ruff`/`mypy` versions in CI for reproducibility.
- Make the `Coverage` workflow enforce a minimum threshold once coverage is stable.

## P3

- Support non-Ollama providers (the code currently hard-fails when `LLM_PROVIDER != ollama`).
- Add structured logging for the agent loop (iteration, tool, timing).
- Add a `--dry-run` mode to preview tool calls without writing to disk.

## Known repo observations

- `TorxApp` (repo root) is a prebuilt ELF launcher, not source.
- `Run.c` is a small C launcher; `TorxApp` is its compiled artifact.
- The CTO docs directory is excluded by `rebase.sh` sparse-checkout; the files remain
  in git history and on the remote.
