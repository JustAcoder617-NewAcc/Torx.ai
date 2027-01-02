# AGENTS.md

Context for automated agents working on Torx.ai. Keep it short and factual.

## Layout

- `Torx_Chat/torx_chat.py` — Torx-Chat: streaming Ollama client and TUI.
- `Torx_Coder/core.py` — `AgentCore`: model requests, tool-call loop, context budget.
- `Torx_Coder/tools.py` — tool dispatch; `Torx_Coder/workspace.py` — all file access.
- `Torx_Coder/torx_coder.py` — Torx-Code TUI.
- `Torx_Configs/` — Ollama Modelfiles (not Python; never pass them to Python linters).
- `Run.c` — launcher; `TorxApp` is its compiled artifact, committed on purpose.
- `tests/` — pytest suite; `CTO/` — engineering log (plan, status, backlog, decisions).

## Commands

```bash
pytest -q                                  # full suite
pytest -q --cov=. --cov-fail-under=85      # coverage floor used in CI
ruff check .
mypy --ignore-missing-imports Torx_Chat/torx_chat.py Torx_Coder
bandit -r Torx_Chat/torx_chat.py Torx_Coder --severity-level medium
vulture Torx_Chat Torx_Coder tests --min-confidence 90
npx markdownlint-cli2 "**/*.md"
pymarkdown -c .pymarkdown.json scan --recurse "**/*.md"
yamllint -c <config from actions-linter.yml> .github/workflows/
actionlint                                 # install shellcheck too: CI runs it
mutmut run                                 # configuration lives in setup.cfg
python -m build && twine check dist/*
```

## Gotchas

- `mutmut run` leaves `mutants/` behind. `pytest` then fails with "import file
  mismatch" because the copied tests have the same basenames. Remove `mutants/` and
  `.mutmut-cache` before running pytest again.
- The tests import the package by name (`Torx_Coder.core`). Do not add `Torx_Coder/`
  itself to `sys.path`: mutation testing copies the sources into `mutants/` and the flat
  imports would resolve to the unmutated originals.
- CI runs actionlint **with shellcheck**. Group repeated
  `echo … >> "$GITHUB_STEP_SUMMARY"` lines in `{ … } >> "$GITHUB_STEP_SUMMARY"`, or
  shellcheck SC2129 fails the job.
- Every `uses:` in `.github/workflows/` is pinned to a commit SHA with a `# vN`
  comment. Keep both halves in sync; dependabot proposes updates with a 7-day cooldown.
- Markdown is linted at 120 columns by markdownlint and pymarkdown. Fenced blocks need
  a blank line before and after.
- Rebuild `TorxApp` after changing `Run.c`: `gcc -O2 -Wall -Wextra -o TorxApp Run.c`.
  `tests/test_integration.py` fails if the committed binary drifts from the source.
- `Torx_Coder/core.py` and `Torx_Coder/torx_coder.py` take **every** AI setting from the
  root `.env` (`LLM_*`/`AGENT_*`/`OLLAMA_*`/`TEMPERATURE`/`MAX_ITERATIONS`); nothing has a
  default in code. `load_config()` raises `ConfigError` when the file or any required
  variable is missing, so a change that reintroduces a default is a regression.
  `tests/conftest.py` provides a temporary `.env` (`torx_env`) plus `write_env()`.
- The retry policy is the one exception to the rule above: `AgentCore.MAX_RETRIES` (2) and
  `AgentCore.RETRY_BACKOFF_SECONDS` (1.0) are class constants, not `.env` variables. They
  are constructor arguments only so tests can override them.
- `web_search` is the only tool that leaves the workspace: it calls an external search
  service through the `ddgs` package (declared in `requirements.txt` and
  `pyproject.toml`). Every file tool still goes through `Torx_Coder/workspace.py`, and
  `run_python` is deliberately not declared to the model.
- The Torx-Code agent sends no system message: the model's Modelfile `SYSTEM` is used.
  `AgentCore.messages` starts empty and `reset()` clears it.
- `CHAT_NUM_CTX` must stay aligned with the `num_ctx` parameter of the chat Modelfile;
  the chat history budget is derived from it (`num_ctx * 3 chars/token * 75%`).
  `tests/test_integration.py` fails if that default drifts from its Modelfile or from
  `.env.example`. The agent window comes from `OLLAMA_NUM_CTX` in the `.env`.
- `AgentCore.chat()` removes the whole turn from the history when the task fails, and it
  finds the turn by message identity because context trimming shifts the indexes. Any new
  early `return`/`raise` inside `_run_task()` must keep that invariant.
- Tool results come in two languages: `Torx_Coder/tools.py` answers in English
  (`Error: ...`) and `Torx_Coder/workspace.py` in Portuguese (`Erro: ...`).
  `AgentCore._ERROR_RESULT_PREFIXES` must keep recognizing both, otherwise a failed tool
  is reported as `tool_end` instead of `tool_error`. `tests/test_ecosystem_contracts.py`
  fails if a tool error stops matching that prefix.
- `web_search` imports `ddgs` lazily, so the agent still works where the package is
  missing (it answers with an error). Tests must never touch the network: the `fake_ddgs`
  fixture in `tests/test_tools.py` replaces the module in `sys.modules`. `ddgs` must stay
  in **both** `requirements.txt` and the `pyproject.toml` dependencies.
- Every tool declared in `AgentCore.tool_definitions` must also appear in `README.md` and
  in the `SYSTEM` of `Torx_Configs/Torx_Coder_Configs`; a contract test enforces it.
- The suite is red on `main` (`4c9634f`): 22 tests in `tests/test_tools.py` and
  `tests/test_agent_core.py` still expect the Portuguese `Erro: …` strings and the
  previous 20-tool list, while `Torx_Coder/tools.py` now returns English `Error: …`
  messages and `web_search` was added to `AgentCore.tool_definitions`. That drift is a
  code/test fix, not a documentation one.
- Work on `ai-cto` only, commit with the `[AI CTO]` prefix, deliver through a pull
  request to `main`. Never push to `main`.
