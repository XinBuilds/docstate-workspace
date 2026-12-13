# Contract freeze: v0.4.7

> Frozen on 2026-12-13 after the `local-agent-team` pressure test.
> This freezes the judgement contract, not the wording of every template.

## Frozen

- `CONTEXT.md` uses six fields per stage: input, do not read, do, output, check, sources.
- The control page order is `WORKSPACE.md`, then `README.md`, then `CONTEXT.md`.
- `audit` answers three questions: where, next, last check. A workspace check and a domain check are reported separately.
- `walktest` writes `checks/walktest.md` and passes only when all three questions have answers.
- External entry scripts are limited to `scripts/`, `tools/`, `bin/`, and `deploy/`; `selftest_*`, `test_*`, and `src/` modules are not entry scripts.
- `--strict` fails only on undocumented external entry scripts. The printed list may cap at 12, but the total is reported separately.

## Not frozen

- `context --suggest` heuristics: which directories and script names become candidate stages.
- Skeleton stage names and ordering.
- Wording, examples, and prose in templates and docs.

These may change in a 0.5 release. They do not change what makes `audit` and `walktest` pass.

Patch releases may add non-frozen diagnostics, such as `CHECK_STALE`, `context --check`, or `dsw record` provenance; they do not change the frozen six fields or the three-question contract.

## Unfreeze triggers

Open a 0.5 discussion when one of these happens:

1. A real project shape cannot express a stage with the six fields.
2. The same audit false positive or false negative recurs on two or more real projects.
3. A memoryless reader fails `walktest` even though `CONTEXT.md` is filled from real files.

## Change process

- A patch release may fix a defect without changing the frozen fields or the three-question contract.
- A change to a frozen item needs a 0.5 release, a test or fixture, a `CHANGELOG.md` entry, and an update to this file.
- Do not add a new field silently. Say which trigger fired and what the old field could not express.
