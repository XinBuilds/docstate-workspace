# Changelog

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
