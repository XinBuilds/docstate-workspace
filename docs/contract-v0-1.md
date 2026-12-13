# Workspace contract v0.1

> Superseded by [contract-v0-2.md](contract-v0-2.md) (2026-12-13).

Status: v0.1, 2026-12-13.

Scope: projects with a repeated workflow. One-off projects do not need this contract.

Purpose: a memoryless agent, reading only project files, answers three questions in at most three file reads.

1. Where am I?
2. What is the next action?
3. Did the last check pass?

## 1. Control page

- **1.1** The project root has one control page: `README.md` or `CONTEXT.md`.
- **1.2** It states what the project is, the current step (name or ID), one next action, continue/pause/stop conditions, and pointers to evidence.
- **1.3** It does not store history. History lives in `CHANGELOG.md` or `validation/`; the control page keeps at most the last three summaries and a pointer.
- **1.4** It points to the latest check artifact and the current stage contract.

## 2. Stage contract

- **2.1** Each repeated stage states: input paths (including what not to read), what to do, output paths, and the check.
- **2.2** Only stages that have run at least twice get a contract.
- **2.3** A contract may be one `CONTEXT.md` or one file per stage. A numbered `stages/` tree is not required.
- **2.4** The control page names the current stage ID.

## 3. Factory / product separation

- **3.1** Stable assets (rules, templates, schemas, scripts) are separate from per-run outputs (drafts, briefs, builds).
- **3.2** `docstate-workspace/` is the factory; the project's workflow and outputs are the product.
- **3.3** The factory contains no generated outputs, no real project data, and no machine-specific absolute paths.

## 4. Check artifact

- **4.1** A non-human check writes a result file next to the output or at a fixed location. The file name is free; `check.md` is one valid shape.
- **4.2** The result contains a timestamp, a verdict (`pass` or `fail: reason`), the command, and any failures.
- **4.3** The control page points to the latest result. A historical acceptance snapshot is not the latest result.
- **4.4** A human check may be a checklist with a date and a reviewer.

## 5. Walk test

- **5.1** A memoryless agent reads only project files, at most three files, and answers the three questions.
- **5.2** If it cannot answer, change the control page or the links. Do not add a long explanation.
- **5.3** Run it at project start, after a stage change, and before release.

## 6. Not required

- Numbered `stages/` directories.
- A `CONTEXT.md` for one-off work.
- A specific language or tool. The CLI is Python; projects may use anything.
- Full history in the control page.
- A script for every stage. A human check is valid if it records a date and a reviewer.

## 7. Manual checklist

- [ ] Control page exists and names the current step.
- [ ] Control page names one next action.
- [ ] Latest check artifact has timestamp, verdict, and command.
- [ ] The current repeated stage has input/output/check.
- [ ] Factory and product are separate.
- [ ] Walk test passes in three reads.

## 8. Why these clauses

The clauses are not a style guide. Each one maps to a failure observed in real projects:

- a control page that says "current phase" but not which step;
- a next-action section that lists five suggestions and never says which one is first;
- a gate report that proves the project passed once, but not whether it still passes;
- a README that absorbed history, links, and decisions until it was no longer a control page.
