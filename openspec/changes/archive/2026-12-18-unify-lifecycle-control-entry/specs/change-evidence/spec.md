# Spec Delta

## MODIFIED Requirements

### Requirement: Evidence boundaries
试点 SHALL 用真实命令结果表示验收，区分 PASS、FAIL、BLOCKED、NOT_RUN 与 SKIP，不将格式校验、任务勾选或统一入口的规划状态当功能验收。

#### Scenario: A specification is incomplete
- **WHEN** 新规格没有任何 Scenario
- **THEN** 严格校验返回非零退出码并保留错误

#### Scenario: A new capability is archived
- **WHEN** 变更被归档并合并为主规格
- **THEN** 主规格仍需严格校验且含有实际 Purpose

#### Scenario: The control entry aggregates status
- **WHEN** 统一入口读取 OpenSpec 任务、验证收据和交付状态
- **THEN** 它逐项保留真实来源和五态结果，不把规划完成或历史 PASS提升为当前功能验收
