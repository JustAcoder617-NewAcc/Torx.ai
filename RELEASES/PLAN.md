# Torx.ai — Release Plan

Last updated: 2027-01-01
Maintained by: AI Releaser (`[ai-releaser]`)

## Release process

For every release, in this order:

1. Inspect `main`, tags, releases, assets and open pull requests.
2. Read the commits since the previous tag and classify them as features,
   improvements, bug fixes, security, documentation or maintenance.
3. Decide the increment: `PATCH` for fixes, `MINOR` for backward-compatible
   features, `MAJOR` for breaking changes.
4. Update `VERSION`, `RELEASES/CHANGELOG.md`, `RELEASES/HISTORY.md`,
   `RELEASES/STATUS.md` and this file.
5. Commit on `ai-releaser/vX.Y.Z` with the `[ai-releaser]` prefix and merge into
   `main` through a pull request. Never push directly to `main`.
6. Run the full local validation and confirm the CI checks on the release commit.
7. Create the annotated tag, push it, generate `Torx.ai-vX.Y.Z.zip` from the tag,
   create the GitHub Release, upload the ZIP and verify the download.

## Next release — v1.1.1

Planned only if the commits since `v1.1.0` contain fixes and no new functionality.
Increment to `1.2.0` instead if a backward-compatible feature lands, and to `2.0.0`
if the configuration format or the tool interface changes incompatibly.

Two gates must be green again before the next release: `actionlint` and
`actions-workflow-validation` (shellcheck `SC2129` in the ten workflows that append to
`GITHUB_STEP_SUMMARY`) and `documentation-quality` (`MD013` on two `README.md`
paragraphs). Both are fixed in pull request #27, which only needs to leave the draft
state and be merged. Do not lower the thresholds and do not suppress the rules.

## Candidate work (from `CTO/BACKLOG.md` and `CTO/PLAN.md`)

1. Raise coverage of `Torx_Chat/torx_chat.py` (currently 67%): `compose`,
   `on_mount`, worker wiring and the error branches of `ask_model`.
2. Split `Torx_Coder/torx_coder.py` (~958 lines) into UI, file-explorer and session
   modules; it still mixes three responsibilities.
3. Smoke-test the agent loop against a real local Ollama model, outside CI.
4. Add structured logging for the agent loop (iteration, tool, timing).
5. Add a `--dry-run` mode to preview tool calls without writing to disk.
6. Support providers other than Ollama; today `LLM_PROVIDER != ollama` fails hard.
7. Publish a definitive open-source license and a `CODE_OF_CONDUCT.md`.

## Release constraints

- Releases are always created from `main`; never from a development branch.
- Never reuse a tag, never overwrite a published release and never force push.
- Never publish with failing checks and never lower quality thresholds.
- Every archive must be generated from the tag that the release points to.
- Never include `.env`, credentials, API keys or secrets in an archive.
