# CONTEXT template

Use this when a project has a stage that has run at least twice. Do not write a CONTEXT for one-off work.

## Header

For a public package, keep `README.md` user-facing and put the control page in `WORKSPACE.md`; this file remains the stage contract (`CONTEXT.md`).

```md
# 阶段契约（<project>）

> 这是<流程类型>的加载清单，不是项目介绍。以下路径除标注「vault 侧」外，均在工程区 `<external-project>/`。
> 当前阶段：S? <stage>（见 README「当前步骤」）。
```

The header does three things: says what the file is for, fixes the path base, and names the current stage.

## Stage block

Every repeated stage has six fields:

- 输入：exact paths; split "this run" and "every run"; name the upstream source.
- 不要读：the files or projects that look relevant but must stay out of this stage.
- 做什么：the action and its boundary; one command or one short sequence.
- 产出：exact paths and whether they are vault-side or external.
- 检查：a command, an exit code, or an observable state. "人工确认" is not a check unless it has a date and reviewer.
- 来源：README section, script docstring, or acceptance document that justifies the field.

```md
## S1 <stage>

- 输入：`config/<rules>.json`；<upstream>。
- 不要读：`<downstream>/config/registry.json`；其他项目。
- 做什么：`python3 scripts/<stage>.py`。
- 产出：`facts/<snapshot>.json`；vault 侧 `design/<page>.md`。
- 检查：`python3 scripts/<stage>.py --check`（退出 0；分项齐全；快照 ≤7 天）。
- 来源：README「目录结构」、`scripts/<stage>.py`、`design/testing-strategy.md`。
```

## Footer

```md
## 说明

- 一次性动作（部署/安装）：<command>；不写进阶段契约。
- 生成物 / 运行时产物：<paths>；不手改、不进 git。
- 域检查 `checks/latest.md`；工作区检查 `checks/workspace.md`。
```

## Checklist

- [ ] Header names the current stage and the path base.
- [ ] Every repeated stage has all six fields.
- [ ] Every input is an exact path, not a directory guess.
- [ ] Every stage has a "不要读" line.
- [ ] Every check is a command, exit code, or observable state.
- [ ] Every check command can be run from the stated working directory.
- [ ] Sources point to README/section, script, or acceptance document.
- [ ] The CONTEXT points to design/testing documents instead of copying them.
- [ ] One-time deployment is in 说明, not a stage.
- [ ] Generated and runtime artifacts are marked "do not hand-edit".
- [ ] `dsw context --check .` passes for static paths.
- [ ] `dsw audit .` and `dsw walktest .` pass.

## Anti-patterns

- A stage list copied from README headings without confirming the real pipeline.
- "人工确认" as the only check.
- A check that runs a different stage (for example, using a deploy check as a collection check).
- Copying the README into CONTEXT; the contract should point, not duplicate.
- Treating a one-off migration or deployment as a repeated stage.
- Omitting "不要读"; the negative boundary is half the context control.
