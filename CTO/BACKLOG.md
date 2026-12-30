# Torx.ai — CTO Backlog

Last updated: 2026-12-30

Priority legend: P0 (critical) → P3 (nice to have).

## P0

- (open) `Tools` chama métodos que não existem em `Workspace`. As ferramentas
  `create_directory`, `rename_file`, `copy_file`, `move_file`, `read_lines`,
  `tree_directory`, `get_file_info`, `get_file_hash`, `compare_files` e
  `count_lines` levantam `AttributeError: 'Workspace' object has no attribute ...`
  e o agente recebe apenas `Erro: ferramenta ...`. As implementações desses métodos
  estão dentro da classe `TorxApp` em `Torx_Coder/torx_coder.py`, onde não são
  usadas. `AgentCore` captura a exceção, então a sessão não cai, mas metade das
  ferramentas anunciadas ao modelo não funciona. Registrado pela auditoria de
  documentação (`ai-reviser`), sem alteração de código.
- (open) `Run.c` está dessincronizado do binário `TorxApp` publicado. O fonte não
  imprime o menu ("Diga o que quer fazer: 1/2") que o binário exibe e, quando é
  compilado e executado sem argumentos, faz `strcmp(argv[1], "1")` com
  `argv[1] == NULL`, terminando em segfault (SIGSEGV). O `TorxApp` versionado
  funciona, mas não é reproduzível a partir de `Run.c`.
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
