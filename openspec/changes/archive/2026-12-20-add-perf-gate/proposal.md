# Proposal

## Why

方案此前没有性能维度：声称了性能目标的变更无法验证。研究结论（EffiBench/EffiBench-X/PatternBench、vibe coding 实证）支持「自动测量 + 性能回归门」，不支持「自动优化器」作为默认脚手架。因此只补测量门。

## What Changes

- 新增 `scripts/verify_perf.py`：读 change 目录 `perf.json`（command / repeats / metric / threshold）；无 `perf.json` → `SKIP`（退出 0）；有则重复运行取中位数与阈值比较，写 `evidence/perf.json`（samples、median、environment、sources 摘要、limits）；`--no-write` 不写文件。
- 新增 `make perf CHANGE=<名>` 目标；把 perf 接收门作为可选步骤，不进 `make check`。
- 新增 `docs/templates/perf-budget.md`（何时用、schema、如何读数、限制）。
- 新增 `PerfGateChecks` 5 项测试。

## Capabilities

### New Capabilities

- `perf-gate`: 性能预算记录与测量收据（只测量，不做自动优化）。

## Impact

本工作区脚本、Makefile、模板、测试；不新增外部依赖；`evidence/perf.json` 只在该变更声明预算并运行时产生。
