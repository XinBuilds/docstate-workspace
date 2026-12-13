# Methodology

`docstate-workspace` makes a project workspace self-describing. A new session should be able to answer three questions from files alone:

1. Where am I?
2. What is the next action?
3. Did the last check pass?

The method comes from a simple observation: a project's state usually lives in chat history, not on disk. The fix is not a bigger prompt. It is a small control surface:

- a control page that states the current step and one next action;
- a stage contract for stages that repeat;
- a check result next to the work;
- a walk test that proves a memoryless agent can pick up.

## The three questions

| Question | What must exist |
|---|---|
| Where am I? | The control page names the current step. |
| What is next? | The control page names one action, not a menu. |
| Did the last check pass? | A check artifact with timestamp, verdict, and command. |

## The two modes

- **Build**: extract a process that has already run at least twice into stages, contracts, and checks. Do not scaffold one-off work.
- **Restructure**: audit an existing folder, classify its files, produce a gap table, then migrate. Mechanical moves can be automated; prose decisions stay with the owner.

`dsw audit --fix` is the mechanical half of Restructure: it creates or links the latest check artifact. It does not rewrite the control page.

## Drafting CONTEXT

`dsw context --suggest` is the evidence step: candidate stages, input/output/check hints, sources, and open questions. Script names and README commands are additional evidence: `refresh_model_coverage.py` proposes a refresh stage, `export_capabilities.py` an export stage. The tool marks confidence; inputs and outputs remain TODO. `dsw context --write` writes only a skeleton. The agent fills the prose; the CLI stays model-agnostic.

## Two checks

A workspace check (`checks/workspace.md`) proves the workspace is structurally readable. A domain check (for example `checks/latest.md` or `content/briefs/<id>/check.md`) proves the project's own work. A workspace check alone is not domain evidence.

## What this is not

It is not a framework, not a numbered `stages/` tree, and not an LLM call. It is a contract for files that a memoryless agent can read.
