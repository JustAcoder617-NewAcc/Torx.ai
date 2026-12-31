# Torx.ai — CTO Backlog

Last updated: 2026-12-31

Priority legend: P0 (critical) → P3 (nice to have).

## P0

- (done) `Tools` chamava métodos que não existiam em `Workspace`. As ferramentas
  `create_directory`, `rename_file`, `copy_file`, `move_file`, `read_lines`,
  `tree_directory`, `get_file_info`, `get_file_hash`, `compare_files` e
  `count_lines` levantavam `AttributeError: 'Workspace' object has no attribute ...`
  e o agente recebia apenas `Erro: ferramenta ...`. Os métodos foram implementados
  em `Torx_Coder/workspace.py`, as cópias mortas em `TorxApp` foram removidas e
  `tests/test_tools.py` agora falha se uma ferramenta declarada ao modelo não
  estiver implementada.
- (done) `Run.c` estava dessincronizado do binário `TorxApp` publicado: o fonte não
  imprimia o menu ("Diga o que quer fazer: 1/2") e, compilado e executado sem
  argumentos, fazia `strcmp(argv[1], "1")` com `argv[1] == NULL`, terminando em
  segfault (SIGSEGV). O fonte agora reproduz o menu do binário e propaga o
  código de saída do processo filho (`WIFEXITED`/`WEXITSTATUS`). O binário
  `TorxApp` versionado ainda corresponde ao fonte anterior (ver P1).
- (done) Remove stdlib packages (`hashlib`, `difflib`) from `requirements.txt` so
  dependency installation, pytest, mypy, Coverage and Dependency Audit succeed.
- (done) Fix Ruff findings (missing/unused imports, import order, SIM102).
- (done) Restore agent system prompt, message initialization, `reset()` semantics,
  model default and `AGENT_SYSTEM_PROMPT` loading.
- (done) Fix UI progress-event ordering relative to the final answer.

## P1

- (done) `TorxApp` versionado estava desatualizado em relação a `Run.c`: o binário
  perdia o código de saída do processo filho (`./TorxApp 1` retornava 0 mesmo quando o
  Torx-Chat falhava). Recompilado com `gcc -O2 -o TorxApp Run.c`; os dois testes que
  estavam marcados como `xfail` agora passam e um teste novo compara o binário
  versionado com uma compilação limpa do fonte.
- (done) Histórico do Torx-Code crescia sem limite: `AgentCore` agora aplica um orçamento
  de contexto (`AGENT_MAX_CONTEXT_CHARS`, padrão 60000), compactando resultados antigos
  de ferramentas e descartando turnos antigos, nunca o turno atual.
- (done) Histórico do Torx-Chat crescia sem limite: `TorxChatApp.trim_history()`
  (`CHAT_MAX_CONTEXT_CHARS`, padrão 24000) remove as trocas mais antigas.
- (done) A instrução temporária de "nudge" era removida por índice; com o corte de
  contexto isso podia apagar a mensagem errada. Agora é removida por identidade.

- (done) `rebase.sh` was malformed and failed if executed (concatenated
  statements, corrupted glob, broken shebang). Rewritten as valid Bash and verified
  end to end against a local clone.
- (done) Integration test drives `AgentCore.chat` against a stubbed multi-step tool
  sequence with the real `Tools`/`Workspace` (see `tests/test_agent_core.py`).
- Rebuild the committed `TorxApp` binary from the current `Run.c`. The committed
  ELF predates the exit-code propagation fix and returns `0` when the child process
  fails; `tests/test_integration.py` marks this drift with `xfail`. Build with
  `gcc -O2 -o TorxApp Run.c` and remove the marker.
- Add `.env.example` with all supported variables and safe defaults.

## P2

- Raise coverage further in `Torx_Coder/tools.py` (90%) and `Torx_Coder/torx_coder.py`
  (74%); total is 89% (`pytest --cov=.`). Target: exercise file operations and
  command-result formatting paths.
- (done) Split `TorxApp` file/editor methods (`read_lines`, `tree_directory`, `compare_files`,
  `get_file_hash`, ...) into a focused module — the logic now lives in
  `Torx_Coder/workspace.py` and `torx_coder.py` is ~755 lines.
- Consider pinning `ruff`/`mypy` versions in CI for reproducibility.
- Make the `Coverage` workflow enforce a minimum threshold once coverage is stable.

## P3

- Support non-Ollama providers (the code currently hard-fails when `LLM_PROVIDER != ollama`).
- Add structured logging for the agent loop (iteration, tool, timing).
- Add a `--dry-run` mode to preview tool calls without writing to disk.

## Known repo observations

- `TorxApp` (repo root) is a prebuilt ELF launcher, not source.
- `Run.c` is a small C launcher; `TorxApp` is its compiled artifact and is currently
  older than the source (see P1).
- The CTO docs directory is excluded by `rebase.sh` sparse-checkout; the files remain
  in git history and on the remote.
