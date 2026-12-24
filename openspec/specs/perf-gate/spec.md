# perf-gate Specification

## Purpose

对声明了性能预算的变更提供可机检的测量门：读取 change 的 perf.json，重复运行 benchmark 取中位数与阈值比较并写入 evidence/perf.json 收据；只测量与记录，不做自动优化。

## Requirements

### Requirement: Performance budget record

变更 MAY 在 change 目录提供 `perf.json`（`schema_version` 1、`command` 字符串数组、`repeats` 1–20、`metric` 属于 `wall_ms`/`max_rss_kb`、`threshold` 为正数）。缺少 `perf.json` 时 `verify_perf.py` SHALL 返回 `SKIP`（退出码 0）且不写收据；记录不合法 SHALL 返回 `FAIL`。

#### Scenario: No performance budget declared
- **WHEN** 变更目录没有 `perf.json`
- **THEN** `verify_perf.py` 返回 `SKIP`（退出码 0）且不写收据

#### Scenario: Invalid performance budget record
- **WHEN** `perf.json` 缺少 threshold、metric 不在枚举内、repeats 越界，或 `sources` 指向项目根外的符号链接
- **THEN** 返回 `FAIL` 并指出问题

### Requirement: Performance measurement receipt

存在 `perf.json` 时 `verify_perf.py` SHALL 将 `command` 运行 `repeats` 次、取中位数与 `threshold` 比较：不超过为 `PASS`，超过为 `FAIL`，命令非零退出为 `FAIL`。PASS/FAIL 结果 SHALL 写入 `evidence/perf.json`，包含 `samples`、`median`、`environment` 与 `sources` 摘要；带 `--no-write` 时 SHALL 不写文件。

#### Scenario: Budget met
- **WHEN** 命令重复运行的中位数不超过 threshold
- **THEN** 返回 PASS 并写入 `evidence/perf.json`

#### Scenario: Budget exceeded
- **WHEN** 中位数超过 threshold
- **THEN** 返回 FAIL 并写入 `evidence/perf.json`

#### Scenario: Benchmark command fails
- **WHEN** command 非零退出
- **THEN** 返回 FAIL 且收据记录失败原因

#### Scenario: No-write inspect mode
- **WHEN** 带 `--no-write` 运行
- **THEN** 结果相同但不创建或更新 `evidence/perf.json`

#### Scenario: RSS samples are per command
- **WHEN** `metric` 为 `max_rss_kb` 且连续测量不同命令
- **THEN** 每个样本只反映该次命令自身的最大常驻内存，不继承此前子进程的峰值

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
