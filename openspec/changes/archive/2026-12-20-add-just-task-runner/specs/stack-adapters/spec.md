# Spec Delta

## ADDED Requirements

### Requirement: Cross-platform task entry

仓库 SHALL 提供 `justfile`，至少包含与 Makefile 对应的 `check`、`status`、`lint`、`test`、`smoke`、`perf`、`gates` 配方；在装有 `just` 的主机上 `just lint` SHALL 运行静态门禁并返回 PASS。

#### Scenario: Justfile declares mirrored recipes
- **WHEN** 读取仓库根的 `justfile`
- **THEN** 存在 `check`、`status`、`lint`、`test`、`smoke`、`perf`、`gates` 配方

#### Scenario: Just lint runs the static gate
- **WHEN** 主机有 `just` 并运行 `just lint`
- **THEN** 返回 0 且输出静态门禁 PASS
