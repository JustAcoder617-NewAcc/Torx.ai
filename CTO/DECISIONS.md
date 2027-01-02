# Torx.ai — CTO Decisions

## 2026-12-30 — CI recovery and agent-core restoration

### D1. Remove `hashlib` and `difflib` from `requirements.txt`

- Decision: delete both entries.
- Rationale: they are Python standard-library modules, not installable distributions.
  Keeping them makes `pip install -r requirements.txt` fail with
  `No matching distribution found for hashlib`, which cascaded into failures for
  pytest, mypy, Coverage and Dependency Audit.
- Alternative rejected: pin a shim package or add `--no-deps`. That would mask the
  real error and add supply-chain risk.

### D2. Fix code, not CI configuration

- Decision: repair Ruff/mypy/test failures in source rather than loosening rules.
- Rationale: the task requires preserving passing checks and quality gates. No workflow,
  threshold, test or security rule was weakened.

### D3. Restore the agent system prompt and initialization

- Decision: re-introduce `AgentCore.DEFAULT_SYSTEM_PROMPT`, initialize `messages` with
  a system message, make `reset()` keep that message, and load `AGENT_SYSTEM_PROMPT`
  in `TorxApp`.
- Rationale: commit `58e6f1e` removed these during a refactor, leaving the agent with
  no system prompt at all — a serious correctness/reliability regression for Torx-Code.
  The tests encode the intended behavior; the code had drifted.
- Compatibility: the toolset expansion (10 → 20 tools) is intentional (matches
  `tools.py` and `Torx_Coder_Configs`). We kept all 20 tools and updated the test's
  exact-match list accordingly rather than removing functionality.

### D4. Preserve UI event ordering with `call_from_thread`

- Decision: replace `post_message(AgentProgress(...))` with
  `call_from_thread(self.log_agent_event, event)` for cross-thread events.
- Rationale: queued messages could be drained after `on_input_submitted` resumed,
  logging the final answer before intermediate progress. Applying the log synchronously
  on the UI loop guarantees ordering. Removed the now-unused `AgentProgress` message and
  `Message` import.
- Guard: keep the UI-thread fast path and wrap the cross-thread call in `try/except
  RuntimeError` to tolerate shutdown races.

### D5. Model default and env fallback

- Decision: `AGENT_MODEL` first, then `LLM_MODEL`, then `qwen2.5-coder:3b`.
- Rationale: restores constructibility without a `.env` (used by tests and first-run
  users) and keeps backward compatibility with the older `LLM_MODEL` variable.

## 2026-12-31 — Context budgets and launcher artifact

### D6. Rebuild and commit `TorxApp` from `Run.c`

- Decision: rebuild the tracked launcher binary (`gcc -O2 -o TorxApp Run.c`) and turn the
  two `xfail` integration tests into real assertions, plus a new test that compares the
  committed binary against a fresh build of the source.
- Rationale: the committed ELF was built before the `Run.c` fixes, so it swallowed the
  child exit status (`256` truncated to 8 bits became success). `./TorxApp 1` reported
  success even when Torx-Chat failed. The tests encoded the correct behavior and were
  parked as expected failures; keeping them parked hides a real defect in the artifact
  users download.
- Compatibility: the rebuilt binary only requires `GLIBC_2.7` (the stale one required
  `GLIBC_2.34`), so it is more portable, not less.
- Consequence: `Run.c` and `TorxApp` must stay in sync. The new test fails if the binary
  is not recompiled after a source change.

### D7. Budget the Torx-Code history by characters, compacting before dropping

- Decision: add `AgentCore.apply_context_budget()` with `MAX_CONTEXT_CHARS` (default
  60000, override `AGENT_MAX_CONTEXT_CHARS`). Two stages: (1) replace old tool results
  with a short marker, keeping the last `KEEP_RECENT_TOOL_RESULTS` intact; (2) only if
  still over budget, delete the oldest user turns.
- Rationale: the agent loop appended every assistant message, every tool call and every
  tool result forever. Long tasks overflowed the model window and failed at the HTTP
  layer with an opaque Ollama error. Compaction first preserves the conversation
  structure (an assistant tool call always keeps a tool message), which is what Ollama
  templates expect; deleting messages first could orphan tool results.
- Never drop the current turn: the in-flight tool results are what the model needs.
- Alternatives rejected: (a) sliding window only — destroys tool/result pairing;
  (b) truncate the whole prompt at request time — loses the system prompt ordering and is
  invisible to the agent.

### D8. Locate the temporary nudge message by identity, not by index

- Decision: keep a reference to the nudge message and delete it with
  `_discard_message()` instead of storing `len(self.messages) - 1`.
- Rationale: `apply_context_budget()` can delete messages from the front of the history,
  which shifts every index. The old index-based deletion would then remove an unrelated
  message (or raise `IndexError`) on the following iteration. The regression test
  `test_nudge_instruction_is_removed_even_after_context_trimming` fails with the old
  index-based code.

### D9. Same budget for Torx-Chat, with a different strategy

- Decision: `TorxChatApp.trim_history()` drops the oldest exchanges when the conversation
  exceeds `CHAT_MAX_CONTEXT_CHARS` (default 24000), always keeping the current question
  and never leaving a reply without its question.
- Rationale: the chatbot had no limit at all; long conversations would eventually fail
  with an HTTP error instead of degrading gracefully. The chat has no tool messages, so
  simple turn removal is enough — no compaction stage is needed.
- The system prompt is counted in the budget because it is re-sent on every request.

## 2026-12-31 (run 3) — Retentativas e proteção contra loops

### D10. Repetir apenas falhas temporárias, com espera exponencial

- Decision: `AgentCore.request_model()` repete a requisição até `AGENT_MAX_RETRIES` vezes
  (padrão 2, ou seja, 3 tentativas) esperando `AGENT_RETRY_BACKOFF * 2^(n-1)` segundos.
  São repetidos: `requests.ConnectionError`, `requests.Timeout`, HTTP 408/429/500/502/503/504
  e corpo que não é JSON (truncado ou página de erro de um proxy).
- Rationale: o Ollama é local e falha de formas transitórias (modelo carregando na
  memória, servidor reiniciando, requisição recusada enquanto sobe). Antes, o primeiro erro
  propagava e destruía uma tarefa que já tinha várias ferramentas executadas com sucesso.
- O que NÃO é repetido: qualquer outro 4xx (por exemplo `404` de modelo inexistente) e
  payload JSON válido com `error` do servidor. Repetir esses casos só aumenta a espera do
  usuário sem chance real de sucesso.
- Alternativa rejeitada: repetir também erros 4xx. Isso transformaria erro de configuração
  (modelo errado) em três timeouts silenciosos antes da mensagem clara.
- O contador `model_request_retries` fica no agente para diagnóstico e testes.

### D11. Limitar chamadas de ferramenta idênticas em vez de só confiar no limite de iterações

- Decision: assinatura `(tool_name, argumentos JSON com chaves ordenadas)`; a mesma
  assinatura consecutiva é executada no máximo `MAX_IDENTICAL_TOOL_CALLS - 1 = 2` vezes. Na
  terceira, e nas seguintes, o agente devolve ao modelo um `Erro: chamada idêntica ...` em
  vez de executar; após `MAX_LOOP_CORRECTIONS = 2` correções ignoradas, a tarefa termina
  com a mensagem "Loop de ferramentas detectado".
- Rationale: modelos pequenos como qwen2.5-coder:3b repetem a mesma chamada até gastar
  todas as iterações, e o usuário recebe apenas "Limite de iterações atingido" sem saber
  por quê. A correção explícita dá uma chance real de o modelo mudar de estratégia, e o
  encerramento deixa claro o motivo.
- A ordem dos argumentos é normalizada (`sort_keys=True`) para não executar de novo a mesma
  chamada só porque o modelo serializou as chaves em outra ordem.
- O caminho de encerramento sempre registra uma resposta de ferramenta para o último
  `tool_call` do assistente; sem isso o histórico ficaria inválido para a próxima requisição.
- Alternativas rejeitadas: (a) contar chamadas iguais em toda a execução em vez de
  consecutivas — um agente que relê o mesmo arquivo após um erro legítimo seria punido;
  (b) abortar na terceira chamada sem avisar o modelo — perde a chance de recuperação.

### D12. Piso de cobertura e versões fixas no CI

- Decision: `--cov-fail-under=85` na workflow de Coverage e versões fixas de `ruff`
  (0.17.8) e `mypy` (2.5.0).
- Rationale: a suíte está estável em 91%, então o piso impede regressão silenciosa sem
  exigir cobertura de código de UI. As versões fixas evitam que uma nova release de lint
  quebre o CI sem nenhuma alteração de código no repositório.
- Nenhum limite existente foi reduzido e nenhuma regra foi afrouxada.

## 2026-12-31 — CI recovery, run 4

### D13. Fix each failing workflow from its own job log, not from the task brief

- Decision: read the failed job log for all six failing workflows before editing
  anything.
- Rationale: the brief listed pytest, Ruff, mypy, Coverage and Dependency Audit, which
  already pass on `main`. Building on that premise would have meant "fixing" green
  checks. The real failures were Build & Package Validation, Dead Code Detection,
  Documentation Quality Check, GitHub Actions Workflow Linter, Mutation Testing and
  Semgrep — each with a different root cause.

### D14. Add real packaging metadata instead of a fake `setup.py`

- Decision: add `pyproject.toml` with the setuptools backend and `dynamic = ["version"]`
  reading `VERSION`; add the missing `Torx_Chat/__init__.py`.
- Rationale: `python -m build` refuses to build a directory with neither `pyproject.toml`
  nor `setup.py`. A `setup.py` shim would have hidden the real gap and kept package
  metadata unmaintained.
- Rejected: declaring an SPDX license. `license.md` states the license is not published,
  so any identifier would be a false claim. `license-files` ships the real file.
- Rejected: packaging `Torx_Configs`. It holds two Modelfiles used only by the
  integration tests, not importable code.

### D15. `# noqa: N999` for `Torx_Chat/__init__.py`

- Decision: keep the non-PEP8 package name and suppress N999 with the same comment
  already used by `Torx_Coder/__init__.py`.
- Rationale: renaming either package would break `Run.c` (`python3 -m Torx_Coder...`),
  the pinned launcher and every documented command.

### D16. Scope vulture to Python sources

- Decision: scan `Torx_Chat Torx_Coder tests`, not `Torx_Configs TorxApp`.
- Rationale: vulture parses Python; a directory of Modelfiles and an ELF binary made the
  scan fail. The confidence threshold (90) is unchanged, and `tests` is now included so
  dead fixtures and helpers are also caught.

### D17. Configure mutmut in `setup.cfg` and keep a focused test selection

- Decision: move all mutmut options to `[mutmut]` and run plain `mutmut run`; the test
  selection stays `tests/test_agent_core.py` with `mutate_only_covered_lines`.
- Rationale: mutmut 3 removed `--paths-to-mutate`. A full 1884-mutant run takes ~2
  minutes locally with the focused selection (15.86 mutations/second); running all 181
  tests per mutant does not fit a GitHub job budget. The job timeout was raised to 45
  minutes for headroom.
- Trade-off, recorded as a limitation: mutants exercised only by `test_tools.py` or
  `test_integration.py` are not evaluated today. Widening is a backlog item, and a
  score gate only makes sense after that.

### D18. One line-length policy expressed identically in both Markdown linters

- Decision: `.markdownlint-cli2.yaml` and `.pymarkdown.json` both use 120 columns and both
  exempt code blocks, tables and headings. MD013 is left enabled in markdownlint and
  disabled in pymarkdown.
- Rationale: two linters checking the same rule with different defaults is a
  configuration bug, not a quality gate. Fixing the documents to satisfy both at their
  default 80 columns would have fragmented long Portuguese prose and broken inline code
  spans; instead the long lines were rewrapped at 120 and verified to be identical after
  whitespace normalisation.
- Why pymarkdown gives up MD013: its `tables`/`table_line_length` options are read but the
  fast path compares against the *minimum* configured length, so a table exemption cannot
  take effect. MD013 is still enforced at 120 over the same files by markdownlint.

### D19. Fix the documentation structure rather than disabling the rules

- Decision: repair duplicate H1s, heading-level jumps, list/fence/blockquote spacing and
  emphasis-as-heading in `SECURITY.md`, `license.md` and `README.md`.
- Rationale: these were genuine rendering defects (GitHub shows multiple top-level
  sections as one document with several titles). Suppressing MD025/MD001 would have hidden
  them.

### D20. Allow `on` as a truthy value instead of rewriting every trigger

- Decision: add `truthy: {allowed-values: ["true","false","on"], check-keys: false}` to
  the yamllint configuration in `actions-linter.yml`.
- Rationale: `on:` is correct GitHub Actions syntax; YAML 1.1 reads it as the boolean
  `true`. Quoting every trigger would be cosmetic churn on 20 workflow files.

### D21. Replace deprecated `fail_on_error` and grant `checks: write`

- Decision: use `fail_level: error` and add `checks: write` to the job permissions.
- Rationale: actionlint flagged `fail_on_error` as deprecated, and the `github-check`
  reporter cannot publish results with a read-only token. The rest of the workflow keeps
  `contents: read`; the extra scope is limited to this job.

### D22. Pin every action to a commit SHA and let dependabot keep them current

- Decision: replace all 42 mutable tags with full SHAs plus a `# vN` comment; add
  `cooldown: default-days: 7` to both dependabot ecosystems.
- Rationale: a mutable tag lets an upstream compromise change what runs in CI without any
  change in this repository. The tag comment keeps the diff readable.
- Consequence: the SHA and the comment must be updated together; this is documented in
  the backlog and in `CTO/STATUS.md`.

### D23. `fgets` instead of suppressing the `scanf` finding

- Decision: read the menu choice with `fgets` plus `strcspn` newline trimming, and rebuild
  the committed `TorxApp`.
- Rationale: `scanf("%15s", …)` was not a real overflow, but `fgets` is the better
  primitive for line-oriented interactive input and removes the finding without a
  `nosemgrep` comment. `tests/test_integration.py` compares the committed binary with a
  clean build of `Run.c`, so the rebuild was mandatory.

### D24. Send `num_ctx` explicitly and derive the context budget from it

- Decision: `AgentCore` sends `num_ctx` in `options` on every `/api/chat` request
  (`AGENT_NUM_CTX`, default 4096) and derives the default
  `AGENT_MAX_CONTEXT_CHARS` from it (`num_ctx × 3 × 0.75` = 9216).
- Rationale: without `num_ctx` the server picks the model default (up to 32768) or
  truncates the prompt on its own; either way the agent's 60000-character budget was
  never real, and long tasks lost their instructions silently. A default of 4096 keeps
  the KV cache small on the 8 GB machines this project targets; users with more memory
  raise `AGENT_NUM_CTX` and the budget follows. An explicit
  `AGENT_MAX_CONTEXT_CHARS` still wins, so nothing that worked before is blocked.

### D25. Import the package by name in tests instead of adding `Torx_Coder/` to `sys.path`

- Decision: `tests/conftest.py` only puts the repository root on `sys.path`; tests use
  `Torx_Coder.core`, `Torx_Coder.workspace`, and so on.
- Rationale: mutation testing copies the sources into `mutants/` and runs the tests
  there. With `Torx_Coder/` itself on `sys.path`, `import core` resolved to the
  unmutated copy (or failed), so every mutant either survived or aborted the run. The
  package-qualified imports make the mutated tree the one that is actually imported.

### D26. Answer a failed `edit_file` with the closest matching lines

- Decision: when `old_string` is not found, the error message includes the closest
  matching lines and their line number, computed with
  `difflib.SequenceMatcher.find_longest_match` and bounded to a 200k-character scan, a
  4k-character pattern and a 400-character snippet.
- Rationale: a mis-copied `old_string` is the most common tool failure of the agent, and
  a bare "not found" leaves the model retrying the same text. The hint turns the failure
  into a correction. The bounds keep a large file from making an error path expensive.

### D27. Group `GITHUB_STEP_SUMMARY` echoes instead of suppressing SC2129

- Decision: every summary step writes through one `{ ... } >> "$GITHUB_STEP_SUMMARY"`
  block.
- Rationale: CI runs actionlint with shellcheck, and `SC2129` is raised per step, not per
  file. Grouping is the form shellcheck itself recommends, keeps the number of file
  opens to one, and needs no suppression comment. `actionlint` must be run with
  shellcheck installed locally, otherwise this gate looks green when it is not.

### D28. Keep an `AGENTS.md` next to the CTO log

- Decision: add `AGENTS.md` at the repository root with the gate commands and the
  operational traps of this repo.
- Rationale: the expensive mistakes of that run were environmental (`mutants/` breaking
  `pytest` collection, actionlint without shellcheck), not conceptual. They belong where
  the next agent looks first.

### D29. Derive the Torx-Chat history budget from the requested window

- Decision: `TorxChatApp` sends `num_ctx` (`CHAT_NUM_CTX`, default 2048 - the value of the
  `Torx_Configs` Modelfile) in every request and derives the default conversation budget
  from it (`num_ctx` x 3 characters per token x 75% = 4608 characters). An explicit
  `CHAT_MAX_CONTEXT_CHARS` still wins.
- Rationale: the chat trimmed the conversation to 24000 characters while the shipped
  model declares a 2048-token window (`Torx_Configs`), so the app believed it had a
  budget roughly four times larger than the window and the server trimmed the prompt on
  its own. Sending no `num_ctx` also let the window depend on the model file instead of on
  the app. Both applications now configure the window the same way, and a test keeps each
  default aligned with its Modelfile.

### D30. A failed task leaves no turn in the agent history

- Decision: `AgentCore.chat()` finds the turn by message identity and deletes it
  (`_rollback_turn`) when `_run_task()` raises. Torx-Chat already rolled back a failed
  request; the agent did not.
- Rationale: an orphan user message - often followed by tool calls with no conclusion -
  made the next request carry an unanswered task, so the model could answer both requests
  in one turn, and the dead turn consumed context budget until trimming dropped it. The
  deletion is by identity because `apply_context_budget()` can remove older turns while
  the request runs, which invalidates indexes.

## 2027-01-02 — Run 7: CI recovery after the English translation of the tools

### D31. Update the tests to the English tool contract instead of reverting the translation

- Decision: keep the English messages introduced by `4c9634f` in `Torx_Coder/tools.py`
  and update the 22 failing assertions to them.
- Rationale: the translation was a deliberate, complete change by the maintainer (every
  user-visible string in the file was translated and a new tool was added in English).
  Reverting it would undo intentional work and take the tool output back to a language the
  maintainer moved away from. The tests were the stale side of the contract.
- Where the assertion was only about prose, it was rewritten to be language-neutral
  (`Error: Tool move_file:` plus the missing path) instead of asserting Portuguese text
  that the workspace still emits — those tests now check the error, not the wording.

### D32. Recognize both error prefixes instead of picking one

- Decision: `AgentCore._ERROR_RESULT_PREFIXES = ("erro:", "error:")`, matched by
  `_is_error_result()`.
- Rationale: the tool layer is bilingual by construction — `tools.py` answers in English,
  `workspace.py` in Portuguese — and a single-prefix check silently downgraded every tool
  failure to a `tool_end` event after `4c9634f`. This is the same reasoning the repo already
  applies to `_ACTION_PROMISE_HINTS`, which matches Portuguese and English prompts.
- Rejected alternative: force one language now. It is the right end state, but it touches
  ~35 workspace messages and their assertions, and mixing that rewrite into a CI-recovery
  change makes both harder to review. It is a P2 backlog item with its own PR.
- Guard: `tests/test_ecosystem_contracts.py` now fails if a tool error stops matching the
  prefix the agent classifies, and if a success starts matching it.

### D33. Keep `# noqa: BLE001` at the tool boundary, do not narrow the contract

- Decision: the catch-all in `Tools.execute()` stays, annotated with `# noqa: BLE001` and a
  reason, and it now includes the exception class name in the message. The catch-all in
  `web_search()` stays for the same reason.
- Rationale: a tool must never raise into the agent loop — an exception there aborts a
  multi-step task. `core.py` already uses this exact convention at the tool-call site, so
  the suppression documents an intentional boundary rather than hiding a mistake. The
  message gained `type(error).__name__` so a genuine bug is still diagnosable.

### D34. Drop the hardcoded `1.1.1.1:443` reachability probe from `web_search`

- Decision: delete the socket probe; rely on the exceptions the search client raises.
- Rationale: it hard-coded a third-party resolver address, added up to 3 s of latency to
  every search, and reported "no internet" on networks that block Cloudflare while
  allowing the search backend. `ConnectionError`/`OSError` (which includes
  `socket.gaierror`) plus the `ddgs` exception hierarchy already classify the failure
  better, and the tool now answers with a specific error for each case.
- Also in the same change: lazy `ddgs` import (the agent must work without the package),
  `isinstance`-based `max_results` validation that rejects booleans, and a 300-character
  clip on each description so one search cannot consume the agent's context budget.
