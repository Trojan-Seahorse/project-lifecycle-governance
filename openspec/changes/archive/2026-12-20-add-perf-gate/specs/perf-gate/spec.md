# Spec Delta

## Purpose

对声明了性能预算的变更提供可机检的测量门：读取 change 的 perf.json，重复运行 benchmark 取中位数与阈值比较并写入 evidence/perf.json 收据；只测量与记录，不做自动优化。

## ADDED Requirements

### Requirement: Performance budget record

变更 MAY 在 change 目录提供 `perf.json`（`schema_version` 1、`command` 字符串数组、`repeats` 1–20、`metric` 属于 `wall_ms`/`max_rss_kb`、`threshold` 为正数）。缺少 `perf.json` 时 `verify_perf.py` SHALL 返回 `SKIP`（退出码 0）且不写收据；记录不合法 SHALL 返回 `FAIL`。

#### Scenario: No performance budget declared
- **WHEN** 变更目录没有 `perf.json`
- **THEN** `verify_perf.py` 返回 `SKIP`（退出码 0）且不写收据

#### Scenario: Invalid performance budget record
- **WHEN** `perf.json` 缺少 threshold、metric 不在枚举内或 repeats 越界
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
