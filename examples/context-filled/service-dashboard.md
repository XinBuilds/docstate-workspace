# 阶段契约（service-dashboard 示例）

> 这是采集与看板服务的加载清单，不是项目介绍。以下路径除标注「vault 侧」外，均在工程区 `<external-project>/`。
> 当前阶段：S4 维护观察（见 README「当前步骤」）。

## S1 采集

- 输入：`config/subscriptions.json`、`config/config.json`、`config/categories.json`、`config/focus-policy.json`。
- 不要读：`public/` 前端；vault 文档；其他项目。
- 做什么：运行 `node src/handlers/collect.mjs`，再运行 `node src/handlers/collect-focus.mjs`；原子替换与锁文件，禁止并发。
- 产出：`data/latest.json`、`data/history.jsonl`、`data/focus.json`；vault 侧每日 `focus/*.html` 与 `*.md`。
- 检查：两个采集命令退出 0；`data/history.jsonl` 新增一行、`data/latest.json` 的采集时间更新；`data/*.json` 为 0600，不含 key。部署健康另跑 `sh deploy/install.sh --check`。
- 来源：README「运行方式」「Deliverables」、`deploy/install.sh`。

## S2 服务

- 输入：`data/latest.json`、`data/history.jsonl`、`data/focus.json`。
- 不要读：上游 API（采集器负责）；vault 文档。
- 做什么：运行 `node src/handlers/serve.mjs`，或由 `<launchd-label>` 托管；只监听 `127.0.0.1:<port>`。
- 产出：`/api/health`、`/api/status`、`/api/history`、`/api/focus` 与 `public/` 页面。
- 检查：`node --test 'tests/*.test.mjs'`；`curl http://127.0.0.1:<port>/api/health`；`sh deploy/install.sh --check`。
- 来源：README「运行方式」「Deliverables」。

## S3 验证与部署

- 输入：`src/schemas/*.json`、`tests/*.test.mjs`、`deploy/*.plist`。
- 不要读：vault 文档；其他项目。
- 做什么：跑测试；用 `sh deploy/install.sh --check` 比对 plist、端口、健康与系统检查；公网路由用 `check-public-surface.mjs`。
- 产出：测试通过、`summary: drift=0 missing=0 health=ok`。
- 检查：`node --test 'tests/*.test.mjs'` 退出 0；`sh deploy/install.sh --check` 输出 `drift=0 missing=0 health=ok`；`/api/health.ok=true`。
- 来源：README「局部布局与不变量登记」「运行方式」。

## S4 维护观察

- 输入：`data/history.jsonl`、`data/latest.json`、README「下一验证动作」、`development/CHANGELOG.md`。
- 不要读：单个上游账单页面（没有逐请求历史）；不要为观察改抓取规则。
- 做什么：观察下一个采集周期；查 `<account-2>/<account-3>` 是否仍在计费；攒 2–3 周历史后把 `forecast.window_days` 从 7 调到 14 复算。
- 产出：更新后的 key 状态、forecast 结论、CHANGELOG 记录。
- 检查：`data/history.jsonl` 持续追加；`/api/health` 保持 200；forecast 复算结论稳定。
- 来源：README「下一验证动作」。

## 说明

- 部署 `sh deploy/install.sh --install` 是一次性动作；日常只跑 `--check`。
- `data/*.json` 是运行时产物，不进 git；key 不落盘。
- 域检查 `checks/latest.md`；工作区检查 `checks/workspace.md`。
