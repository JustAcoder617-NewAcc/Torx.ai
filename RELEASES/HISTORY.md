# Torx.ai — Release History

Registro detalhado das versões publicadas, com metadados de validação e a
referência completa dos commits incluídos em cada release.

---

## v1.1.0 — 2027-01-01

| Campo | Valor |
| --- | --- |
| Versão | `1.1.0` |
| Tag | `v1.1.0` (anotada) |
| Branch de origem | `main` |
| Commit anterior | `ff86514` — merge do pull request #22 (`ai-bughunter`) |
| Tipo de incremento | `MINOR` |
| Autor da preparação | AI Releaser (`[ai-releaser]`) |
| Artefato | `Torx.ai-v1.1.0.zip` |
| Release no GitHub | <https://github.com/JustAcoder617-NewAcc/Torx.ai/releases/tag/v1.1.0> |

### Justificação da versão (1.1.0)

O intervalo `v1.0.0..v1.1.0` contém funcionalidades novas e retrocompatíveis, o que exige
incremento `MINOR` e o zeramento do `PATCH`:

- resposta em streaming no Torx-Code e exibição ao vivo do raciocínio do modelo;
- política de retentativa de falhas temporárias no Torx-Chat (`CHAT_MAX_RETRIES`,
  `CHAT_RETRY_BACKOFF`);
- janela de contexto explícita (`AGENT_NUM_CTX`) e orçamento de histórico derivado dela;
- metadados de empacotamento (`pyproject.toml`) e dez novos workflows de CI.

Nenhuma API pública, formato de configuração ou ferramenta foi removido de forma
incompatível, então `MAJOR` não se aplica. O intervalo também traz correções, mas elas não
são o motivo do incremento: a presença de funcionalidade nova determina `MINOR`, não
`PATCH`.

### Escopo (1.1.0)

- 47 commits entre `v1.0.0` (`41cf8f2`) e `v1.1.0`.
- 6 pull requests concluídos no intervalo (#14, #16, #17, #18, #20, #21, #22, #23).
- A suíte de testes passou de 181 para 246 casos; a cobertura medida subiu de 91,48% para
  92,77%.
- Contribuidores: Alysson Antonio, Alysson Antonio (toinho), dependabot[bot] e os agentes
  `[AI CTO]`, `[ai-bughunter]`, `[ai-revisor]`, `[ai-integration-tester]` e `[ai-releaser]`
  executados por `openhands`.

### Validação executada (1.1.0)

| Verificação | Comando | Resultado |
| --- | --- | --- |
| Testes | `pytest -q` | 246 passaram, 0 falharam |
| Cobertura | `pytest -q --cov=. --cov-fail-under=85` | 92,77% (piso de 85% atingido) |
| Ruff | `ruff check .` (0.17.8) | todas as verificações passaram |
| mypy | `mypy --ignore-missing-imports Torx_Chat/torx_chat.py Torx_Coder` (2.5.0) | 6 arquivos, sem problemas |
| Bandit | `bandit -r Torx_Chat/torx_chat.py Torx_Coder --severity-level medium` | 0 achados |
| Sintaxe | `python -m compileall -q Torx_Chat/torx_chat.py Torx_Coder` | aprovado |
| Auditoria de dependências | `pip-audit -r requirements.txt` | nenhuma vulnerabilidade conhecida |
| Build do launcher | `gcc -O2 -Wall -Wextra -o TorxApp Run.c` | sem avisos; binário idêntico ao versionado (SHA-256 `5503653…`) |

A validação foi executada em Python 3.13.15 em um virtualenv limpo criado a partir de
`requirements.txt`.

### Estado de CI em `main`

Dos 22 checks do commit `ff86514`, 19 passaram e 3 falharam por motivos estritamente de
estilo, sem relação com o código do projeto:

| Check | Causa real | Situação |
| --- | --- | --- |
| `actionlint` e `actions-workflow-validation` | `SC2129` do shellcheck em 10 workflows que escrevem em `GITHUB_STEP_SUMMARY` linha a linha | corrigido no pull request #27, ainda em rascunho |
| `documentation-quality` | `MD013` — duas linhas do `README.md` acima de 120 colunas | corrigido no pull request #27, ainda em rascunho |

Nenhum teste, gate de cobertura, análise estática de código, auditoria de dependências ou
build falhou. O pull request #27 não foi mesclado por estar em estado de rascunho, e o AI
Releaser não altera trabalho de outros agentes.

### Commits incluídos (v1.0.0..v1.1.0)

- `075580a` — [ai-bughunter] fix: rebuild the TorxApp launcher from Run.c (openhands)
- `60f93aa` — [ai-bughunter] fix: keep the temporary nudge out of the agent history (openhands)
- `3f8b53b` — [ai-bughunter] fix: parse the .env file the same way python-dotenv does (openhands)
- `a4ca48c` — [ai-bughunter] fix: report real file differences and reuse listed paths (openhands)
- `dbc2ddf` — [ai-bughunter] chore: sync ai-bughunter with main and keep both nudge fixes (openhands)
- `da3dba8` — [ai-bughunter] fix: parse quoted .env values like python-dotenv (openhands)
- `e73c792` — [ai-bughunter] fix: reject a Torx-Chat stream that ends without done (openhands)
- `18b6706` — [ai-bughunter] fix: close the Torx-Chat stream when the request fails (openhands)
- `9300c16` — Add Semgrep security analysis workflow (Alysson Antonio (toinho))
- `568e069` — Add Gitleaks secret detection workflow (Alysson Antonio (toinho))
- `6ea5824` — Add Python compatibility workflow (Alysson Antonio (toinho))
- `4811b2d` — Add build and package validation workflow (Alysson Antonio (toinho))
- `949f959` — [ai-bughunter] chore: sync ai-bughunter with main after the retry work (openhands)
- `75242ec` — Add architecture dependency check workflow (Alysson Antonio (toinho))
- `8c7e862` — Add dead code detection workflow (Alysson Antonio (toinho))
- `cfe6688` — Add mutation testing workflow with mutmut (Alysson Antonio (toinho))
- `13e1de1` — [ai-releaser] Record verified v1.0.0 publication status (#15) (Alysson Antonio (toinho))
- `9498261` — [ai-bughunter] chore: sync ai-bughunter with main after the release v1.0.0 (openhands)
- `79f6dd6` — Change workflow to Documentation Quality Check (Alysson Antonio (toinho))
- `ddec929` — Add GitHub Actions workflow linter configuration (Alysson Antonio (toinho))
- `c5c6780` — Add license compliance check workflow (Alysson Antonio (toinho))
- `be09ec8` — Bump gitleaks/gitleaks-action from 2 to 3 (dependabot[bot])
- `45d1244` — [ai-integration-tester] test: cover the Ollama wire contract and launcher/app seams (openhands)
- `d7371b6` — Merge pull request #16 from JustAcoder617-NewAcc/dependabot/github_actions/gitleaks/gitleaks-action-3
  (Alysson Antonio (toinho))
- `496c8e3` — [ai-revisor] docs: sync tool count, launcher status and configuration defaults (openhands)
- `d21343c` — Merge pull request #17 from JustAcoder617-NewAcc/ai-integration-tester (Alysson Antonio (toinho))
- `46ecf3f` — Merge pull request #14 from JustAcoder617-NewAcc/ai-bughunter (Alysson Antonio (toinho))
- `198805b` — Merge pull request #18 from JustAcoder617-NewAcc/ai-reviser (Alysson Antonio (toinho))
- `26580bd` — [AI CTO] Add packaging metadata so the build workflow can build the project (openhands)
- `a282c03` — [AI CTO] Fix dead code, mutation testing and C launcher input (openhands)
- `cd096ec` — [AI CTO] Fix the documentation quality workflow and Markdown structure (openhands)
- `20c669a` — [AI CTO] Fix the Actions linter and pin every action to a commit SHA (openhands)
- `8da5d60` — [AI CTO] Update CTO documentation for run 4 (openhands)
- `cd23d42` — mudança do modelo-base e refatoracoes pra novas features. (Alysson Antonio)
- `ce2fb13` — [ai-revisor] docs: sync base model, agent streaming and system prompt behavior (openhands)
- `3b3a9e4` — Merge pull request #20 from JustAcoder617-NewAcc/ai-reviser (Alysson Antonio (toinho))
- `a4f7ba6` — [ai-bughunter] fix: restore agent system prompt and action nudge (openhands)
- `bc23e59` — [ai-bughunter] fix: render the thinking separator and report corrupt chat streams (openhands)
- `a11ada0` — [ai-bughunter] fix: type the coder BINDINGS against the Textual base class (openhands)
- `f87cdc0` — Merge pull request #21 from JustAcoder617-NewAcc/ai-bughunter (Alysson Antonio (toinho))
- `ddbe5e3` — [AI CTO] Sync ai-cto with main (gitleaks v3 pin, README/BACKLOG merge) (openhands)
- `236d08b` — [ai-bughunter] fix: retry transient Ollama failures in Torx-Chat (openhands)
- `6d2d809` — [ai-bughunter] fix: treat an empty configuration value as unset in both UIs (openhands)
- `0ad6e4d` — [ai-bughunter] fix: stop reporting the POSIX ctime as the file creation date (openhands)
- `a38807b` — [AI CTO] Recover CI gates and align agent context window (openhands)
- `fab19bf` — Merge pull request #23 from JustAcoder617-NewAcc/ai-cto (Alysson Antonio (toinho))
- `ff86514` — Merge pull request #22 from JustAcoder617-NewAcc/ai-bughunter (Alysson Antonio (toinho))

## v1.0.0 — 2026-12-31

| Campo | Valor |
| --- | --- |
| Versão | `1.0.0` |
| Tag | `v1.0.0` (anotada) |
| Branch de origem | `main` |
| Commit da release | commit de `main` que carrega a tag `v1.0.0` — merge do pull request de metadados de release sobre `00f6eaa` |
| Commit anterior | — (primeira release; o histórico de desenvolvimento começa em `665ef39` e termina em `00f6eaa`) |
| Tipo de incremento | inicial — primeira versão pública |
| Autor da preparação | AI Releaser (`[ai-releaser]`) |
| Artefato | `Torx.ai-v1.0.0.zip` |
| Release no GitHub | <https://github.com/JustAcoder617-NewAcc/Torx.ai/releases/tag/v1.0.0> |

### Justificação da versão

O repositório não possuía tags nem releases. O primeiro release oficial parte de
`1.0.0`, que é o ponto inicial do versionamento semântico: o projeto já entrega um
chatbot de terminal, um agente de programação com 20 ferramentas, um launcher
compilado, documentação de instalação e uma suíte de 181 testes com as nove
verificações de CI verdes. Não houve, portanto, incremento `PATCH`, `MINOR` ou
`MAJOR` — a versão foi estabelecida, não incrementada.

### Escopo

- 92 commits de desenvolvimento, de `665ef39` (2026-12-16) a `00f6eaa` (2026-12-31),
  mais os commits `[ai-releaser]` de metadados que compõem a tag.
- O histórico completo abaixo lista os 92 commits de desenvolvimento até `00f6eaa`;
  os commits `[ai-releaser]` posteriores são de documentação de release.
- 12 pull requests concluídos (#1 a #12; #2 fechado sem merge).
- Contribuidores: Alysson Antonio (toinho), Alysson Antonio, SeuNome e
  dependabot[bot], além dos agentes `[AI CTO]`, `[ai-bughunter]`,
  `[ai-revisor]` e `[ai-integration-tester]` executados por `openhands`.

### Validação executada

| Verificação | Comando | Resultado |
| --- | --- | --- |
| Testes | `pytest -q` | 181 passaram, 0 falharam |
| Cobertura | `pytest -q --cov=. --cov-fail-under=85` | 91,48% (piso de 85% atingido) |
| Ruff | `ruff check .` (0.17.8) | todas as verificações passaram |
| mypy | `mypy --ignore-missing-imports Torx_Chat/torx_chat.py Torx_Coder` (2.5.0) | 6 arquivos, sem problemas |
| Bandit | `bandit -r Torx_Chat/torx_chat.py Torx_Coder --severity-level medium` | 0 achados |
| Sintaxe | `python -m compileall -q Torx_Chat/torx_chat.py Torx_Coder` | aprovado |
| Auditoria de dependências | `pip-audit -r requirements.txt` | nenhuma vulnerabilidade conhecida |
| Build do launcher | `gcc -O2 -Wall -Wextra -o TorxApp Run.c` | sem avisos; binário idêntico ao versionado |
| CI no commit da release | nove workflows | 9/9 verdes |

### Commits incluídos (665ef39..00f6eaa)

- `665ef39` — first commit (SeuNome)
- `cd12a0c` — Add AI testing framework with database and UI (Alysson Antonio (toinho))
- `78f4245` — Refatoração: Feito um Modelfile para o Torx e TENTANDO fazer uma central de esecutar (Alysson Antonio)
- `b90d435` — Refatoração: tirar o .C pois não serve e melhorar um pouco o Modelfile (Alysson Antonio)
- `c918603` — a (Alysson Antonio)
- `af674b8` — mudar parametros de processamento e pensatividade (Alysson Antonio)
- `00bc6c1` — refinar modelfile (Alysson Antonio)
- `b2a3580` — refinar modelfile (Alysson Antonio)
- `185e555` — refinar modelfile (Alysson Antonio)
- `14ce6e8` — Update base image version in Modelfile (Alysson Antonio (toinho))
- `8a072c5` — Create README.md for Torx.ai project (Alysson Antonio (toinho))
- `9c02193` — REFATORAÇÃO: eu SIMPLESMENTE FIZ UM AGENTE DE IA. (Alysson Antonio)
- `f07086b` — pequeninas correções no .gitignore (Alysson Antonio)
- `da6501f` — (no commit message) (Alysson Antonio)
- `0f355a4` — refinar o agente (Alysson Antonio)
- `84282ad` — agente v2 (Alysson Antonio)
- `fd8409e` — Introduce Torx-Code as a new AI agent (Alysson Antonio (toinho))
- `918dd8f` — Update README to include Torx-Code details (Alysson Antonio (toinho))
- `ccec7f0` — Update README to include Torx-Code description (Alysson Antonio (toinho))
- `0a2bc70` — Update project tagline to Portuguese (Alysson Antonio (toinho))
- `7223741` — refinada no system do agente (Alysson Antonio)
- `462829b` — Refatoração: mexida rapida na parte do codigo e agora modo hibrido: temos caht e agente. (Alysson Antonio)
- `a11960e` — NOVE workflows pra o repo (Alysson Antonio)
- `e341e0d` — Bump actions/setup-python from 5 to 7 (dependabot[bot])
- `e08b1e4` — Bump github/codeql-action from 3 to 4 (dependabot[bot])
- `69df1ac` — Merge pull request #1 from JustAcoder617-NewAcc/dependabot/github_actions/actions/setup-python-7 (Alysson
  Antonio (toinho))
- `b039937` — Bugs fixes  e MUITA, MUITA, MAS MUIIITA refatoração (Alysson Antonio)
- `1659511` — pquena refinada (Alysson Antonio)
- `ef17fbe` — refatoração minima pra security do user (Alysson Antonio)
- `3591322` — mais refatoração e segurança extra pro user (Alysson Antonio)
- `99e3a52` — refactor no core do agent pra adicionar ferramentas e aumentar segurança (Alysson Antonio)
- `c61266a` — fazer um runner pros torx (Alysson Antonio)
- `26cd810` — boa refatoração, onde não tem ponta solta e ainda melhorar o agente Torx (Alysson Antonio)
- `8144c8b` — Add autofix CI configuration file (Alysson Antonio (toinho))
- `e2cdd22` — Add GitHub Actions workflow for autofix CI (Alysson Antonio (toinho))
- `fca4b69` — Delete .github/autofix.yml (Alysson Antonio (toinho))
- `58e6f1e` — Rápida refactor no agente para dar um modelo própio especializado em programação para o Torx (TODO:
  CORRIGIR BUG DE O AGENTE SOLTAR JSON DE TOOL ALING SOLTO NA RESPOSTA) (Alysson Antonio)
- `664206a` — leve refactor (Alysson Antonio)
- `d958bfb` — restilização em css via textual (Alysson Antonio)
- `b9ca1d9` — Merge pull request #4 from JustAcoder617-NewAcc/dependabot/github_actions/github/codeql-action-4 (Alysson
  Antonio (toinho))
- `d66751a` — Bump actions/checkout from 4 to 7 (dependabot[bot])
- `81848e0` — Merge pull request #3 from JustAcoder617-NewAcc/dependabot/github_actions/actions/checkout-7 (Alysson
  Antonio (toinho))
- `c79690c` — Revise README for Torx-Code details and instructions (Alysson Antonio (toinho))
- `5fc383e` — Add initial license and terms of use for Torx.ai (Alysson Antonio (toinho))
- `2acfe80` — Rename license.txt to license.md (Alysson Antonio (toinho))
- `454192d` — Refactor license.md for better formatting (Alysson Antonio (toinho))
- `ae6baee` — Add security policy for reporting vulnerabilities (Alysson Antonio (toinho))
- `ecb4bf6` — Add contributing guidelines for Torx.ai (Alysson Antonio (toinho))
- `4a07734` — (no commit message) (Alysson Antonio)
- `df1acb1` — adicao e refatoracao do agente (Alysson Antonio)
- `9caf32c` — Update Dependabot configuration for schedules and limits (Alysson Antonio (toinho))
- `d991aaf` — Change Dependabot update schedule to daily (Alysson Antonio (toinho))
- `08a5426` — Add rebase script for Git synchronization (Alysson Antonio (toinho))
- `45a83f7` — [AI CTO] Recover CI and restore agent system prompt (openhands)
- `36f0af8` — [AI CTO] Record CI and publication status (openhands)
- `226ddfd` — Merge pull request #5 from JustAcoder617-NewAcc/ai-cto (Alysson Antonio (toinho))
- `f15021c` — [ai-revisor] docs: sync installation, execution and configuration with implementation (openhands)
- `2d5316b` — Merge pull request #6 from JustAcoder617-NewAcc/ai-reviser (Alysson Antonio (toinho))
- `5988579` — [ai-bughunter] fix: implement missing workspace file tools (openhands)
- `b8ff5c4` — [ai-bughunter] fix: prevent segfault in the Run.c launcher (openhands)
- `1d3aa0a` — [ai-bughunter] fix: rewrite rebase.sh as valid Bash (openhands)
- `a22e879` — [ai-bughunter] fix: exclude protected directories case-insensitively (openhands)
- `d97ed28` — [ai-bughunter] fix: name the documented system prompt variable in error (openhands)
- `952eb4a` — Merge pull request #7 from JustAcoder617-NewAcc/ai-bughunter (Alysson Antonio (toinho))
- `3973b1e` — [ai-bughunter] fix: stop loading the workspace .env into the agent process (openhands)
- `a143fc2` — [ai-bughunter] fix: only nudge when the model promised an action (openhands)
- `d913d49` — [ai-bughunter] fix: keep the source permissions when copying a file (openhands)
- `51bc20a` — [ai-bughunter] fix: accept './' as the workspace root in directory tools (openhands)
- `56296ef` — [ai-bughunter] fix: propagate the child exit status from the launcher (openhands)
- `360404b` — [ai-bughunter] fix: ignore the UTF-8 BOM when checking Python syntax (openhands)
- `f113b28` — Merge remote-tracking branch 'origin/main' into ai-bughunter (openhands)
- `6085ad5` — Merge pull request #8 from JustAcoder617-NewAcc/ai-bughunter (Alysson Antonio (toinho))
- `972f62a` — little fix no rebase.sh (Alysson Antonio)
- `4d0c802` — [ai-integration-tester] test: add cross-module integration tests (openhands)
- `c368755` — [ai-integration-tester] fix: make missing-interpreter test hermetic (openhands)
- `2f1f052` — Merge pull request #9 from JustAcoder617-NewAcc/ai-integration-tester (Alysson Antonio (toinho))
- `032ee0f` — [ai-revisor] docs: document launcher build, PATH requirement and binary drift (openhands)
- `241901d` — [ai-revisor] docs: clarify per-app .env requirements and test-suite assumption (openhands)
- `ee99e8c` — [AI CTO] Rebuild TorxApp from Run.c and assert the artifact matches the source (openhands)
- `c25114f` — [AI CTO] Add context budgets to Torx-Code and Torx-Chat (openhands)
- `59a0be1` — [AI CTO] Update CTO plan, status, backlog and decisions for run 2 (openhands)
- `f1b5ff8` — [AI CTO] Record publication status and PR #11 in CTO/STATUS.md (openhands)
- `2fc1352` — Clarify TorxApp binary status and recompilation steps (Alysson Antonio (toinho))
- `59be529` — Merge pull request #10 from JustAcoder617-NewAcc/ai-reviser (Alysson Antonio (toinho))
- `081ba99` — Merge branch 'main' into ai-cto (Alysson Antonio (toinho))
- `40c182d` — Merge pull request #11 from JustAcoder617-NewAcc/ai-cto (Alysson Antonio (toinho))
- `d70b829` — [AI CTO] Retry transient model failures and stop repeated tool calls (openhands)
- `f589a2b` — [AI CTO] Document agent settings and harden CI (coverage floor, pinned ruff/mypy) (openhands)
- `1b258ea` — [AI CTO] Update CTO plan, status, backlog and decisions for run 3 (openhands)
- `ba41b6a` — [AI CTO] Record PR #12 publication status in CTO/STATUS.md (openhands)
- `a813aaf` — [AI CTO] Drop stale commit reference from CTO publication status (openhands)
- `00f6eaa` — Merge pull request #12 from JustAcoder617-NewAcc/ai-cto (Alysson Antonio (toinho))
