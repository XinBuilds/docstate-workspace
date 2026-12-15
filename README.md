# docstate-workspace

Keep a project workspace self-describing, so a new session can pick up from files alone.

A project's current step, next action, and last check result usually live in chat history. `dsw` puts them on disk and checks that they are still there.

- `dsw init` creates a control page, a stage contract, a changelog, and a first check result.
- `dsw audit` reports gaps against the workspace contract.
- `dsw check` writes `checks/workspace.md` with timestamp, verdict, command, and failures.
- `dsw audit --fix` applies only mechanical fixes: create a check artifact when none exists, and add its link to the control page.
- `dsw audit --fix --dry-run` prints the diff and writes nothing.
- `dsw context --suggest` scans the project and prints candidate stages, sources, and open questions.
- `dsw context --write` writes a CONTEXT.md skeleton of TODOs and candidates; it does not assert facts.
- `dsw context --check` verifies backticked static paths in an existing CONTEXT.md.
- `dsw record --cmd "<command>"` runs an explicit check and records verdict, cwd, git HEAD, duration, and output hash.
- `dsw walktest` answers three questions: where am I, what is next, did the last check pass.

## Install

```sh
pipx install docstate-workspace
```

From a checkout:

```sh
pipx install .
```

## 60-second example

```sh
mkdir demo && cd demo
dsw init . --name "Demo"
dsw audit .
dsw walktest .
```

`dsw init` creates:

```
README.md          control page: current step, next action, conditions
CONTEXT.md         stage contract: input, output, check
CHANGELOG.md       full history
checks/workspace.md  workspace check: verdict, timestamp, command
```

## What it checks

1. A control page with a current step and one next action.
2. A stage contract for stages that have run at least twice.
3. Factory / product separation: stable rules and templates stay out of per-run outputs.
4. A workspace check and, when the project has a real workflow, a domain check; both carry timestamp, verdict, and command.
5. A control page that links both without pretending the workspace check is domain evidence.
6. A walk test: a memoryless agent answers the three questions in at most three reads, reporting workspace and domain separately.

## Mechanical fixes

`dsw audit --fix` only does these things:

1. If no workspace check exists, create `checks/workspace.md` with the workspace verdict.
2. Add a workspace-check link on the control page.
3. If a project-owned domain check exists but is not linked, add a domain-check link. It never invents a domain check.

It does not rewrite prose, shorten the current step, choose the next action, or move history. Those stay with the owner.

`--dry-run` shows a unified diff and writes nothing. Running `--fix` twice is a no-op.

`audit` warns with `CHECK_STALE` when the domain check timestamp is older than `CONTEXT.md`; rerun the domain check after changing the stage contract.

## Context drafts

`dsw context --suggest` is read-only. It scans README headings, directories, script names, and check commands, then prints candidate stages with sources and open questions. Script names are candidates, not facts. Non-stage headings such as `运行方式` and `最近评审日期` are ignored; test files are aggregated; `package.json` scripts are read.

`dsw context --write` writes a skeleton with TODO fields and candidate paths. It refuses to overwrite an existing `CONTEXT.md` unless `--force`. `--dry-run` prints the skeleton without writing.

`dsw context --check` reads an existing `CONTEXT.md` and verifies backticked static paths. It skips placeholders such as `runs/<run>/...` and generated prefixes (`runs/`, `out/`, `dist/`, `build/`).

`dsw record --cmd "<command>" [--cwd <path>]` executes one explicit command and writes `checks/latest.md` with the verdict, working directory, git HEAD, dirty flag, duration, and output SHA-256. `audit` never runs the command itself; it only checks the recorded metadata.

It does not call an LLM. The agent reads the suggestion and the cited files, fills the TODO fields, and runs `dsw audit` and `dsw walktest`.

With `--external <path>` (or an external root mentioned in the control page), entry scripts in `scripts/`, `tools/`, `bin/`, and `deploy/` that the control page does not mention are listed as **undocumented external scripts**. `selftest_*`, `test_*`, and `src/` implementation modules are excluded; the list shows the first 12 paths and reports the full count. `--strict` exits 1 when any entry script is undocumented; `--write` adds an "undocumented external scripts" section to the skeleton.

## Public packages

Keep `README.md` user-facing. Put the current step, next action, and check links in `WORKSPACE.md`; `dsw` prefers `WORKSPACE.md` when it exists.

## What it does not do

- It does not require numbered `stages/` directories.
- It does not ask one-off projects to write a `CONTEXT.md`.
- It does not store a project's history in the control page.
- It does not call an LLM. It checks that the files a memoryless agent needs are present.

## Docs

- [Methodology](https://github.com/XinBuilds/docstate-workspace/blob/main/docs/methodology.md)
- [Invariants](https://github.com/XinBuilds/docstate-workspace/blob/main/docs/invariants.md)
- [Walk test](https://github.com/XinBuilds/docstate-workspace/blob/main/docs/walk-test.md)
- [Contract v0.2](https://github.com/XinBuilds/docstate-workspace/blob/main/docs/contract-v0-2.md)
- [Contract freeze (v0.4.7 baseline)](https://github.com/XinBuilds/docstate-workspace/blob/main/docs/contract-freeze.md)
- [CONTEXT template](https://github.com/XinBuilds/docstate-workspace/blob/main/docs/context-template.md)

## Examples

- [Minimal pipeline](https://github.com/XinBuilds/docstate-workspace/tree/main/examples/minimal-pipeline) — a generated workspace that passes `dsw audit` and `dsw walktest`.
- [Restructure existing](https://github.com/XinBuilds/docstate-workspace/tree/main/examples/restructure-existing) — a project with a control page but no check artifact. `after/checks/latest.md` shows a project-owned check; the file name is free.
- [Batch pipeline CONTEXT](https://github.com/XinBuilds/docstate-workspace/blob/main/examples/context-filled/batch-pipeline.md) — a filled weekly pipeline.
- [Service dashboard CONTEXT](https://github.com/XinBuilds/docstate-workspace/blob/main/examples/context-filled/service-dashboard.md) — a filled collector + service.

## Tests

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## Relation to the docstate family

| Tool | Keeps this from drifting |
|---|---|
| `docstate` | numbers and facts in Markdown |
| `docstate-arch` | architecture facts derived from code and config |
| `docstate-contract` | contract sentences in prose |
| `docstate-workspace` | workspace structure and stage state |

The tools are siblings: they do not import each other. Use `docstate` when you need generated blocks; use `dsw` when you need a workspace that a new session can pick up.

## Status

v0.4.9. Python 3.11+, standard library only. MIT.

The method is inspired by Interpretable Context Methodology and `icm-architect`; this package is an independent implementation, not a copy.
