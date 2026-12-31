# Torx.ai — CTO Status

Last updated: 2026-12-31 (run 4)
Working branch: `ai-cto`

## Snapshot

- `ai-cto` was checked out and fast-forwarded to `origin/main` (`c5c6780`); no previous
  work was lost and no branch was recreated.
- The task brief reported pytest, Ruff, mypy, Coverage and Dependency Audit as failing.
  The live state on `main` was different: those five already pass (recovered in run 1,
  PR #5). Six other workflows were failing on `main` and are the real subject of this
  run:

  | Workflow | Real cause in the job log |
  | -------- | ------------------------- |
  | Build & Package Validation | `python -m build` → "no pyproject.toml or setup.py" |
  | Dead Code Detection | vulture received `Torx_Configs` and the ELF binary `TorxApp` as inputs and aborted |
  | Documentation Quality Check | `pip install markdownlint-cli2` — that package is npm-only, so the step failed |
  | GitHub Actions Workflow Linter | yamllint `truthy` on `on:` keys + 11 files starting with a blank line; actionlint rejected deprecated `fail_on_error` |
  | Mutation Testing | `mutmut run --paths-to-mutate=...` — option removed in mutmut 3, configuration belongs in `setup.cfg` |
  | Semgrep Security Analysis | 43 `github-actions-mutable-action-tag`, 1 dependabot cooldown, 1 `insecure-use-scanf-fn` |

## Verified results (run locally, real execution)

Environment: `.venv-local` on Python 3.13.15, `ruff 0.17.8` and `mypy 2.5.0` (the
versions pinned in CI), `mutmut 3.10.0`, `actionlint 1.7.12`.

| Check | Command | Result |
| ----- | ------- | ------ |
| pytest | `pytest -q` | Pass — 181 passed |
| Coverage | `pytest -q --cov=. --cov-fail-under=85` | Pass — 91.48% total (floor 85) |
| Ruff | `ruff check .` | Pass — All checks passed |
| mypy | `mypy --ignore-missing-imports Torx_Chat/torx_chat.py Torx_Coder` | Pass — 6 files, no issues |
| Bandit | `bandit -r Torx_Chat/torx_chat.py Torx_Coder --severity-level medium` | Pass — 0 issues |
| Build | `python -m build --outdir dist` | Pass — sdist + wheel |
| Twine | `twine check dist/*` | Pass — both artifacts PASSED |
| markdownlint | `npx markdownlint-cli2 "**/*.md"` | Pass — 0 issues |
| pymarkdown | `pymarkdown -c .pymarkdown.json scan --recurse "**/*.md"` | Pass — 0 findings |
| Docs links | link check from `documentation-check.yml` | Pass — 0 broken local links |
| Vulture | `vulture Torx_Chat Torx_Coder tests --min-confidence 90` | Pass — exit 0 |
| yamllint | yamllint with the workflow config over `.github/workflows/` | Pass — exit 0 |
| actionlint | `actionlint` | Pass — exit 0 |
| Semgrep | `semgrep scan --config p/python --config p/security-audit --config p/owasp-top-ten --error` | Pass — 0 findings in 244 rules / 51 files |
| mutmut | `mutmut run` | Ran to completion — 1884 mutants, 830 killed, 4 survived, 6 timeout, 1044 not killed |

## What changed this run

1. **Build & Package Validation.** Added `pyproject.toml` (setuptools backend, version
   read from `VERSION`, dependencies mirrored from `requirements.txt`) and
   `Torx_Chat/__init__.py`. No `license` field is declared: `license.md` states the
   license is not published yet, so claiming an SPDX identifier would be false.
2. **Dead Code Detection.** vulture now scans only Python sources
   (`Torx_Chat`, `Torx_Coder`, `tests`). The previous input list mixed a Modelfile
   directory and an ELF binary, which made vulture fail before doing any analysis. The
   `--min-confidence 90` level is unchanged.
3. **Mutation Testing.** Added the `[mutmut]` section to `setup.cfg`
   (`source_paths`, `also_copy`, focused test selection, `mutate_only_covered_lines`) and
   removed the obsolete CLI flag from the workflow. The job timeout was raised from 30 to
   45 minutes so a full run fits; the summary line no longer claims the target is a
   single file.
4. **Documentation Quality Check.** `markdownlint-cli2` is installed from npm (it has no
   PyPI distribution) and only `pymarkdownlnt` comes from pip. Added
   `.markdownlint-cli2.yaml` and `.pymarkdown.json` with the same 120-column limit and the
   same code-block/table/heading exemptions, so both tools agree. The documents
   themselves were fixed: duplicate H1s in `SECURITY.md`, `license.md` and `README.md`,
   heading-level jumps, list/fence/blockquote spacing, emphasis used as a heading, and
   about 200 over-long prose lines rewrapped word for word (verified identical after
   whitespace normalisation).
5. **GitHub Actions Workflow Linter.** yamllint now allows `on` as a truthy key (with
   `check-keys: false`) and the eleven workflow files that started with a blank line no
   longer do. `fail_on_error` was replaced with `fail_level: error`, and the job got
   `checks: write`, which the `github-check` reporter needs to publish results.
6. **Semgrep Security Analysis.** All 42 `uses:` references are pinned to commit SHAs with
   the human-readable tag kept as a comment; dependabot now has
   `cooldown: default-days: 7` for both ecosystems; `Run.c` reads the menu with `fgets`
   plus a newline trim instead of a bounded `scanf`, and the committed `TorxApp` binary
   was rebuilt so source and artifact stay in sync.

## Deliberate non-changes

- The pytest suite, its imports and `tests/conftest.py` are untouched: a package-import
  migration was tried during the run and then reverted, because the original imports work
  and the change was not needed to fix any failing check.
- Ruff, mypy, bandit, the coverage floor (85), CodeQL, autofix.ci and the dependency audit
  configuration were not touched; they were already passing.
- No test was deleted, no workflow disabled, no severity or confidence lowered.

## Known limitations / remaining issues

- Mutation score is 44% (830 killed out of 1884). The workflow reports the score but does
  not gate on it yet; most survivors are in `core.py` dotenv and error-message branches
  that no test asserts on. Widening the test selection is the prerequisite for a gate.
- Mutation testing is focused on `tests/test_agent_core.py`; running the whole suite per
  mutant does not fit the job budget yet.
- pymarkdown's MD013 has no working exemption for tables (its fast path uses the minimum
  length), so MD013 is enforced by markdownlint only. Both tools run over the same files,
  so the rule is still applied at 120 columns.
- The pinned SHAs and their `# vN` comments have to be updated together by dependabot.
- The wheel ships `Torx_Chat` and `Torx_Coder`; `Torx_Configs` holds Modelfiles used only
  by the integration tests, so it is intentionally not packaged.
- Pre-existing, not addressed here: `Torx_Chat/torx_chat.py` UI paths at ~60% coverage,
  `TorxApp` class size, agent context budget vs Ollama `num_ctx`, and no real Ollama smoke
  test in this sandbox.

## Publication status

- Implemented locally: yes
- Committed locally: yes
- Pushed to GitHub: yes
- Pull Request: `ai-cto` → `main`
- Merged into `main`: no — awaiting the owner's review
