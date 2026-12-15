# Changelog

## Unreleased

- Update the README status line to v0.4.9.
- Fix `docs/context-template.md` wording: `WORKSPACE.md` is the control page; `CONTEXT.md` remains the stage contract.
- Label the contract-freeze link as the `v0.4.7` baseline, so it is not read as the current version.

## v0.4.9 — 2026-12-13

- Add `dsw record --cmd "<command>"`: run an explicit check and write `checks/latest.md` with verdict, cwd, git HEAD, dirty flag, duration, and output SHA-256.
- `audit` adds `CHECK_HEAD_STALE` when the recorded HEAD differs, `CHECK_NO_PROVENANCE` when a domain check has no head/cwd metadata, and `CHECK_DIRTY` when it was recorded on a dirty worktree. All are warnings.
- Tests: 46.

## v0.4.8 — 2026-12-13

- Add `dsw context --check`: verify backticked static paths in `CONTEXT.md`; generated/runtime prefixes and placeholders are skipped.
- `audit` adds `CHECK_STALE` when the domain check timestamp predates `CONTEXT.md`; it is a warning, not an error.
- Tests: 42.

## v0.4.7 — 2026-12-13

- External script audit counts entry scripts only: `scripts/`, `tools/`, `bin/`, `deploy/`; `selftest_*`, `test_*`, and `src/` implementation modules are excluded.
- Report the full undocumented count separately from the first 12 paths, so a capped list no longer reads as the total.
- `context --suggest` scans external roots for check candidates (`check*`, `verify*`, `selftest*`, `acceptance*`, `status*`) and ignores `__pycache__`.
- Freeze the v0.4.7 judgement contract in `docs/contract-freeze.md`; `--suggest` heuristics and template wording stay open for 0.5.
- Tests: 40.

## v0.4.6 — 2026-12-13

- Prefer `WORKSPACE.md` as the control page when present; a public `README.md` can stay user-facing.
- Tests: 38.

## v0.4.5 — 2026-12-13

- `audit` skips Markdown table headers/separators when reading the current step.
- A current step read from a table row adds the `CURRENT_STEP_TABLE` warning; a header-only table yields `NO_CURRENT_STEP`.
- Add `server` as a serve verb, so `src/server.mjs` becomes a Serve stage.
- Tests: 37.

## v0.4.4 — 2026-12-13

- Add `extract`, `split`, `repair`, `merge`, `apply` verbs.
- Group build-preparation scripts (`build`, `generate`, `extract`, `repair`, `split`, `merge`, `seed`) into one Build stage.
- Add `恢复` to heading stopwords.
- `pytest` is added only when `tests/` or a pytest config exists; standalone `scripts/test_*.py` no longer adds it.
- `context` detects external project roots from README paths or `--external`; scripts not mentioned in README are listed as undocumented. `--strict` exits 1; `--write` includes the section.
- Tests: 34.

## v0.4.3 — 2026-12-13

- Add `docs/context-template.md`: header, six fields, footer, checklist, anti-patterns.
- Add two sanitized filled examples: `examples/context-filled/batch-pipeline.md` and `service-dashboard.md`.
- `context --write` skeleton gains a Notes section for one-time actions and generated/runtime artifacts.
- Tests: 28.

## v0.4.2 — 2026-12-13

- Heading normalization and stopwords for AI-generated docs: `运行方式`, `最近评审日期`, `交付物`, `下一步` and similar headings are not stages.
- Script stages are grouped by verb; test/check scripts aggregate into one Validate stage.
- Scan `src/`, `app/`, `lib/` in addition to `scripts/`, `tools/`, `bin/`, `deploy/`, `tests/`.
- New verbs: `serve`, `start`, `run`, `watch`, `observe`, `forecast`, `analyze`, `report`, `migrate`, `seed`.
- `package.json` scripts contribute stage candidates and `npm run <name>` checks.
- Low-confidence stages stay out of the default skeleton and appear under "待确认候选".
- A `project_stage` table row without a current-step heading produces a targeted open question.
- Tests: 27.

## v0.4.1 — 2026-12-13

- `context --suggest` derives stage candidates from script names (`refresh`, `export`, `import`, `install`, ...) and README commands.
- Check commands from `checks/*.md` are included in the suggestion.
- Stages are ordered as research → design → collect → build → validate → release → operate → review.
- Tests: 22.

## v0.4.0 — 2026-12-13

- `dsw context --suggest`: read-only evidence scan with candidate stages, inputs/outputs/checks, sources, and open questions.
- `dsw context --write`: CONTEXT.md skeleton with TODOs and candidates. Refuses to overwrite unless `--force`; supports `--dry-run`.
- No LLM call: the CLI prepares evidence; the agent fills the draft.
- Tests: 21.

## v0.3.0 — 2026-12-13

- Audit reports the workspace check and the domain check separately.
- Missing one is a warning; a linked check that fails is an error.
- `audit --fix` creates or links `checks/workspace.md`, and links an existing domain check. It never invents a domain check.
- Walk test Q3 reports workspace and domain separately.
- Contract v0.2.
- Tests: 17.

## v0.2.1 — 2026-12-13

- Accept `下一项…行动` as a next-action heading (`下一项` synonym).
- Fix an extra blank line inserted by `audit --fix` before a new check section.
- Tests: 16.

## v0.2.0 — 2026-12-13

- `dsw audit --fix`: mechanical repair only. It links an existing project check, or creates `checks/workspace.md` when none exists.
- `dsw audit --fix --dry-run`: unified diff, no writes.
- Idempotent: a second run is a no-op.
- Does not rewrite prose, shorten the current step, choose the next action, or move history.
- Tests: 14.

## v0.1.1 — 2026-12-13

- Use absolute GitHub links in README so PyPI renders docs and examples correctly. No runtime changes.

## v0.1.0 — 2026-12-13

- `dsw init` creates a control page, a stage contract, a changelog, and a first check result.
- `dsw audit` reports gaps against the workspace contract.
- `dsw check` writes `checks/workspace.md`; project-owned checks can use any name (for example `checks/latest.md`).
- `dsw walktest` answers the three questions and writes `checks/walktest.md`.
- English and Chinese templates, Python 3.11+, standard library only.
- Docs: methodology, invariants, walk test, workspace contract v0.1.
- Examples: `minimal-pipeline` (passes) and `restructure-existing` (before fails with `NO_CHECK_LINK`, after passes).
- Tests: 8 unittest cases; GitHub Actions matrix for Ubuntu, macOS, Windows and Python 3.11–3.13.

### Audit quality

- Accepts common heading synonyms: `当前步骤` / `当前阶段` / `当前状态` and `下一步` / `下一验证动作`.
- Warns when the current step or next action looks like a status paragraph.
- Ignores `checklist` links when looking for the latest check artifact.
