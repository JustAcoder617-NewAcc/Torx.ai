# Torx.ai — Changelog

Todas as versões publicadas do Torx.ai, em ordem cronológica inversa.
O projeto segue [Semantic Versioning](https://semver.org/lang/pt-BR/) (`MAJOR.MINOR.PATCH`).

---

## [1.1.0] — 2027-01-01

Incremento `MINOR` sobre `1.0.0`. Reúne 47 commits de desenvolvimento publicados entre
`v1.0.0` e `v1.1.0`, com novas funcionalidades retrocompatíveis — resposta em streaming
no Torx-Code, exibição do raciocínio do modelo em tempo real, política de retentativa no
Torx-Chat, janela de contexto explícita (`num_ctx`) — além de metadados de empacotamento,
dez novos workflows de CI e 65 testes a mais (181 → 246).

### Added (1.1.0)

- **Resposta em streaming no Torx-Code** (`Torx_Coder/core.py`): as requisições usam
  `POST /api/chat` com `stream: true` e o texto é entregue à interface à medida que chega,
  em vez de esperar o corpo completo. Um stream que termina sem o objeto `done` do Ollama
  é tratado como interrupção.
- **Exibição ao vivo do raciocínio do modelo**: quando a resposta traz `thinking`,
  `reasoning` ou `reasoning_content`, o conteúdo aparece em tempo real sob o cabeçalho
  `🧠 TORX THINKING` e depois é convertido em Markdown no lugar, sem poluir a resposta
  final.
- **`AGENT_NUM_CTX`** (padrão `4096`): janela de contexto enviada ao Ollama em cada
  requisição do Torx-Code. Sem `num_ctx` explícito o servidor aplica o padrão do modelo e
  trunca o prompt sem o agente saber.
- **Orçamento de contexto derivado da janela**: sem `AGENT_MAX_CONTEXT_CHARS` definido, o
  limite passa a ser calculado de `AGENT_NUM_CTX` (3 caracteres por token, 75% da janela),
  ou seja `9216` com `num_ctx=4096`. A variável continua aceita e tem precedência.
- **Retentativa no Torx-Chat**: `CHAT_MAX_RETRIES` (padrão `2`) e `CHAT_RETRY_BACKOFF`
  (padrão `1.0` s, dobrando a cada tentativa) repetem falhas temporárias do modelo —
  conexão recusada, timeout, HTTP 408/429/500/502/503/504 e stream interrompido. Erros
  definitivos, como `404` de modelo inexistente, continuam falhando de imediato, e a
  mensagem do usuário permanece no histórico.
- **Metadados de empacotamento** (`pyproject.toml`): projeto `torx-ai` com versão dinâmica
  lida de `VERSION`, dependências declaradas e pacotes `Torx_Chat` e `Torx_Coder`, para
  que o workflow de build consiga empacotar o projeto.
- **Dez novos workflows de CI**: `Semgrep`, `Gitleaks`, `Python compatibility`
  (3.11/3.12/3.13), `build and package validation`, `architecture dependency check`,
  `dead code detection`, `mutation testing` (mutmut), `documentation quality`,
  `license compliance` e `GitHub Actions linter`.
- **Testes do contrato HTTP do Ollama** (`tests/test_ollama_contract.py`): cobrem formato
  de requisição, streaming, campos de raciocínio e erros transitórios. A suíte passou de
  181 para 246 casos.

### Changed (1.1.0)

- O modelo-base do Modelfile do agente (`Torx_Configs/Torx_Coder_Configs`) passou de
  `qwen2.5-coder:3b` para `lfm3`. As interfaces continuam usando `qwen2.5-coder:3b` como
  padrão quando `AGENT_MODEL` não é definido.
- O `.env` é interpretado como o `python-dotenv` faz: valores entre aspas, escapes e
  linhas vazias seguem a mesma semântica nos dois aplicativos.
- Um valor de configuração vazio passou a ser tratado como não definido nas duas
  interfaces, em vez de virar string vazia.
- `edit_file` passou a sugerir o trecho mais próximo do conteúdo existente quando o texto
  procurado não é encontrado, em vez de apenas falhar.
- `get_file_info` deixou de reportar o `ctime` POSIX como data de criação do arquivo.
- O `TorxApp` foi recompilado a partir de `Run.c` e o README foi reestruturado; todas as
  actions dos workflows passaram a estar fixadas por commit SHA.
- A documentação `CTO/` foi atualizada (`PLAN.md`, `STATUS.md`, `BACKLOG.md`,
  `DECISIONS.md`) e o `SECURITY.md` foi ampliado.

### Fixed (1.1.0)

- A instrução temporária de "nudge" não entra mais no histórico do agente.
- As diferenças de arquivo reportadas por `compare_files` refletem o conteúdo real e os
  caminhos listados são reaproveitados entre chamadas.
- Um stream do Torx-Chat que termina sem `done` é rejeitado, e a conexão é fechada quando
  a requisição falha, em vez de deixar o stream aberto.
- O system prompt do agente e a instrução de ação foram restaurados depois de uma
  regressão.
- O separador do bloco de raciocínio é renderizado corretamente e streams corrompidos do
  chat passam a ser reportados.
- `BINDINGS` do Torx-Code passou a ser tipado contra a classe base do Textual.
- Falhas temporárias do Ollama são repetidas no Torx-Chat.
- Dead code, mutation testing e a leitura de entrada do launcher em C foram corrigidos.
- O workflow de qualidade de documentação e a estrutura Markdown foram corrigidos.
- Os achados do linter de Actions foram corrigidos e todas as actions foram fixadas por
  SHA.
- A janela de contexto do agente foi alinhada ao `num_ctx` do modelo.

### Security (1.1.0)

- **`Gitleaks`** detecta segredos commitados a cada push e pull request.
- **`Semgrep`** faz análise estática de segurança, somando-se a `Bandit` e `CodeQL`.
- **`license compliance`** verifica as licenças das dependências.
- Todas as actions dos workflows estão fixadas por commit SHA, impedindo que uma tag
  móvel introduza código novo sem revisão.
- O launcher continua sem executar comandos de sistema, e todo acesso a arquivos segue
  passando por `Torx_Coder/workspace.py`.

### Compatibility (1.1.0)

- Python `>= 3.11`, testado em 3.11, 3.12 e 3.13.
- Nenhuma variável de ambiente foi removida; `CHAT_MAX_RETRIES`, `CHAT_RETRY_BACKOFF` e
  `AGENT_NUM_CTX` são opcionais.
- Atenção: o padrão de `AGENT_MAX_CONTEXT_CHARS` no Torx-Code caiu de `60000` para `9216`,
  derivado de `AGENT_NUM_CTX=4096`. Quem precisar do orçamento antigo deve definir
  `AGENT_MAX_CONTEXT_CHARS` explicitamente.

## [1.0.0] — 2026-12-31

Primeira versão oficial publicada no GitHub. Consolida o estado do repositório no
commit `00f6eaa` (merge do PR #12) mais os commits de metadados de release criados
pelo AI Releaser, validado com 181 testes e as nove verificações de CI verdes.

### Added

- **Torx-Chat** (`Torx_Chat/torx_chat.py`): chatbot de terminal com interface
  Textual/Rich, streaming via `POST /api/chat` do Ollama, verificação de conexão e
  de modelo instalado na inicialização, comandos `/help`, `/clear`, `/reset`,
  `/model`, `/exit` e atalhos `Ctrl+C`, `Ctrl+L`, `Ctrl+R`.
- **Torx-Code** (`Torx_Coder/`): agente de programação de terminal com loop de
  ferramentas limitado por `MAX_ITERATIONS`.
- **20 ferramentas de workspace**: leitura e exploração (`list_files`,
  `list_directory`, `read_file`, `read_lines`, `search_files`, `search_content`,
  `inspect_file`, `tree_directory`), escrita e organização (`write_file`,
  `edit_file`, `delete_file`, `create_directory`, `rename_file`, `copy_file`,
  `move_file`) e verificação e metadados (`check_python`, `get_file_info`,
  `get_file_hash`, `compare_files`, `count_lines`).
- **Launcher `TorxApp`** compilado de `Run.c`: menu de escolha da aplicação e
  seleção direta por argumento (`./TorxApp 1`, `./TorxApp 2`).
- **Orçamento de contexto configurável**: `AGENT_MAX_CONTEXT_CHARS` (padrão 60000)
  no Torx-Code e `CHAT_MAX_CONTEXT_CHARS` (padrão 24000) no Torx-Chat.
- **Retentativa de falhas temporárias do modelo** no Torx-Code, com
  `AGENT_MAX_RETRIES` (padrão 2) e `AGENT_RETRY_BACKOFF` (padrão 1.0 s, dobrando a
  cada tentativa).
- **`.env.example`** documentando todas as variáveis suportadas e seus padrões.
- **Documentação de projeto**: `README.md`, `SECURITY.md`, `CONTRIBUITING.MD`,
  `license.md` e o diretório `CTO/` (`PLAN.md`, `STATUS.md`, `BACKLOG.md`,
  `DECISIONS.md`).
- **Suíte de testes** com 181 casos: unitários, de ferramentas, de workspace, de UI
  e de integração entre módulos.
- **Nove workflows de CI**: `pytest`, `Coverage`, `Ruff Lint`, `mypy`,
  `Bandit Security`, `Dependency Audit`, `Syntax Check`, `autofix.ci` e CodeQL.

### Changed

- O histórico do Torx-Code passou a aplicar compactação de resultados antigos de
  ferramentas (mantendo os três mais recentes) antes de descartar turnos, nunca o
  turno atual e sempre preservando a mensagem de sistema.
- O histórico do Torx-Chat passou a descartar as trocas mais antigas, preservando
  as duas últimas e nunca separando uma resposta da pergunta correspondente.
- O CI ficou mais rígido: piso de cobertura de 85% no workflow `Coverage` e versões
  fixas de `ruff` (`0.17.8`) e `mypy` (`2.5.0`) para resultados reproduzíveis.
- `rebase.sh` foi reescrito como Bash válido.
- O binário `TorxApp` foi recompilado a partir de `Run.c` e agora é verificado por
  um teste que compara o artefato versionado com uma compilação limpa do fonte.
- `requirements.txt` lista apenas dependências reais (`textual`, `rich`,
  `python-dotenv`, `requests`), sem pacotes da biblioteca padrão.

### Fixed

- Ferramentas do agente chamavam métodos inexistentes em `Workspace` e devolviam
  `AttributeError` para `create_directory`, `rename_file`, `copy_file`,
  `move_file`, `read_lines`, `tree_directory`, `get_file_info`, `get_file_hash`,
  `compare_files` e `count_lines`.
- `Run.c` fazia `strcmp` em `argv[1]` nulo quando executado sem argumentos,
  terminando em segfault.
- O launcher não propagava o código de saída do processo filho, retornando sucesso
  mesmo quando a aplicação Python falhava.
- A instrução temporária de "nudge" era removida por índice e podia apagar a
  mensagem errada depois do corte de contexto; agora é removida por identidade.
- Chamadas idênticas de ferramenta repetidas sem progresso não são reexecutadas: o
  modelo recebe um erro explicando a repetição e a tarefa é interrompida se ele
  insistir.
- `copy_file` não preservava as permissões do arquivo de origem.
- As ferramentas de diretório não aceitavam `./` como raiz do workspace.
- A verificação de sintaxe falhava em arquivos com BOM UTF-8.
- A exclusão de diretórios protegidos não era insensível a maiúsculas e minúsculas.
- A mensagem de erro de configuração não nomeava a variável documentada do system
  prompt.
- O `.env` do workspace era carregado dentro do processo do agente.
- O system prompt do agente e a inicialização das mensagens foram restaurados.
- Eventos de progresso da interface apareciam depois da resposta final.

### Security

- Todo acesso a arquivos passa por `Torx_Coder/workspace.py`, que valida caminhos
  relativos à raiz do workspace e bloqueia `.git`, `.venv`, `__pycache__`, arquivos
  sensíveis (`.env`, chaves e certificados) e links simbólicos.
- O agente não executa código nem comandos de sistema; a ferramenta `run_python`
  apenas retorna erro.
- O `.env` do repositório está no `.gitignore` e não é incluído nos arquivos de
  release.
- `Bandit Security` (severidade média ou superior) e CodeQL fazem análise estática
  a cada push e pull request; `Dependency Audit` (`pip-audit`) verifica as
  dependências.
- `SECURITY.md` descreve o processo de divulgação responsável de vulnerabilidades.
