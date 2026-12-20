# Spec Delta

## Purpose

为每个 OpenSpec 变更补齐可机检的收尾：验收条款到测试的映射、人类签核收据、以及可选的证据签名。

## ADDED Requirements

### Requirement: Acceptance mapping

每个变更 SHALL 在 change 目录提供 `acceptance.json`，覆盖 delta 规格中的全部 Scenario，且每个 clause 指向一个可导入的测试；缺少 `rollback` 或映射不完整的校验 SHALL 返回 FAIL。

#### Scenario: All scenarios are mapped
- **WHEN** 对某变更执行 `verify_acceptance.py --change <name>` 且 `acceptance.json` 覆盖全部 Scenario、测试可导入、rollback 非空
- **THEN** 返回 PASS

#### Scenario: A scenario is unmapped or test is missing
- **WHEN** 任一 Scenario 未映射，或 clause 的 test 不能被导入
- **THEN** 返回 FAIL 并列出问题

#### Scenario: Rollback is missing
- **WHEN** `acceptance.json` 的 `rollback` 为空
- **THEN** 返回 FAIL

### Requirement: Signoff record

变更 SHALL 只有在其目录内存在 `signoff.json`、决定为 accept/reject、绑定证据摘要与当前文件一致且为 PASS 时，签核校验才通过；无签核返回 `NOT_RUN`，证据变化返回 `FAIL`。

#### Scenario: No signoff yet
- **WHEN** 变更目录没有 `signoff.json`
- **THEN** `verify_signoff.py` 返回 `NOT_RUN`（退出码 2）

#### Scenario: Signed with fresh evidence
- **WHEN** `signoff.json` 绑定当前 evidence 摘要且决定为 accept
- **THEN** 返回 PASS

#### Scenario: Evidence changed after signoff
- **WHEN** 被绑定的 evidence 文件内容发生变化
- **THEN** 返回 FAIL

### Requirement: Receipt signatures

证据文件 SHALL 可用 ssh-keygen Ed25519（namespace `lifecycle-evidence`）签名并由 allowed_signers 校验；工具缺失时 SHALL 返回 BLOCKED。

#### Scenario: Sign and verify a receipt
- **WHEN** 用 `sign_receipt.py sign` 签名后以相同 key 的 allowed_signers 执行 `verify`
- **THEN** 返回 PASS

#### Scenario: Receipt tampered after signing
- **WHEN** 已签名证据在签名后被改动
- **THEN** 校验返回 FAIL

#### Scenario: ssh-keygen is unavailable
- **WHEN** 找不到 ssh-keygen
- **THEN** 返回 BLOCKED（退出码 2）
