# 阶段契约（batch-pipeline 示例）

> 这是每周重复流程的加载清单，不是项目介绍。以下路径除标注「vault 侧」外，均在工程区 `<external-project>/`。
> 当前阶段：S4 两周观察（见 README「当前步骤」）。

## S1 刷新与生成

- 输入：`config/rules.json`（榜单/源清单、限速、历史保留数）；上游 API。
- 不要读：`<downstream-project>/config/registry.json`；其他项目。
- 做什么：`python3 scripts/refresh.py`；联网抓取并生成全量快照与文档。
- 产出：`facts/snapshot.json`、`facts/history/snapshot-<时间戳>.json`、`docs/*.md`；vault 侧 `design/*.md` 与工程区逐字节一致。
- 检查：`python3 scripts/refresh.py --check`（不联网；分项齐全；文档一致；快照 ≤7 天）。
- 来源：README「目录结构」、`scripts/refresh.py` 文档字符串、`design/testing-strategy.md`。

## S2 导出能力表

- 输入：`facts/snapshot.json`、`config/rules.json`。
- 不要读：上游 API；下游 registry。
- 做什么：`python3 scripts/export.py`；从 facts 生成下游可消费的 JSON。
- 产出：`out/capabilities.json`。
- 检查：重跑 `python3 scripts/export.py` 后无 diff（幂等）；模型/条目集合与 facts 一致。
- 来源：`scripts/export.py`、README「交付物」。

## S3 下游导入

- 输入：`<downstream-project>/out/capabilities.json`。
- 不要读：本项目的 `docs/` 与 `facts/`；只读能力表与下游 registry。
- 做什么：在 `<downstream-project>` 运行 `python3 scripts/import.py`。
- 产出：`<downstream-project>/config/registry.json`。
- 检查：`python3 scripts/import.py --check`；`python3 scripts/selftest_routes.py`。
- 来源：`design/testing-strategy.md`、`<downstream-project>/scripts/import.py`。

## S4 两周观察

- 输入：`facts/history/`、`<log-dir>/refresh.err.log`、`development/next-actions.md`。
- 不要读：单个源页面；不要为了观察改抓取规则。
- 做什么：每周任务跑完后看关键分项是否齐全；记录缺项与拉取失败；判定点 `<date>`。
- 产出：`development/next-actions.md` 观察表。
- 检查：`python3 scripts/refresh.py --check` 退出 0；`facts/history/` 有新增快照；err 日志无拉取失败。
- 来源：`development/next-actions.md`、README「下一步」。

## 说明

- 部署 `sh scripts/install_job.sh` 是一次性动作，不在每周契约。
- `design/*.md` 是生成物，不手改。
- 域检查 `checks/latest.md`；工作区检查 `checks/workspace.md`。
