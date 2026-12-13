# Workspace contract v0.2

Status: v0.2, 2026-12-13. Supersedes v0.1.

Scope: projects with a repeated workflow. One-off projects do not need this contract.

Purpose: a memoryless agent, reading only project files, answers three questions in at most three file reads.

1. Where am I?
2. What is the next action?
3. Did the last check pass?

## 1. Control page

- **1.1** The project root has one control page: `README.md` or `CONTEXT.md`.
- **1.2** It states what the project is, the current step (name or ID), one next action, continue/pause/stop conditions, and pointers to evidence.
- **1.3** It does not store history. History lives in `CHANGELOG.md` or `validation/`; the control page keeps at most the last three summaries and a pointer.
- **1.4** It points to the latest check artifacts and the current stage contract.

## 2. Stage contract

- **2.1** Each repeated stage states: input paths (including what not to read), what to do, output paths, and the check.
- **2.2** Only stages that have run at least twice get a contract.
- **2.3** A contract may be one `CONTEXT.md` or one file per stage. A numbered `stages/` tree is not required.
- **2.4** The control page names the current stage ID.

## 3. Factory / product separation

- **3.1** Stable assets (rules, templates, schemas, scripts) are separate from per-run outputs (drafts, briefs, builds).
- **3.2** `docstate-workspace/` is the factory; the project's workflow and outputs are the product.
- **3.3** The factory contains no generated outputs, no real project data, and no machine-specific absolute paths.

## 4. Two kinds of check

The workspace and the project's own work are different claims. Keep them separate.

### 4.1 Workspace check

- **4.1.1** `checks/workspace.md` is written by `dsw check`. It proves the workspace is structurally readable: control page, current step, next action, links.
- **4.1.2** It is not evidence that the project's research, design, or build is correct.

### 4.2 Domain check

- **4.2.1** A domain check is any project-owned check artifact, for example `checks/latest.md` or `content/briefs/<id>/check.md`.
- **4.2.2** It is written by the project's own command, test, or acceptance process.
- **4.2.3** A project with a real workflow should have one. A workspace check alone is not enough for domain confidence.

### 4.3 Format and linking

- **4.3.1** Both kinds contain a timestamp, a verdict (`pass` or `fail: reason`), the command, and any failures.
- **4.3.2** The control page may link both. Missing one is a warning; a linked check that fails is an error.
- **4.3.3** A historical acceptance snapshot is not the latest domain check. Write a current result.

## 5. Walk test

- **5.1** A memoryless agent reads only project files, at most three files, and answers the three questions.
- **5.2** The third answer reports workspace and domain separately.
- **5.3** If it cannot answer, change the control page or the links. Do not add a long explanation.
- **5.4** Run it at project start, after a stage change, and before release.

## 6. Not required

- Numbered `stages/` directories.
- A `CONTEXT.md` for one-off work.
- A specific language or tool. The CLI is Python; projects may use anything.
- Full history in the control page.
- A script for every stage. A human check is valid if it records a date and a reviewer.

## 7. Manual checklist

- [ ] Control page exists and names the current step.
- [ ] Control page names one next action.
- [ ] Workspace check exists with timestamp, verdict, and command.
- [ ] Domain check exists, or its absence is explicitly accepted.
- [ ] The current repeated stage has input/output/check.
- [ ] Factory and product are separate.
- [ ] Walk test passes in three reads.

## 8. Why these clauses

The clauses map to failures observed in real projects:

- a control page that says "current phase" but not which step;
- a next-action section that lists five suggestions and never says which one is first;
- a gate report that proves the project passed once, but not whether it still passes;
- a workspace check that passes while the project's own evidence is out of date;
- a README that absorbed history, links, and decisions until it was no longer a control page.
