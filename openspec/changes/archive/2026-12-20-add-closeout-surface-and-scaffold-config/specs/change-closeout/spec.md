# Spec Delta

## ADDED Requirements

### Requirement: Unified closeout entry points

仓库 SHALL 在 `Makefile` 与 `justfile` 中提供 `acceptance`、`signoff`、`gates` 入口：前两者接受变更名参数并调用对应校验脚本，`gates` 调用 `run_gates.py`。

#### Scenario: Make and just expose closeout and gates targets
- **WHEN** 读取仓库根的 `Makefile` 与 `justfile`
- **THEN** 二者都定义 acceptance、signoff、gates 目标并指向 verify_acceptance.py / verify_signoff.py / run_gates.py
