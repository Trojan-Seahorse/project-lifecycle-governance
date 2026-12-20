# Spec Delta

## MODIFIED Requirements

### Requirement: Acceptance mapping

每个变更 SHALL 在 change 目录提供 `acceptance.json`，覆盖 delta 规格中的全部 Scenario，且每个 clause 指向一个可导入的测试；缺少 `rollback` 或映射不完整的校验 SHALL 返回 FAIL。`acceptance.json` MAY 含 `risk_triggers` 列表（枚举 `irreversible`、`release`、`security`、`external_cost`、`unknown`）；非法取值 SHALL 返回 FAIL。

#### Scenario: All scenarios are mapped
- **WHEN** 对某变更执行 `verify_acceptance.py --change <name>` 且 `acceptance.json` 覆盖全部 Scenario、测试可导入、rollback 非空
- **THEN** 返回 PASS

#### Scenario: A scenario is unmapped or test is missing
- **WHEN** 任一 Scenario 未映射，或 clause 的 test 不能被导入
- **THEN** 返回 FAIL 并列出问题

#### Scenario: Rollback is missing
- **WHEN** `acceptance.json` 的 `rollback` 为空
- **THEN** 返回 FAIL

#### Scenario: Invalid risk trigger value
- **WHEN** `acceptance.json` 的 `risk_triggers` 含枚举以外的值或不是列表
- **THEN** 返回 FAIL 并指出 risk_triggers 问题

### Requirement: Signoff record

变更 SHALL 仅当 `acceptance.json` 的 `risk_triggers` 非空时要求 `signoff.json`：无 trigger 且无签核返回 `SKIP`；有 trigger 而无签核返回 `NOT_RUN`。存在签核时，只有决定为 accept/reject、绑定证据摘要与当前文件一致且为 PASS 才通过；证据变化返回 `FAIL`。

#### Scenario: No signoff yet
- **WHEN** `acceptance.json` 的 `risk_triggers` 为空且变更目录没有 `signoff.json`
- **THEN** `verify_signoff.py` 返回 `SKIP`（退出码 0）

#### Scenario: Risk trigger requires signoff
- **WHEN** `acceptance.json` 的 `risk_triggers` 非空但变更目录没有 `signoff.json`
- **THEN** `verify_signoff.py` 返回 `NOT_RUN`（退出码 2）

#### Scenario: Signed with fresh evidence
- **WHEN** `signoff.json` 绑定当前 evidence 摘要且决定为 accept
- **THEN** 返回 PASS

#### Scenario: Evidence changed after signoff
- **WHEN** 被绑定的 evidence 文件内容发生变化
- **THEN** 返回 FAIL
