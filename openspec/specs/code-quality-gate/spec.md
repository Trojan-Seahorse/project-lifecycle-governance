# code-quality-gate Specification

## Purpose

为项目提供可复核的静态代码质量门禁，让 lint/format 结果与源码摘要同处一张收据，缺失或过期不得报 PASS；并把既有单元测试纳入统一检查入口。

## Requirements

### Requirement: Static code gate

项目 SHALL 用固定版本的静态检查工具检查 `scripts/` 与 `tests/`，并把违规视为失败；工具缺失、版本不符或未运行不得产生 PASS。

#### Scenario: Violation found
- **WHEN** `ruff check` 或 `ruff format --check` 返回非零
- **THEN** 门禁返回 `FAIL` 并保留退出码与输出摘要

#### Scenario: Tool missing or version mismatch
- **WHEN** ruff 不可用或其版本不是固定版本
- **THEN** 门禁返回 `NOT_RUN` 或 `BLOCKED`，不写 PASS

#### Scenario: Clean tree
- **WHEN** `ruff check` 与 `ruff format --check` 均返回 0
- **THEN** 写出来源绑定的 `evidence/code-gate.json` 收据，`result=PASS`

#### Scenario: Evidence path is a symlink
- **WHEN** `evidence/` 目录或 `evidence/code-gate.json` 是指向项目根外的符号链接
- **THEN** 不跟随写入，返回 `FAIL`

### Requirement: Code gate evidence integrity

代码门禁收据 SHALL 绑定当前源码摘要与工具版本；源码或版本变化使旧 PASS 失效。

#### Scenario: Source changes after receipt
- **WHEN** `scripts/` 或 `tests/` 任一文件在 PASS 收据后发生变化
- **THEN** 收据校验返回 `FAIL`（来源变更），需要重跑

#### Scenario: Receipt lacks the pinned commands
- **WHEN** 收据的 `commands` 不是固定的三条 `ruff` 调用（version/check/format）或任一条退出码非 0
- **THEN** 收据校验返回 `FAIL`

### Requirement: Unit tests inside the check entry

`make check` SHALL 运行单元测试套件，任一失败即整体失败。

#### Scenario: check runs suites
- **WHEN** 执行 `make check`
- **THEN** 运行 `tests.test_lifecycle`、`tests.test_smoke`、`tests.test_lifecycle_control` 三组单测，全部通过才算通过
