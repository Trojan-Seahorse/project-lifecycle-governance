# Proposal

## Why

`Makefile` 依赖 GNU make + sh，Windows 宿主不可用（覆盖矩阵里 Windows 为 NOT_RUN）。上一轮成熟方案评估建议引入 `just`（或 Task）作为跨平台任务入口，并安装 `uv`、`hyperfine`。本轮落地这三件可行项；pre-commit / GitHub Actions / Gradle 仍受限于无 git 仓库、无 Android SDK，保持 NOT_RUN。

## What Changes

- 安装 `just 1.60.0`、`hyperfine 2.0.0`、`uv 0.14.0` 到 `<HERMES_HOME>/bin`（sha256 记入 `docs/templates/tooling-install.md`）。
- 新增 `justfile`：与 Makefile 对应配方 `check / status / lint / test / smoke / perf / gates`。
- 更新 `docs/platform-coverage.md`（跨平台入口已装、Windows 仍未验证）、`docs/stack-tooling-options.md`（状态列）、`docs/templates/tooling-install.md`。
- 新增 `JustfileChecks` 2 项测试。

## Capabilities

### Modified Capabilities

- `stack-adapters`: 新增 Cross-platform task entry 要求（justfile 提供镜像配方）。

## Impact

本工作区根目录 `justfile`、文档与 3 个 `<HERMES_HOME>/bin` 二进制；不改 `make check` 现有流程。
