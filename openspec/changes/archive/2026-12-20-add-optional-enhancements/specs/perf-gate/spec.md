# Spec Delta

## ADDED Requirements

### Requirement: Optional hyperfine engine

`perf.json` MAY 设置 `engine` 为 `internal`（默认）或 `hyperfine`。设置 `hyperfine` 时 `verify_perf.py` SHALL 调用已安装的 hyperfine（`--runs N`），读取 `results[0].summary.time_wall_clock.median`（秒→毫秒）并在收据记录 `engine` 与 `tool_version`；hyperfine 不可用 SHALL 返回 `BLOCKED`（退出码 2）；`engine` 取值非法 SHALL 返回 `FAIL`。

#### Scenario: Hyperfine engine runs the budget
- **WHEN** `perf.json` 设置 `engine: "hyperfine"` 且 hyperfine 已安装
- **THEN** 返回 PASS 并在收据记录 `engine: hyperfine` 与 `tool_version`

#### Scenario: Hyperfine is unavailable
- **WHEN** `engine: "hyperfine"` 但 PATH 中找不到 hyperfine
- **THEN** 返回 BLOCKED（退出码 2）

#### Scenario: Invalid engine value
- **WHEN** `perf.json` 的 `engine` 不在枚举内
- **THEN** 返回 FAIL 并指出 engine 问题
