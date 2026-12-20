# Proposal

## Why

把最近两轮的接口/行为改动补成正式规格：`lifecycle_status` 的 `closeout` 汇总与 `NOT_RUN` 映射、`Makefile`/`justfile` 的收尾入口、`scaffold.json` 项目规则期望配置与 Hermes 缺席时的 `NOT_RUN`。

## What Changes

- `lifecycle_status`：选中变更输出 `closeout`（acceptance/signoff/acceptance_file/perf_declared/gates_declared）；IDLE 时 `closeout` 为 null；`--verify` 中退出码 2 且 JSON `result=NOT_RUN` 记为 NOT_RUN；`sources` 绑定 closeout 依赖脚本。
- `Makefile`/`justfile`：新增 `acceptance` / `signoff` / `gates` 入口。
- `verify_project_rules.py`：读 `scaffold.json` 的 `project_rules.title/rules`；Hermes loader 导入失败返回 `NOT_RUN`（退出码 2）；bundle 包含 `scaffold.json`。

## Capabilities

### New Capabilities

- `scaffold-config`: 项目规则检查的期望配置与宿主降级。

### Modified Capabilities

- `lifecycle-control-entry`: 新增 Closeout summary and NOT_RUN mapping。
- `change-closeout`: 新增 Unified closeout entry points。

## Impact

测试、Makefile、justfile、scaffold.json、bundle 清单。
