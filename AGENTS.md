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
- `AGENT_NUM_CTX` and `CHAT_NUM_CTX` must stay aligned with the `num_ctx` parameter of the
  Modelfile each application uses; both context budgets are derived from them
  (`num_ctx * 3 chars/token * 75%`). `tests/test_integration.py` fails if either default
  drifts from its Modelfile or from `.env.example`.
- `AgentCore.chat()` removes the whole turn from the history when the task fails, and it
  finds the turn by message identity because context trimming shifts the indexes. Any new
  early `return`/`raise` inside `_run_task()` must keep that invariant.
- Work on `ai-cto` only, commit with the `[AI CTO]` prefix, deliver through a pull
  request to `main`. Never push to `main`.
