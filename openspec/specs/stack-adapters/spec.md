# stack-adapters Specification

## Purpose

为任意技术栈提供声明式门禁接入位：项目根 `gates.json` 声明检查命令，`run_gates.py` 逐条运行并写统一收据；只有在本机跑出 PASS 收据的栈/平台才声称已验证。

## Requirements

### Requirement: Declared gates record

项目 MAY 在根目录提供 `gates.json`（`schema_version` 1、可选 `stack`、`gates` 非空列表，每项含唯一 `id`、非空字符串数组 `command`、布尔 `required` 默认 true）。缺 `gates.json` 时 `run_gates.py` SHALL 返回 `SKIP`（退出码 0）；记录不合法 SHALL 返回 `FAIL`。

#### Scenario: No gates record
- **WHEN** 项目根没有 `gates.json`
- **THEN** `run_gates.py` 返回 `SKIP`（退出码 0）且不写收据

#### Scenario: Invalid gates record
- **WHEN** `gates.json` 的 `command` 为空或缺少 `id`，或 `gates.json` 是指向项目根外的符号链接
- **THEN** 返回 `FAIL` 并指出问题

### Requirement: Gate runner receipt

存在 `gates.json` 时 `run_gates.py` SHALL 在项目根逐条运行每个 gate 的 `command` 并记录 `exit_code`、`duration_ms`、`status`；全部 `required` gate PASS 时为 `PASS`，否则 `FAIL`；结果 SHALL 写入 `evidence/gates.json`（含 `gates`、`sources`、`environment`、`limits`）；带 `--no-write` 时 SHALL 不写收据。

#### Scenario: All required gates pass
- **WHEN** 所有 required gate 的 `command` 退出码为 0
- **THEN** 返回 PASS 并写入 `evidence/gates.json`

#### Scenario: Required gate fails
- **WHEN** 任一 required gate 的 `command` 退出码非 0
- **THEN** 返回 FAIL 且收据记录该 gate 的 exit_code

#### Scenario: Optional gate fails
- **WHEN** 只有 `required: false` 的 gate 失败
- **THEN** 返回 PASS 且收据中该 gate 状态为 FAIL

#### Scenario: No-write inspect mode
- **WHEN** 带 `--no-write` 运行
- **THEN** 结果相同但不创建或更新 `evidence/gates.json`

### Requirement: Cross-platform task entry

仓库 SHALL 提供 `justfile`，至少包含与 Makefile 对应的 `check`、`status`、`lint`、`test`、`smoke`、`perf`、`gates` 配方；在装有 `just` 的主机上 `just lint` SHALL 运行静态门禁并返回 PASS。

#### Scenario: Justfile declares mirrored recipes
- **WHEN** 读取仓库根的 `justfile`
- **THEN** 存在 `check`、`status`、`lint`、`test`、`smoke`、`perf`、`gates` 配方

#### Scenario: Just lint runs the static gate
- **WHEN** 主机有 `just` 并运行 `just lint`
- **THEN** 返回 0 且输出静态门禁 PASS
