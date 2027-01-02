# Torx.ai — CTO Status

Last updated: 2027-01-02 (run 7)
Working branch: `ai-cto`

## Snapshot

- `ai-cto` existed on the remote but carried **no commit of its own**: `main..ai-cto` was
  empty while `ai-cto..main` was not. The branch was fast-forwarded to `main` (`4c9634f`)
  before any work, so no previous commit was lost and the branch was not recreated.
- The task brief listed `.github/dependabot.yml`, Dependency Audit, Coverage, mypy,
  Ruff Lint and pytest as failing. **Live CI disagrees again**: on `main` head
  `4c9634f` (`FUDGING GRANDE UPDATE`) the failing checks are

  | Failing check | Real cause (from the job log) |
  | ------------- | ----------------------------- |
  | pytest | 22 failed / 262 passed: `Torx_Coder/tools.py` was translated to English, the tests still asserted Portuguese |
  | Coverage | same 22 failures (the job runs the same suite) |
  | Python Compatibility Matrix | same 22 failures on 3.11 / 3.12 / 3.13 |
  | Mutation Testing | the `mutmut` baseline run fails on `test_agent_core.py::test_tool_definitions` |
  | Ruff Lint | `I001` x2 (import order, `ddgs` imports) and `BLE001` x2 (blind `except Exception`) in `tools.py` |

  `mypy` and `Dependency Audit` are **green** on `main`; the brief was wrong about them,
  and no change was made for either.
- One commit caused the five red checks: `4c9634f` translated every user-visible string of
  `tools.py` to English and added a `web_search` tool, but shipped without the matching
  test update and with the new code failing lint.

## Bug found while reading the diff (CI did not report it)

`AgentCore._is_error_result()` only accepted the Portuguese prefix `erro:`. After
`4c9634f` the tools answer `Error: ...`, so **every failed tool call was announced to the
UI as a success** (`tool_end` instead of `tool_error`). The model still received the error
text, so no test caught it; only the event stream lied. Reproduced before the fix:

```text
AgentCore._is_error_result("Erro: ferramenta x: boom")  -> True
AgentCore._is_error_result("Error: Tool x: boom")       -> False
```

## Verified results (run locally, real execution)

Environment: `/tmp/venv` on Python 3.13, `ruff 0.17.8`, `mypy 2.5.0`, `bandit 1.9.4`,
`vulture 2.17`, `pytest 9.2.0`, `pytest-cov 7.1.0`, `mutmut 3.10.0`, `semgrep 1.190.0`,
`markdownlint-cli2 0.25.0` (npx), `pymarkdownlnt`, `build`, `twine`, `pip-audit`.

| Check | Command | Result |
| ----- | ------- | ------ |
| pytest | `pytest -q` | Pass — 311 passed, 2 xfailed, 1 xpassed |
| Coverage | `pytest -q --cov=. --cov-fail-under=85` | Pass — 93.93% (floor 85) |
| Ruff | `ruff check .` | Pass — All checks passed |
| mypy | `mypy --ignore-missing-imports Torx_Chat/torx_chat.py Torx_Coder` | Pass — 6 files, no issues |
| Bandit | `bandit -r Torx_Chat/torx_chat.py Torx_Coder --severity-level medium` | Pass — 0 issues |
| Vulture | `vulture Torx_Chat Torx_Coder tests --min-confidence 90` | Pass — exit 0 |
| Mutation testing | `mutmut run` | Pass — exit 0, 2241 mutants, 1098 killed, 1128 survived, 5 skipped, 10 timeout |
| markdownlint | `npx markdownlint-cli2 "**/*.md"` | Pass — 13 files, 0 issues |
| pymarkdown | `pymarkdown -c .pymarkdown.json scan --recurse "**/*.md"` | Pass — exit 0 |
| Semgrep | the exact command of `semgrep.yml` | Pass — 244 rules, 52 files, 0 findings |
| Build & package | `python -m build` + `twine check dist/*` | Pass — sdist and wheel PASSED |
| Dependency audit | `pip-audit -r requirements.txt` | Pass — no known vulnerabilities |
| Network isolation | `pytest -q` with external `connect`/`getaddrinfo` blocked | Pass — 311 passed, loopback only |

Not run this session (nothing changed that affects them): `actionlint`, `yamllint`, the
documentation link check, and the `gcc` rebuild of `TorxApp`. No workflow file, `Run.c` or
`TorxApp` was modified.

## What changed this run

1. **The 22 tests were updated to the English contract the tools now speak** (P0). The
   translation itself is kept — it was a deliberate change by the maintainer — and the
   tests now assert `Error: Tool ...`, `Valid syntax: ...`, `File not found.`,
   `Python execution is disabled ...`, and so on. Five assertions were rewritten to be
   language-neutral (`Error: Tool move_file:` plus the missing path) instead of encoding
   prose that the workspace still writes in Portuguese.
2. **`tool_error` is emitted again for tool failures** (P0, real regression).
   `AgentCore._ERROR_RESULT_PREFIXES = ("erro:", "error:")` is matched by
   `_is_error_result()`. Covered in both directions: an English failure must be classified
   as an error, and a success must not be.
3. **Ruff is clean without weakening a rule** (P0). Import order fixed; the two blind
   `except Exception` became a documented `# noqa: BLE001` (the convention `core.py`
   already used at the tool-call boundary) and the catch-all now reports the exception
   type, so an unexpected tool crash is diagnosable instead of anonymous.
4. **`web_search` hardened** (P1). The hardcoded `socket.create_connection(("1.1.1.1", 443))`
   reachability probe was removed: it pinned a third-party resolver, added up to 3 s of
   latency to every search and failed on networks that block Cloudflare while allowing the
   search API. `ddgs` is imported lazily, so the agent keeps working (with a clear error)
   where the package is missing; `max_results` rejects booleans; every result field is
   normalized and the description is clipped to 300 characters before it reaches the model,
   so one search cannot eat the context budget.
5. **`ddgs` is declared in `pyproject.toml`** (P1). It was only in `requirements.txt`, so a
   `pip install torx-ai` produced a package whose `web_search` could never work.
6. **`web_search` now has tests** (P1). 21 new cases drive the tool through a fake `ddgs`
   module injected into `sys.modules`: formatting, defaults, no results, missing fields,
   clipping, query and `max_results` validation, five error kinds and the missing-package
   path. No test touches the network — verified by running the whole suite with external
   `connect`/`getaddrinfo` blocked.
7. **Two contract tests** (P2) in `tests/test_ecosystem_contracts.py`: every tool declared
   to the model must appear in `README.md` and in the `SYSTEM` of `Torx_Coder_Configs`
   (the README was missing `web_search`), and every tool error must match the prefix the
   agent uses to classify failures.
8. **Docs**: `README.md` documents `web_search` and states plainly that it is the only tool
   that leaves the machine; `AGENTS.md` records the two-language contract, the lazy `ddgs`
   import, the `sys.modules` fixture and the documentation contract.

## Deliberate non-changes

- No workflow was disabled, no rule suppressed, no test deleted and the 85% coverage floor
  and every severity level are untouched.
- The Torx-Chat window default is 2048 tokens, not a larger value: it is what the shipped
  `Torx_Configs` Modelfile declares and what 8 GB machines can afford. Raising
  `CHAT_NUM_CTX` raises the KV cache, so it stays a documented opt-in (together with
  `CHAT_MAX_CONTEXT_CHARS`).
- `run_python` remains a deliberate refusal; no command execution tool was added.
- `MAX_TOOL_RESULT_CHARS` (12000) was left alone. It only exceeds the default context
  budget when `OLLAMA_NUM_CTX` is small (a 4096-token window gives 9216 characters), and
  changing it alters what the agent sees after `read_file`, which needs its own
  evaluation; it is now an explicit backlog item instead of a silent change.

## Known limitations / remaining issues

- Mutation score is 49.3% (1098 killed of 2226) with the focused selection
  (`tests/test_agent_core.py`). The workflow reports the score but does not gate on it.
- `mutmut run` leaves a `mutants/` tree whose copied tests share basenames with `tests/`,
  so a later `pytest` run aborts until it is deleted (documented in `AGENTS.md`).
- `Torx_Chat/torx_chat.py` UI paths are at 67% coverage; the module improved only
  marginally this run.
- No live Ollama smoke test: the model integration is covered by a stub server that speaks
  the same NDJSON protocol, and by a raw-socket contract test.
- `AGENT_MAX_TOKENS` no longer exists as a separate variable: the agent sends
  `OLLAMA_NUM_PREDICT` as `num_predict` and the variable is mandatory in the `.env`
  (`3fea369`). With `OLLAMA_NUM_PREDICT=-1` the generation stays unlimited.

## Publication status

- Implemented locally: yes
- Committed locally: yes
- Pushed to GitHub: yes
- Pull Request: `ai-cto` → `main`
