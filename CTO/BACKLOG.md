# Torx.ai — CTO Backlog

Last updated: 2026-01-01 (run 6)

Priority legend: P0 (critical) → P3 (nice to have).

## P0

- (done) Seis workflows falhavam no `main` e cada um tinha uma causa real, reproduzida
  a partir do log do job: Build & Package Validation (não havia `pyproject.toml`),
  Dead Code Detection (vulture recebia um diretório de Modelfiles e um binário ELF e
  abortava), Documentation Quality Check (`markdownlint-cli2` instalado via pip, pacote
  que só existe no npm), GitHub Actions Workflow Linter (yamllint `truthy` em `on:`,
  arquivos começando com linha em branco e `fail_on_error` obsoleto no actionlint),
  Mutation Testing (`--paths-to-mutate` removido no mutmut 3) e Semgrep (43 tags móveis
  em `uses:`, `cooldown` ausente no dependabot e um `scanf` em `Run.c`). Nenhum workflow
  foi desativado, nenhum teste removido e nenhum limite foi baixado.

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
  `TorxApp` versionado foi recompilado a partir desse fonte (ver P1).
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
- (done) `.env.example` com todas as variáveis suportadas e valores padrão seguros.
- (done) Falha temporária do modelo derrubava a tarefa inteira: `AgentCore.request_model()`
  agora repete conexão recusada, timeout, HTTP 408/429/500/502/503/504 e corpo truncado
  até `AGENT_MAX_RETRIES` vezes, com espera exponencial (`AGENT_RETRY_BACKOFF`). Erros
  definitivos (404 de modelo inexistente, payload de erro do servidor) falham na hora.
- (done) O agente podia gastar todas as iterações repetindo a mesma chamada de ferramenta:
  a terceira chamada idêntica não é executada, o modelo recebe uma correção e, se insistir,
  a tarefa termina com uma mensagem explícita de loop detectado.
- (done) Torx-Chat não tinha retentativa: uma falha temporária na requisição de
  streaming encerrava a resposta com erro. O PR #22 trouxe a política do agente
  (`CHAT_MAX_RETRIES`, `CHAT_RETRY_BACKOFF`) para o chat.
- (done) Torx-Chat não informava a janela de contexto ao Ollama
  (`CHAT_MAX_CONTEXT_CHARS` = 24000 caracteres contra uma janela de 2048 tokens no
  Modelfile) e o histórico era aparado pelo servidor em silêncio. Agora o chat envia
  `CHAT_NUM_CTX` como `num_ctx` e o orçamento padrão é derivado da janela (4608).
- (done) Tarefa que falhava deixava o turno no histórico do agente: pedido do usuário sem
  resposta, mais as chamadas de ferramenta já executadas. `AgentCore.chat()` agora remove
  o turno inteiro quando a tarefa falha (`_rollback_turn`, por identidade de mensagem).
- (done) `AGENT_NUM_CTX`/`CHAT_NUM_CTX` e o `num_ctx` dos Modelfiles eram sincronizados à
  mão. `tests/test_integration.py` agora falha se o padrão de cada app divergir do seu
  Modelfile ou do `.env.example`.

## P2

- Mutation score em 44% (830 de 1884 mutantes mortos). A maioria dos sobreviventes está
  em ramos de `core.py` (dotenv, mensagens de erro) que nenhum teste verifica. Antes de
  fixar um piso, ampliar a seleção de testes do mutmut além de `tests/test_agent_core.py`.
- Manter os SHAs fixados em `uses:` atualizados junto com o comentário `# vN`; o
  dependabot propõe a atualização com cooldown de 7 dias.
- Padronizar `actions/checkout` e `actions/setup-python` em uma única major em todos
  os workflows: hoje há uma mistura pré-existente de v6 e v7 (preservada ao fixar os
  SHAs, para não misturar mudança de versão com mudança de segurança).
- Raise coverage further in `Torx_Coder/tools.py` (90%) and `Torx_Coder/torx_coder.py`
  (74%); total is 91% (`pytest --cov=.`). Target: exercise file operations and
  command-result formatting paths.
- (done) Split `TorxApp` file/editor methods (`read_lines`, `tree_directory`, `compare_files`,
  `get_file_hash`, ...) into a focused module — the logic now lives in
  `Torx_Coder/workspace.py` and `torx_coder.py` is ~755 lines.
- (done) `ruff==0.17.8` e `mypy==2.5.0` fixados nos workflows de CI.
- (done) A workflow `Coverage` agora falha abaixo de 85% (`--cov-fail-under=85`).
- (done) Alinhar o orçamento de contexto do agente com o `num_ctx` do Ollama:
  `AGENT_NUM_CTX` (padrão 4096) agora vai em `options` de toda requisição e o orçamento
  padrão é derivado dele (`num_ctx × 3 caracteres/token × 75%` = 9216).
- (done) Enviar `num_ctx` também no cliente de streaming do Torx-Chat: feito em run 6
  (`CHAT_NUM_CTX`, padrão 2048, com orçamento derivado).
- Adicionar `AGENT_MAX_TOKENS` (`num_predict`) ao agente: sem limite, uma geração
  descontrolada pode consumir toda a janela antes de o histórico ser compactado. O
  padrão precisa continuar sendo o do Ollama (`-1`) para não truncar `write_file` de
  arquivos grandes; por isso a variável deve ser opcional.
- O `MAX_TOOL_RESULT_CHARS` do agente (12000) é maior que o orçamento de contexto padrão
  (9216). Com `AGENT_NUM_CTX=4096` um único resultado de ferramenta já estoura o
  orçamento e o corte não pode descartar o turno atual. Avaliar um teto derivado do
  orçamento antes de mudar o comportamento do agente.

## P3

- Support non-Ollama providers (the code currently hard-fails when `LLM_PROVIDER != ollama`).
- Add structured logging for the agent loop (iteration, tool, timing).
- Add a `--dry-run` mode to preview tool calls without writing to disk.

## Known repo observations

- `TorxApp` (repo root) is a prebuilt ELF launcher, not source.
- `Run.c` is a small C launcher; `TorxApp` is its compiled artifact and was rebuilt in
  run 4, so the two are in sync. The committed binary matches a clean
  `gcc -O2 -Wall -Wextra -o TorxApp Run.c` build byte for byte and
  `tests/test_integration.py` fails if it drifts from the source again. Rebuild it after
  every change to `Run.c`.
- The CTO docs directory is excluded by `rebase.sh` sparse-checkout; the files remain
  in git history and on the remote.
